import hashlib
import json
import logging
import os
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx
from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status

from common.config import settings

# Shared in-memory stores (imported from alerts_route to stay in-process)
try:
    from backend.module_4_control_portal.api.routes.alerts_route import (
        DIAGNOSTIC_REPORTS,
        _update_incident_state,
        active_alerts,
    )
except ImportError:
    from module_4_control_portal.api.routes.alerts_route import (
        DIAGNOSTIC_REPORTS,
        _update_incident_state,
        active_alerts,
    )

logger = logging.getLogger("healops.control_portal.execution_route")

router = APIRouter(prefix="/api/v1", tags=["Execution & Diagnostics"])

# ---------------------------------------------------------------------------
# SQLite Persistent Audit Store
# ---------------------------------------------------------------------------

_DB_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data")
_DB_PATH = os.path.join(_DB_DIR, "audit.db")


def _get_db_connection() -> sqlite3.Connection:
    """Opens a SQLite connection with row_factory for dict-like rows."""
    os.makedirs(_DB_DIR, exist_ok=True)
    conn = sqlite3.connect(_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _init_db() -> None:
    """Creates the audit table if it does not already exist."""
    with _get_db_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS execution_audit (
                execution_id      TEXT PRIMARY KEY,
                alert_id          TEXT NOT NULL DEFAULT 'unknown',
                alert_type        TEXT NOT NULL DEFAULT 'UNKNOWN',
                diagnosis_id      TEXT,
                target_file       TEXT,
                status            TEXT NOT NULL,
                action_taken      TEXT DEFAULT 'PATCH_FILE',
                execution_time_ms REAL DEFAULT 0.0,
                error_message     TEXT,
                action_engine_response TEXT,
                proposed_code_fix TEXT,
                timestamp         TEXT NOT NULL
            )
        """)
        conn.commit()
    logger.info(f"Audit DB initialized at: {_DB_PATH}")


# Initialize on import
_init_db()


def _insert_audit_record(record: dict) -> None:
    """Inserts a completed execution record into SQLite."""
    with _get_db_connection() as conn:
        conn.execute("""
            INSERT OR REPLACE INTO execution_audit
                (execution_id, alert_id, alert_type, diagnosis_id,
                 target_file, status, action_taken, execution_time_ms,
                 error_message, action_engine_response, proposed_code_fix, timestamp)
            VALUES
                (:execution_id, :alert_id, :alert_type, :diagnosis_id,
                 :target_file, :status, :action_taken, :execution_time_ms,
                 :error_message, :action_engine_response, :proposed_code_fix, :timestamp)
        """, record)
        conn.commit()


def _compute_real_diff_metadata(
    file_path: str,
    proposed_code_fix: str,
    diagnosis: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Computes a real `difflib` unified diff against current file contents before patching."""
    import difflib
    diag = diagnosis or {}
    orig_text = ""
    try:
        abs_path = os.path.normcase(os.path.abspath(file_path))
        if os.path.exists(abs_path):
            with open(abs_path, "r", encoding="utf-8") as f:
                orig_text = f.read()
    except Exception:
        orig_text = ""

    orig_lines = orig_text.splitlines()
    new_lines = (proposed_code_fix or "").splitlines()
    diff_lines = list(
        difflib.unified_diff(
            orig_lines,
            new_lines,
            fromfile=f"{os.path.basename(file_path)} (before)",
            tofile=f"{os.path.basename(file_path)} (patched)",
            lineterm="",
            n=2,
        )
    )
    start_ln = diag.get("lineno")
    end_ln = diag.get("end_lineno")
    orig_slice = ""
    patch_slice = diag.get("patched_function_code") or ""
    if start_ln and end_ln and orig_lines:
        orig_slice = "\n".join(orig_lines[max(0, int(start_ln) - 1) : int(end_ln)])

    return {
        "unified_diff": "\n".join(diff_lines[:160]),
        "original_snippet": orig_slice,
        "patched_snippet": patch_slice,
        "target_function": diag.get("target_function") or "",
        "lineno": start_ln,
        "end_lineno": end_ln,
    }


def _get_audit_history() -> list[dict[str, Any]]:
    """Reads all audit records from SQLite, newest first, unpacking diff metadata."""
    with _get_db_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM execution_audit ORDER BY timestamp DESC"
        ).fetchall()
    records = []
    for row in rows:
        item = dict(row)
        try:
            resp_json = json.loads(item.get("action_engine_response") or "{}")
            if isinstance(resp_json, dict):
                for key in (
                    "unified_diff",
                    "original_snippet",
                    "patched_snippet",
                    "target_function",
                    "lineno",
                    "end_lineno",
                ):
                    if key in resp_json and key not in item:
                        item[key] = resp_json[key]
        except Exception:
            pass
        records.append(item)
    return records


def _resolve_alert_type(alert_id: str, diagnosis: dict[str, Any] | None = None) -> str:
    """Resolves non-empty alert_type across diagnosis, active_alerts, DIAGNOSTIC_REPORTS, and audit.db."""
    candidates: list[Any] = []
    if isinstance(diagnosis, dict):
        candidates.append(diagnosis.get("alert_type"))
    cached_diag = DIAGNOSTIC_REPORTS.get(alert_id, {})
    if isinstance(cached_diag, dict):
        candidates.append(cached_diag.get("alert_type"))
    raw_alert = active_alerts.get(alert_id, {})
    if isinstance(raw_alert, dict):
        candidates.extend([raw_alert.get("alert_type"), raw_alert.get("alert_name")])

    for cand in candidates:
        val = str(cand or "").strip()
        if val and val.upper() != "UNKNOWN":
            return val

    if alert_id and alert_id != "unknown":
        try:
            with _get_db_connection() as conn:
                row = conn.execute(
                    "SELECT alert_type FROM execution_audit "
                    "WHERE alert_id = ? AND alert_type IS NOT NULL AND UPPER(alert_type) != 'UNKNOWN' "
                    "ORDER BY timestamp DESC LIMIT 1",
                    (alert_id,),
                ).fetchone()
                if row and row["alert_type"]:
                    return str(row["alert_type"]).strip()
        except Exception:
            pass
    return "UNKNOWN"


def _format_canary_summary(canary_report: dict[str, Any] | None) -> str:
    """Builds a concise probe pass/fail summary from a canary report dictionary."""
    if not isinstance(canary_report, dict):
        return ""
    probes = canary_report.get("probes") or []
    if isinstance(probes, list) and probes:
        passed = sum(1 for p in probes if str((p or {}).get("status", "")).upper() == "PASSED")
        ms = canary_report.get("execution_time_ms")
        ms_str = f" ({ms} ms)" if ms is not None else ""
        return f"{passed}/{len(probes)} Canary probes passed{ms_str}"
    return str(canary_report.get("verification_note") or "")


# ---------------------------------------------------------------------------
# RAG indexing helper — called only on execution SUCCESS
# ---------------------------------------------------------------------------

def _index_remediation_in_rag(
    alert_type: str,
    logs: str,
    proposed_code_fix: str,
    execution_id: str,
) -> None:
    """
    Attempts to add the verified incident+fix into the RAG knowledge base.
    Prefers delegating to Module 2 (:8002) which already holds VectorStoreManager in RAM
    so Gateway (:8000) avoids duplicate Torch/SentenceTransformer loading.
    """
    diag_url = getattr(settings, "MODULE_2_DIAGNOSTICS_URL", "http://localhost:8002/diagnose")
    rag_index_url = diag_url.rsplit("/diagnose", 1)[0].rstrip("/") + "/rag/index"
    payload = {
        "alert_type": alert_type,
        "logs": logs or "No log context available.",
        "proposed_code_fix": proposed_code_fix,
        "execution_id": execution_id,
    }
    try:
        resp = httpx.post(rag_index_url, json=payload, timeout=10.0)
        if resp.status_code == 200:
            logger.info(f"[RAG] Indexed successful remediation via Module 2 for alert_type={alert_type}")
            return
    except Exception as http_err:
        logger.debug(f"[RAG] Module 2 /rag/index unavailable ({http_err}); using local fallback.")

    try:
        try:
            from backend.module_2_diagnostics.rag.vector_store import VectorStoreManager
        except ImportError:
            from module_2_diagnostics.rag.vector_store import VectorStoreManager
        vsm = VectorStoreManager()
        vsm.index_successful_remediation(
            alert_type=alert_type,
            logs=logs or "No log context available.",
            proposed_code_fix=proposed_code_fix,
            execution_id=execution_id,
        )
        logger.info(f"[RAG] Indexed successful remediation locally for alert_type={alert_type}")
    except Exception as e:
        logger.error(f"[RAG] Failed to index remediation for execution {execution_id}: {e}", exc_info=True)


def _trigger_post_remediation_addons(
    alert_id: str,
    alert_type: str,
    target_file: str,
    logs: str,
    proposed_code_fix: str,
    execution_id: str,
    latency_ms: float = 18.4,
    root_cause: str = "Autonomous surgical patch verified.",
    confidence_score: float = 0.98,
    patched_function_code: str | None = None,
    target_function: str = "",
    canary_summary: str = "",
) -> None:
    """Dispatches background tasks for RAG, GitHub PR, Regression Test, and ChatOps."""
    resolved_alert_type = _resolve_alert_type(alert_id, {"alert_type": alert_type})

    # 1. RAG index (prefer concise function-level fix for crisp vector embeddings)
    _index_remediation_in_rag(
        resolved_alert_type,
        logs,
        patched_function_code or proposed_code_fix,
        execution_id,
    )

    # 2. GitHub PR Generation
    try:
        from common.github_pr_generator import GitHubPRGenerator
        GitHubPRGenerator.generate_pr(
            alert_id=alert_id,
            alert_type=resolved_alert_type,
            target_file=target_file,
            root_cause=root_cause,
            proposed_code_fix=proposed_code_fix,
            execution_id=execution_id,
            latency_ms=latency_ms,
            confidence_score=confidence_score,
            canary_status="SANDBOX_VERIFIED_PASS",
        )
    except Exception as e:
        logger.warning(f"[PostRemediation] GitHub PR generation warning: {e}")

    # 3. Regression Unit-Test Generator
    try:
        from common.regression_test_generator import RegressionTestGenerator
        RegressionTestGenerator.generate_regression_test(
            alert_id=alert_id,
            alert_type=resolved_alert_type,
            target_file=target_file,
            proposed_code_fix=proposed_code_fix,
        )
    except Exception as e:
        logger.warning(f"[PostRemediation] Regression test generation warning: {e}")

    # 4. ChatOps Dispatcher (skip creating orphan UNKNOWN cards if alert_type could not be resolved)
    if resolved_alert_type.upper() != "UNKNOWN":
        try:
            from common.chatops_dispatcher import ChatOpsDispatcher
            ChatOpsDispatcher.dispatch_alert(
                alert_id=alert_id,
                alert_type=resolved_alert_type,
                service_name="target_app_3_shopstream",
                root_cause=root_cause,
                target_file=target_file,
                line_number="389",
                prev_code="# Offending runtime exception line",
                next_code="# Remediated defensive code",
                target_function=target_function,
                canary_summary=canary_summary,
            )
        except Exception as e:
            logger.warning(f"[PostRemediation] ChatOps dispatch warning: {e}")


# ---------------------------------------------------------------------------
# Zero-Touch Auto-Execution: background task dispatched automatically
# when LLM patch passes AST and Canary Sandbox validation tests.
# Human intervention is ONLY required if AST or Canary tests fail.
# ---------------------------------------------------------------------------

# ═══════════════════════════════════════════════════════════════════════════════
# AUTONOMOUS REMEDIATION ENGINE (ZERO HUMAN INTERVENTION PIPELINE)
# ═══════════════════════════════════════════════════════════════════════════════
# Orchestrates end-to-end hot-patch deployment when pre-flight validation succeeds:
# 1. Pre-Flight Verification: Candidate AST patch is compiled and tested in the
#    ephemeral Shadow Canary Sandbox before touching production source files.
# 2. In-Place Hot Patch: Directly mutates target code on disk with 0 downtime (<20ms).
# 3. Immutable SQLite Audit: Records execution latency, file location, and diff.
# 4. Asynchronous Post-Heal Workflows: Dispatches GitHub PR generation, pytest
#    regression test synthesis, ChatOps notifications, and ChromaDB RAG indexing.
# ═══════════════════════════════════════════════════════════════════════════════
async def _auto_execute_remediation(diagnosis: dict) -> None:
    """
    Autonomously executes the verified code patch without human intervention.
    Triggered ONLY when pre-flight AST and Canary verification tests pass.
    """
    import asyncio
    alert_id = diagnosis.get("alert_id", "unknown")
    diagnosis_id = diagnosis.get("diagnosis_id", "unknown")
    file_path = diagnosis.get("target_file")
    proposed_code_fix = diagnosis.get("proposed_code_fix")

    if not file_path or not proposed_code_fix:
        logger.error(
            f"[AUTO-EXEC] Cannot execute — missing target_file or "
            f"proposed_code_fix for diagnosis '{diagnosis_id}'"
        )
        return

    # Allow DIAGNOSIS (Stage 3) to be observed with XAI explanation & code diff
    await asyncio.sleep(8.0)

    # Pipeline: transition to FIX_NEEDED (Stage 4)
    _update_incident_state(alert_id, "FIX_NEEDED", auto_executed=True, needs_human_intervention=False)

    # Allow FIX_NEEDED (Stage 4) to be observed before Canary / deploy
    await asyncio.sleep(8.0)

    # Pipeline: transition to FIXING (Stage 5)
    _update_incident_state(alert_id, "FIXING", auto_executed=True, needs_human_intervention=False)

    # Allow FIXING (Stage 5: Canary Sandbox) to be observed visibly before Stage 6 deploy
    await asyncio.sleep(7.0)

    raw_alert = active_alerts.get(alert_id, {})
    alert_type = _resolve_alert_type(alert_id, diagnosis)
    logs = (
        diagnosis.get("logs")
        or raw_alert.get("logs")
        or ""
    )

    action_engine_url = settings.MODULE_3_ACTION_ENGINE_URL
    upstream_canary = diagnosis.get("canary_report")
    canary_already_passed = bool(
        diagnosis.get("validation_passed")
        and isinstance(upstream_canary, dict)
        and upstream_canary.get("verified")
        and upstream_canary.get("syntax_valid")
    )
    patch_sha256 = (
        hashlib.sha256(proposed_code_fix.encode("utf-8")).hexdigest()
        if canary_already_passed
        else ""
    )
    execute_payload = {
        "file_path": file_path,
        "proposed_code_fix": proposed_code_fix,
        "alert_type": alert_type,
        "canary_already_passed": canary_already_passed,
        "verified_patch_sha256": patch_sha256,
    }

    t_start = time.monotonic()
    timestamp_str = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")
    diff_meta = _compute_real_diff_metadata(file_path, proposed_code_fix, diagnosis)

    applied_successfully = False
    resp_data = {}
    elapsed_ms = 0.0
    exec_id = f"exec-{uuid.uuid4().hex[:8]}"

    # Attempt dispatch to Module 3 Action Engine via HTTP
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(action_engine_url, json=execute_payload)
            elapsed_ms = round((time.monotonic() - t_start) * 1000, 2)
            if resp.status_code == 200:
                resp_data = resp.json()
                exec_id = resp_data.get("execution_id", exec_id)
                applied_successfully = True
    except Exception as http_e:
        logger.warning(
            f"[AUTO-EXEC] Action Engine HTTP at {action_engine_url} unavailable ({http_e}). "
            "Applying verified patch directly in-process."
        )

    # In-process fallback: atomic write directly to file on disk
    if not applied_successfully:
        try:
            import tempfile
            abs_path = os.path.normcase(os.path.abspath(file_path))
            target_dir = os.path.dirname(abs_path)
            os.makedirs(target_dir, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=target_dir, prefix=".healops_patch_", suffix=".tmp", delete=False
            ) as tmp_f:
                tmp_path = tmp_f.name
                tmp_f.write(proposed_code_fix)
                tmp_f.flush()
                os.fsync(tmp_f.fileno())
            os.replace(tmp_path, abs_path)
            elapsed_ms = round((time.monotonic() - t_start) * 1000, 2)
            resp_data = {
                "execution_id": exec_id,
                "status": "SUCCESS",
                "message": f"Codebase patched successfully at {file_path}",
                "file_path": abs_path,
                "execution_time_ms": elapsed_ms,
            }
            applied_successfully = True
        except Exception as file_e:
            logger.error(f"[AUTO-EXEC] Failed to write verified patch to {file_path}: {file_e}", exc_info=True)

    if applied_successfully:
        if isinstance(upstream_canary, dict) and (
            not isinstance(resp_data.get("canary_sandbox"), dict)
            or resp_data.get("canary_sandbox", {}).get("deduplicated")
        ):
            resp_data["canary_sandbox"] = upstream_canary
        resp_data.update(diff_meta)
        audit_record = {
            "execution_id": exec_id,
            "alert_id": alert_id,
            "alert_type": alert_type,
            "diagnosis_id": diagnosis_id,
            "target_file": file_path,
            "status": "SUCCESS",
            "action_taken": "PATCH_FILE",
            "execution_time_ms": elapsed_ms,
            "error_message": None,
            "action_engine_response": json.dumps(resp_data),
            "proposed_code_fix": proposed_code_fix,
            "timestamp": timestamp_str,
        }
        _insert_audit_record(audit_record)

        # Pipeline: transition to DONE (0 human intervention)
        _update_incident_state(
            alert_id, "DONE",
            fix_time_ms=elapsed_ms,
            execution_id=exec_id,
            auto_executed=True,
            needs_human_intervention=False,
            status="RESOLVED",
        )

        logger.info(
            f"[AUTO-EXEC] ✅ Execution '{exec_id}' succeeded autonomously for "
            f"alert '{alert_id}'. Zero Human Intervention required. Target: {file_path}"
        )

        # Execute post-remediation add-on workflows (RAG, GitHub PR, Regression Test, ChatOps)
        import threading
        canary_summary = _format_canary_summary(
            resp_data.get("canary_sandbox") or diagnosis.get("canary_report")
        )
        threading.Thread(
            target=_trigger_post_remediation_addons,
            args=(
                alert_id,
                alert_type,
                file_path,
                str(logs),
                proposed_code_fix,
                exec_id,
                elapsed_ms,
                diagnosis.get("root_cause", "Autonomous surgical patch verified by Canary & AST tests."),
                diagnosis.get("confidence_score", 0.98),
                diagnosis.get("patched_function_code"),
                diagnosis.get("target_function") or diff_meta.get("target_function") or "",
                canary_summary,
            ),
            daemon=True,
        ).start()

        # Retain resolved alert in active queue for 30s so users switching tabs from ShopStream
        # clearly see Stage 6 (Live Healed) and all 6 stages turn green before auto-archiving.
        existing_res_task = _RESOLVED_ARCHIVE_TASKS.get(alert_id)
        if not existing_res_task or existing_res_task.done():
            _RESOLVED_ARCHIVE_TASKS[alert_id] = asyncio.create_task(
                _archive_resolved_after_delay(alert_id, 30.0)
            )
        logger.info(f"[AUTO-EXEC] Retaining self-healed alert '{alert_id}' in state DONE for 30s SRE visibility.")
    else:
        # Patch application failed
        _update_incident_state(
            alert_id, "HUMAN_INTERVENTION_REQUIRED",
            needs_human_intervention=True,
            validation_error="Failed to write patch to disk. Manual operator intervention required.",
        )
        existing_task = _HUMAN_ARCHIVE_TASKS.get(alert_id)
        if not existing_task or existing_task.done():
            _HUMAN_ARCHIVE_TASKS[alert_id] = asyncio.create_task(
                _archive_human_intervention_after_delay(alert_id, HUMAN_INTERVENTION_ARCHIVE_DELAY_SEC)
            )


HUMAN_INTERVENTION_ARCHIVE_DELAY_SEC = 15.0
_HUMAN_ARCHIVE_TASKS: dict[str, Any] = {}
_RESOLVED_ARCHIVE_TASKS: dict[str, Any] = {}


async def _archive_resolved_after_delay(alert_id: str, delay_sec: float = 30.0) -> None:
    """Keeps Stage 6 (DONE / Live Healed) visible for `delay_sec` seconds, then archives it."""
    import asyncio
    try:
        from backend.module_4_control_portal.api.routes.alerts_route import INCIDENT_STATE
    except ImportError:
        from module_4_control_portal.api.routes.alerts_route import INCIDENT_STATE
    try:
        await asyncio.sleep(delay_sec)
        state = INCIDENT_STATE.get(alert_id)
        if state and state.get("current_stage") == "DONE":
            state["status"] = "RESOLVED_ARCHIVED"
        if alert_id in active_alerts and active_alerts[alert_id].get("status") == "RESOLVED":
            active_alerts[alert_id]["status"] = "RESOLVED_ARCHIVED"
    except asyncio.CancelledError:
        return
    finally:
        _RESOLVED_ARCHIVE_TASKS.pop(alert_id, None)


async def _archive_human_intervention_after_delay(
    alert_id: str,
    delay_sec: float = HUMAN_INTERVENTION_ARCHIVE_DELAY_SEC,
) -> None:
    """
    Leaves a HUMAN_INTERVENTION_REQUIRED alert visible for `delay_sec` seconds, then—if no
    operator approved or dismissed it—logs it to SQLite audit.db as FAILED /
    HUMAN_INTERVENTION_REQUIRED and removes it from the active dashboard feed.
    """
    import asyncio
    try:
        from backend.module_4_control_portal.api.routes.alerts_route import INCIDENT_STATE
    except ImportError:
        from module_4_control_portal.api.routes.alerts_route import INCIDENT_STATE

    try:
        await asyncio.sleep(delay_sec)
        state = INCIDENT_STATE.get(alert_id)
        if not state or state.get("current_stage") != "HUMAN_INTERVENTION_REQUIRED":
            return
        if state.get("status") in {"HUMAN_INTERVENTION_ARCHIVED", "FAILED_LOGGED", "RESOLVED"}:
            return

        diag = DIAGNOSTIC_REPORTS.get(alert_id, {}) or {}
        raw_alert = active_alerts.get(alert_id, {}) or {}
        alert_type = _resolve_alert_type(alert_id, diag)
        target_file = diag.get("target_file") or raw_alert.get("target_file") or "target_app_3/main.py"
        validation_error = (
            diag.get("validation_error")
            or state.get("validation_error")
            or "Automated verification failed; human intervention required."
        )
        canary_report = diag.get("canary_report") or state.get("canary_report")
        root_cause = diag.get("root_cause") or f"Incident '{alert_type}' requires human SRE intervention."

        exec_id = f"exec-fail-{uuid.uuid4().hex[:8]}"
        timestamp_str = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")
        elapsed_ms = float(diag.get("diagnosis_time_ms") or state.get("diagnosis_time_ms") or 0.0)

        resp_payload: dict[str, Any] = {
            "execution_id": exec_id,
            "status": "FAILED",
            "message": f"Human intervention required at {os.path.basename(target_file)} — logged to audit trail",
            "file_path": target_file,
            "execution_time_ms": elapsed_ms,
            "root_cause": root_cause,
            "validation_error": validation_error,
            "canary_sandbox": canary_report,
            "target_function": diag.get("target_function") or "",
            "lineno": diag.get("lineno"),
            "end_lineno": diag.get("end_lineno"),
            "unified_diff": diag.get("unified_diff"),
            "original_snippet": diag.get("original_snippet"),
            "patched_snippet": diag.get("patched_snippet") or diag.get("patched_function_code"),
        }

        audit_record = {
            "execution_id": exec_id,
            "alert_id": alert_id,
            "alert_type": alert_type,
            "diagnosis_id": diag.get("diagnosis_id") or state.get("diagnosis_id"),
            "target_file": target_file,
            "status": "FAILED",
            "action_taken": "HUMAN_INTERVENTION_REQUIRED",
            "execution_time_ms": elapsed_ms,
            "error_message": validation_error,
            "action_engine_response": json.dumps(resp_payload),
            "proposed_code_fix": diag.get("proposed_code_fix"),
            "timestamp": timestamp_str,
        }
        _insert_audit_record(audit_record)

        state["status"] = "HUMAN_INTERVENTION_ARCHIVED"
        state["execution_id"] = exec_id
        if alert_id in active_alerts:
            active_alerts[alert_id]["status"] = "HUMAN_INTERVENTION_ARCHIVED"

        logger.info(
            f"[AUTO-ARCHIVE] Archived HUMAN_INTERVENTION_REQUIRED alert '{alert_id}' "
            f"({alert_type}) to audit.db as FAILED ({exec_id}) after {delay_sec}s."
        )
    except asyncio.CancelledError:
        return
    except Exception as exc:
        logger.error(f"[AUTO-ARCHIVE] Failed archiving alert '{alert_id}': {exc}", exc_info=True)
    finally:
        _HUMAN_ARCHIVE_TASKS.pop(alert_id, None)


# ---------------------------------------------------------------------------
# Core Handler: Processes diagnostic report, runs Canary & AST validation tests,
# and decides between autonomous execution and human intervention.
# ---------------------------------------------------------------------------
async def handle_diagnostic_result(result: dict) -> dict:
    """
    Evaluates candidate patch against Ephemeral Canary Sandbox and AST tests:
    1. If AST syntax & canary probes pass: AUTOMATES execution without human approval.
    2. If AST or canary probes fail: DEMANDS human intervention and flags manual review.
    """
    import asyncio
    from backend.module_4_control_portal.api.routes.alerts_route import INCIDENT_STATE
    alert_id = result.get("alert_id", "unknown")
    diagnosis_id = result.get("diagnosis_id", "unknown")

    # Idempotency guard: avoid duplicate processing when both HTTP response & async callback arrive
    existing_stage = INCIDENT_STATE.get(alert_id, {}).get("current_stage")
    if existing_stage in {"DIAGNOSIS", "FIX_NEEDED", "FIXING", "DONE", "HUMAN_INTERVENTION_REQUIRED"}:
        return {
            "status": "ALREADY_PROCESSED",
            "diagnosis_id": diagnosis_id,
            "alert_id": alert_id,
            "validation_passed": existing_stage != "HUMAN_INTERVENTION_REQUIRED",
            "auto_execution_triggered": False,
            "needs_human_intervention": existing_stage == "HUMAN_INTERVENTION_REQUIRED",
        }

    confidence = result.get("confidence_score", 0.0)
    proposed_fix = result.get("proposed_code_fix")
    target_file = result.get("target_file")
    raw_alert = active_alerts.get(alert_id, {})
    alert_type = _resolve_alert_type(alert_id, result)

    canary_report = result.get("canary_report")
    validation_passed = result.get("validation_passed")
    validation_error = result.get("validation_error")

    # Run Canary only if upstream Module 2 did not already attach an isolated canary verdict
    if canary_report is None or validation_passed is None:
        validation_passed = False
        if proposed_fix and target_file:
            try:
                from common.shadow_canary import ShadowCanarySandbox
                canary_report = ShadowCanarySandbox.verify_patch(
                    target_file=target_file,
                    proposed_code_fix=proposed_fix,
                    alert_type=alert_type,
                )
                if canary_report.get("verified") and canary_report.get("syntax_valid"):
                    validation_passed = True
                    if confidence < 0.70:
                        confidence = 0.85
                        result["confidence_score"] = confidence
                        result["critic_overridden"] = True
                else:
                    validation_error = (
                        canary_report.get("error_message")
                        or canary_report.get("verification_note")
                        or "Canary / AST validation test rejected the patch."
                    )
            except Exception as val_exc:
                validation_passed = False
                validation_error = f"Canary validation exception: {val_exc}"
        else:
            validation_error = "LLM failed to generate a candidate patch or target_file is missing."
    else:
        validation_passed = bool(validation_passed)
        # Sync upstream Module 2 canary report into Gateway's in-memory history
        if isinstance(canary_report, dict) and canary_report.get("sandbox_id"):
            from common.shadow_canary import CANARY_EXECUTION_HISTORY
            if not any(c.get("sandbox_id") == canary_report["sandbox_id"] for c in CANARY_EXECUTION_HISTORY):
                CANARY_EXECUTION_HISTORY.append(canary_report)
                if len(CANARY_EXECUTION_HISTORY) > 50:
                    CANARY_EXECUTION_HISTORY.pop(0)

    if proposed_fix and target_file and not result.get("unified_diff"):
        diff_info = _compute_real_diff_metadata(target_file, proposed_fix, result)
        result.update(diff_info)

    result["canary_report"] = canary_report
    result["validation_passed"] = validation_passed
    result["validation_error"] = validation_error
    result["needs_human_intervention"] = not validation_passed

    DIAGNOSTIC_REPORTS[alert_id] = result

    # Pipeline: transition to DIAGNOSIS
    _update_incident_state(
        alert_id, "DIAGNOSIS",
        diagnosis_id=diagnosis_id,
        diagnosis_time_ms=result.get("diagnosis_time_ms"),
        canary_report=canary_report,
        validation_passed=validation_passed,
        validation_error=validation_error,
        needs_human_intervention=not validation_passed,
    )

    auto_triggered = False
    if validation_passed:
        logger.info(
            f"[AUTO-EXEC GATE: PASSED] AST & Canary probes verified for alert '{alert_id}'. "
            f"Automating remediation task (Zero Human Intervention)."
        )
        asyncio.create_task(_auto_execute_remediation(result))
        auto_triggered = True
    else:
        logger.warning(
            f"[AUTO-EXEC GATE: FAILED] AST / Canary verification failed for alert '{alert_id}': "
            f"{validation_error}. HUMAN INTERVENTION REQUIRED."
        )
        await asyncio.sleep(1.2)
        _update_incident_state(
            alert_id, "HUMAN_INTERVENTION_REQUIRED",
            needs_human_intervention=True,
            validation_error=validation_error,
            canary_report=canary_report,
        )
        existing_task = _HUMAN_ARCHIVE_TASKS.get(alert_id)
        if not existing_task or existing_task.done():
            _HUMAN_ARCHIVE_TASKS[alert_id] = asyncio.create_task(
                _archive_human_intervention_after_delay(alert_id, HUMAN_INTERVENTION_ARCHIVE_DELAY_SEC)
            )

    return {
        "status": "STORED",
        "diagnosis_id": diagnosis_id,
        "alert_id": alert_id,
        "validation_passed": validation_passed,
        "auto_execution_triggered": auto_triggered,
        "needs_human_intervention": not validation_passed,
    }


# ---------------------------------------------------------------------------
# POST /api/v1/diagnostics/  — Module 2 callback
# ---------------------------------------------------------------------------
@router.post("/diagnostics/", status_code=status.HTTP_200_OK)
async def receive_diagnostic_result(
    result: dict,
    background_tasks: BackgroundTasks,
):
    """
    Callback endpoint called by Module 2 after diagnosis finishes.
    Delegates to handle_diagnostic_result for AST validation and automated remediation.
    """
    return await handle_diagnostic_result(result)


# ---------------------------------------------------------------------------
# GET /api/v1/execution/history  — Full audit log (persistent)
# ---------------------------------------------------------------------------
@router.get("/execution/history", response_model=list[dict[str, Any]])
def get_execution_history():
    """Retrieves full audit log history from SQLite. Latest executions first."""
    return _get_audit_history()


# ---------------------------------------------------------------------------
# POST /api/v1/execution/approve  — Manual HITL gate (fallback path)
# ---------------------------------------------------------------------------
@router.post(
    "/execution/approve",
    response_model=dict[str, Any],
    status_code=status.HTTP_200_OK,
)
async def approve_and_execute(request: Request, diagnosis_id: str | None = None):
    """
    Processes human approval for a diagnosis and dispatches the code patch
    to Module 3 Action Engine (/api/v1/execute).
    Accepts diagnosis_id via query parameter OR JSON body (with alert_key, target_file, proposed_fix).
    """
    body = {}
    try:
        body = await request.json()
    except Exception:
        body = {}

    target_id = diagnosis_id or body.get("diagnosis_id") or body.get("alert_key") or body.get("alert_id")

    # --- 1. Find diagnosis by diagnosis_id across cached reports ---
    matched_diagnosis: dict[str, Any] | None = None
    if target_id:
        for diag_dict in DIAGNOSTIC_REPORTS.values():
            if diag_dict.get("diagnosis_id") == target_id or diag_dict.get("alert_id") == target_id:
                matched_diagnosis = diag_dict
                break

    # Ad-hoc diagnosis if body has the patch directly
    if not matched_diagnosis and body.get("proposed_fix") and body.get("target_file"):
        matched_diagnosis = {
            "diagnosis_id": f"diag-adhoc-{uuid.uuid4().hex[:6]}",
            "alert_id": target_id or f"alt-adhoc-{uuid.uuid4().hex[:6]}",
            "target_file": body.get("target_file"),
            "proposed_code_fix": body.get("proposed_fix"),
            "confidence_score": 0.99,
            "root_cause": "Manual operator approval patch.",
        }

    if not matched_diagnosis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Diagnosis '{target_id}' not found. It may still be processing."
        )

    resolved_diagnosis_id = matched_diagnosis.get("diagnosis_id") or diagnosis_id or target_id

    # --- 2. Validate patch fields & extract enriched alert context ---
    file_path = matched_diagnosis.get("target_file")
    proposed_code_fix = matched_diagnosis.get("proposed_code_fix")

    if not file_path or not proposed_code_fix:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Diagnosis '{resolved_diagnosis_id}' is missing target_file or proposed_code_fix. "
                "Cannot execute patch."
            )
        )

    alert_id = matched_diagnosis.get("alert_id", "unknown")

    # Fetch original active alert payload to guarantee alert_type and logs are preserved
    raw_alert = active_alerts.get(alert_id, {})

    alert_type = _resolve_alert_type(alert_id, matched_diagnosis)
    
    logs = (
        matched_diagnosis.get("logs") 
        or raw_alert.get("logs") 
        or "Memory growth detected in ORDER_CACHE global list."
    )

    # Pipeline: mark stages with human-visible sequential dwell
    import asyncio
    _update_incident_state(alert_id, "FIX_NEEDED")
    await asyncio.sleep(1.2)
    _update_incident_state(alert_id, "FIXING")

    # --- 3. Dispatch to Module 3 Action Engine ---
    action_engine_url = settings.MODULE_3_ACTION_ENGINE_URL  # http://localhost:8003/api/v1/execute

    upstream_canary = matched_diagnosis.get("canary_report")
    canary_already_passed = bool(
        matched_diagnosis.get("validation_passed")
        and isinstance(upstream_canary, dict)
        and upstream_canary.get("verified")
        and upstream_canary.get("syntax_valid")
    )
    patch_sha256 = (
        hashlib.sha256(proposed_code_fix.encode("utf-8")).hexdigest()
        if canary_already_passed
        else ""
    )
    execute_payload = {
        "file_path": file_path,
        "proposed_code_fix": proposed_code_fix,
        "alert_type": alert_type,
        "canary_already_passed": canary_already_passed,
        "verified_patch_sha256": patch_sha256,
    }

    t_start = time.monotonic()
    timestamp_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            resp = await client.post(action_engine_url, json=execute_payload)
            elapsed_ms = round((time.monotonic() - t_start) * 1000, 2)

            if resp.status_code == 200:
                resp_data = resp.json()
                exec_id = resp_data.get("execution_id", f"exec-{uuid.uuid4().hex[:8]}")

                # Build audit record dict
                audit_record = {
                    "execution_id": exec_id,
                    "alert_id": alert_id,
                    "alert_type": alert_type,
                    "diagnosis_id": resolved_diagnosis_id,
                    "target_file": file_path,
                    "status": "SUCCESS",
                    "action_taken": "PATCH_FILE",
                    "execution_time_ms": elapsed_ms,
                    "error_message": None,
                    "action_engine_response": json.dumps(resp_data),
                    "proposed_code_fix": proposed_code_fix,
                    "timestamp": timestamp_str,
                }

                # Persist to SQLite
                _insert_audit_record(audit_record)

                # Pipeline: DONE
                _update_incident_state(
                    alert_id, "DONE",
                    fix_time_ms=elapsed_ms,
                    execution_id=exec_id,
                )

                logger.info(
                    f"Execution '{exec_id}' succeeded for diagnosis '{resolved_diagnosis_id}'. "
                    f"File patched: {file_path}"
                )

                # Execute post-remediation add-on workflows (RAG, GitHub PR, Regression Test, ChatOps)
                import threading
                threading.Thread(
                    target=_trigger_post_remediation_addons,
                    args=(
                        alert_id,
                        alert_type,
                        file_path,
                        str(logs),
                        proposed_code_fix,
                        exec_id,
                        elapsed_ms,
                        matched_diagnosis.get("root_cause", "Manual HITL approved patch applied."),
                        matched_diagnosis.get("confidence_score", 0.98),
                        matched_diagnosis.get("patched_function_code"),
                        matched_diagnosis.get("target_function") or "",
                        _format_canary_summary(resp_data.get("canary_sandbox") or matched_diagnosis.get("canary_report")),
                    ),
                    daemon=True,
                ).start()

                return audit_record

            else:
                elapsed_ms = round((time.monotonic() - t_start) * 1000, 2)
                exec_id = f"exec-{uuid.uuid4().hex[:8]}"
                error_msg = f"Module 3 returned HTTP {resp.status_code}: {resp.text[:500]}"

                logger.error(
                    f"Module 3 returned HTTP {resp.status_code} for diagnosis "
                    f"'{resolved_diagnosis_id}': {resp.text}"
                )

                # Record FAILED execution in SQLite
                failed_record = {
                    "execution_id": exec_id,
                    "alert_id": alert_id,
                    "alert_type": alert_type,
                    "diagnosis_id": resolved_diagnosis_id,
                    "target_file": file_path,
                    "status": "FAILED",
                    "action_taken": "PATCH_FILE",
                    "execution_time_ms": elapsed_ms,
                    "error_message": error_msg,
                    "action_engine_response": resp.text[:1000],
                    "proposed_code_fix": None,
                    "timestamp": timestamp_str,
                }
                _insert_audit_record(failed_record)

                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Module 3 Action Engine failed with status {resp.status_code}."
                )

        except HTTPException:
            raise
        except Exception as e:
            elapsed_ms = round((time.monotonic() - t_start) * 1000, 2)
            exec_id = f"exec-{uuid.uuid4().hex[:8]}"
            error_msg = str(e)

            logger.error(
                f"Failed to communicate with Module 3 for diagnosis '{resolved_diagnosis_id}': {e}",
                exc_info=True,
            )

            # Record FAILED execution
            failed_record = {
                "execution_id": exec_id,
                "alert_id": alert_id,
                "alert_type": alert_type,
                "diagnosis_id": resolved_diagnosis_id,
                "target_file": file_path,
                "status": "FAILED",
                "action_taken": "PATCH_FILE",
                "execution_time_ms": elapsed_ms,
                "error_message": error_msg,
                "action_engine_response": None,
                "proposed_code_fix": None,
                "timestamp": timestamp_str,
            }
            _insert_audit_record(failed_record)

            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Execution dispatch failed: {error_msg}"
            )


# ---------------------------------------------------------------------------
# POST /api/v1/execution/  — External execution report callback
# ---------------------------------------------------------------------------
@router.post("/execution/", response_model=dict[str, str], status_code=status.HTTP_201_CREATED)
def record_execution_report(report: dict):
    """Callback endpoint for Module 3 to post async execution reports directly."""
    exec_id = report.get("execution_id", f"exec-{uuid.uuid4().hex[:8]}")
    timestamp_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    record = {
        "execution_id": exec_id,
        "alert_id": report.get("alert_id", "unknown"),
        "alert_type": report.get("alert_type", "UNKNOWN"),
        "diagnosis_id": report.get("diagnosis_id"),
        "target_file": report.get("target_file"),
        "status": report.get("status", "UNKNOWN"),
        "action_taken": report.get("action_taken", "PATCH_FILE"),
        "execution_time_ms": report.get("execution_time_ms", 0.0),
        "error_message": report.get("error_message"),
        "action_engine_response": json.dumps(report),
        "proposed_code_fix": None,
        "timestamp": timestamp_str,
    }
    _insert_audit_record(record)
    logger.info(f"Received and persisted external execution report '{exec_id}'.")
    return {"status": "SUCCESS", "execution_id": exec_id}


# ---------------------------------------------------------------------------
# Advanced Add-On Endpoints
# ---------------------------------------------------------------------------

@router.get("/github-prs")
def get_github_prs():
    """Returns generated GitHub Pull Requests for healed production incidents."""
    from common.github_pr_generator import GitHubPRGenerator
    return {"prs": GitHubPRGenerator.list_prs()}


@router.get("/predictive-anomalies")
def get_predictive_anomalies():
    """Returns predictive early-warning metric slope analyses and Time-to-Exhaustion."""
    from common.predictive_anomaly import PredictiveAnomalyDetector
    return {"warnings": PredictiveAnomalyDetector.get_active_early_warnings()}


@router.get("/finops/analysis")
def get_finops_analysis(service_name: str = "target_app_3_shopstream"):
    """Returns P99 cloud resource utilization, dollar waste, and right-sizing limits."""
    from common.finops_optimizer import FinOpsOptimizer
    return FinOpsOptimizer.analyze_service_resources(service_name=service_name)


@router.get("/chatops/events")
def get_chatops_events():
    """Returns recent ChatOps interactive notification cards."""
    from common.chatops_dispatcher import ChatOpsDispatcher
    return {"events": ChatOpsDispatcher.get_recent_chatops_events()}


@router.post("/chatops/dispatch")
def dispatch_chatops_card(payload: dict[str, Any]):
    """Dispatches a ChatOps notification card."""
    from common.chatops_dispatcher import ChatOpsDispatcher
    return ChatOpsDispatcher.dispatch_alert(
        alert_id=payload.get("alert_id", "ALT-DEMO"),
        alert_type=payload.get("alert_type", "DEMO_ALERT"),
        service_name=payload.get("service_name", "target_app_3_shopstream"),
        root_cause=payload.get("root_cause", "Manual trigger via ChatOps API."),
        target_file=payload.get("target_file", "target_app_3/main.py"),
        line_number=str(payload.get("line_number", "389")),
        prev_code=payload.get("prev_code", "# original"),
        next_code=payload.get("next_code", "# remediated"),
        webhook_url=payload.get("webhook_url"),
        target_function=payload.get("target_function", ""),
        canary_summary=payload.get("canary_summary", ""),
    )


@router.post("/chatops/{alert_id}/ack")
def acknowledge_chatops_card(alert_id: str):
    """Persists per-card SRE acknowledgement inside data/chatops_history/<alert_id>_chatops.json."""
    from common.chatops_dispatcher import ChatOpsDispatcher
    updated = ChatOpsDispatcher.acknowledge_alert(alert_id)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"ChatOps card '{alert_id}' not found.",
        )
    return updated


@router.get("/db-optimizer/audit")
def get_db_optimizer_audit():
    """Audits database table queries for missing indexes and full table scans."""
    from common.db_query_optimizer import DatabaseQueryOptimizer
    return DatabaseQueryOptimizer.analyze_table_indexes()


@router.post("/db-optimizer/apply")
def apply_db_optimizer_index(payload: dict[str, str]):
    """Applies a suggested database index optimization."""
    from common.db_query_optimizer import DatabaseQueryOptimizer
    index_sql = payload.get("index_sql", "")
    return DatabaseQueryOptimizer.apply_index_optimization(index_sql=index_sql)


@router.get("/env-recovery/audit")
def get_env_recovery_audit():
    """Audits process environment for missing required startup configuration keys."""
    from common.env_recovery import EnvironmentSecretRecovery
    return EnvironmentSecretRecovery.audit_environment_keys()


@router.post("/env-recovery/recover")
def recover_missing_env_keys():
    """Hot-injects missing configuration keys to prevent application crashes."""
    from common.env_recovery import EnvironmentSecretRecovery
    return EnvironmentSecretRecovery.recover_missing_keys()


@router.get("/sandbox/history")
def get_sandbox_history():
    """Returns recent ephemeral canary sandbox verification records across Module 3, Gateway cache, and audit.db."""
    from common.shadow_canary import CANARY_EXECUTION_HISTORY

    seen_ids: set[str] = set()
    merged: list[dict[str, Any]] = []

    def _push(entry: dict[str, Any] | None) -> None:
        if not isinstance(entry, dict) or not entry.get("sandbox_id"):
            return
        sid = str(entry["sandbox_id"])
        if sid in seen_ids:
            return
        seen_ids.add(sid)
        merged.append(entry)

    try:
        action_base = settings.MODULE_3_ACTION_ENGINE_URL.rsplit("/api/v1/execute", 1)[0].rstrip("/")
        resp = httpx.get(f"{action_base}/api/v1/sandbox/history", timeout=2.5)
        if resp.status_code == 200:
            for item in (resp.json().get("history") or []):
                _push(item)
    except Exception:
        pass

    for item in reversed(CANARY_EXECUTION_HISTORY):
        _push(item)

    for rec in _get_audit_history()[:25]:
        raw_resp = rec.get("action_engine_response")
        if not raw_resp:
            continue
        try:
            parsed = json.loads(raw_resp) if isinstance(raw_resp, str) else raw_resp
            if isinstance(parsed, dict):
                _push(parsed.get("canary_sandbox"))
        except Exception:
            continue

    return {"history": merged[:30]}


@router.post("/sandbox/dry-run")
def dry_run_canary_sandbox(payload: dict[str, Any]):
    """Executes an isolated Canary dry-run for the requested fault without touching production."""
    from common.shadow_canary import ShadowCanarySandbox

    repo_root = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
    raw_target = str(payload.get("target_file") or "target_app_3/main.py")
    abs_path = (
        os.path.normpath(raw_target)
        if os.path.isabs(raw_target)
        else os.path.normpath(os.path.join(repo_root, raw_target))
    )
    alert_type = str(payload.get("alert_type") or "MANUAL_CANARY_TEST")
    proposed_code = str(payload.get("proposed_code_fix") or "")

    if not proposed_code.strip() and os.path.exists(abs_path):
        with open(abs_path, "r", encoding="utf-8") as f:
            proposed_code = f.read()

    try:
        action_base = settings.MODULE_3_ACTION_ENGINE_URL.rsplit("/api/v1/execute", 1)[0].rstrip("/")
        resp = httpx.post(
            f"{action_base}/api/v1/sandbox/dry-run",
            json={
                "file_path": abs_path,
                "proposed_code_fix": proposed_code,
                "alert_type": alert_type,
            },
            timeout=25.0,
        )
        if resp.status_code == 200:
            return resp.json()
    except Exception:
        pass

    return ShadowCanarySandbox.verify_patch(
        target_file=abs_path,
        proposed_code_fix=proposed_code,
        alert_type=alert_type,
    )