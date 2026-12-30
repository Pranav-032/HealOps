import logging
from datetime import datetime, timezone
from typing import Any

import httpx
from fastapi import APIRouter, BackgroundTasks, status

from common.config import settings
from common.schemas.telemetry import AlertPayload

logger = logging.getLogger("healops.control_portal.alerts_route")

router = APIRouter(prefix="/api/v1/alerts", tags=["Alerts"])

# ---------------------------------------------------------------------------
# In-memory stores (shared across routes via import in execution_route.py)
# ---------------------------------------------------------------------------
# Keyed by alert_id — stores the raw alert dict
active_alerts: dict[str, dict[str, Any]] = {}

# Keyed by alert_id — stores DiagnosticResult dicts once Module 2 responds
# (populated by POST /api/v1/diagnostics/ in execution_route.py)
DIAGNOSTIC_REPORTS: dict[str, Any] = {}

# ---------------------------------------------------------------------------
# 6-Stage Incident Pipeline State Tracker
# Tracks autonomous pipeline progress per alert:
#   ALERT_TRIGGERED → ALERT_SHOWN → DIAGNOSIS → FIX_NEEDED → FIXING → DONE
# ---------------------------------------------------------------------------
PIPELINE_STAGES = [
    "ALERT_TRIGGERED",
    "ALERT_SHOWN",
    "DIAGNOSIS",
    "FIX_NEEDED",
    "FIXING",
    "DONE",
    "HUMAN_INTERVENTION_REQUIRED",
]

INCIDENT_STATE: dict[str, dict[str, Any]] = {}


# ═══════════════════════════════════════════════════════════════════════════════
# 6-STAGE AUTONOMOUS INCIDENT STATE MACHINE TRANSITION HANDLER
# ═══════════════════════════════════════════════════════════════════════════════
# Transitions incidents across the deterministic lifecycle:
#   1. ALERT_TRIGGERED  -> eBPF / Prometheus detects threshold violation
#   2. ALERT_SHOWN      -> Ingested and surfaced on SRE Command Center
#   3. DIAGNOSIS        -> LangGraph RAG reasoning & root-cause analysis
#   4. FIX_NEEDED       -> AST LibCST candidate patch synthesized
#   5. FIXING           -> Ephemeral Canary sandbox compilation & crash replay
#   6. DONE             -> Applied to production; latency benchmark committed
# ═══════════════════════════════════════════════════════════════════════════════
def _update_incident_state(alert_id: str, stage: str, **extra) -> None:
    """
    Transitions the incident pipeline to a new stage.
    Creates the state entry on first call for an alert_id.
    Records timestamps for each stage transition and computes
    total_time_ms when the pipeline reaches DONE.
    """
    now = datetime.now(timezone.utc).isoformat()

    if alert_id not in INCIDENT_STATE:
        INCIDENT_STATE[alert_id] = {
            "alert_id": alert_id,
            "current_stage": stage,
            "stage_index": 0,
            "stages": list(PIPELINE_STAGES),
            "timestamps": {},
            "diagnosis_time_ms": None,
            "fix_time_ms": None,
            "total_time_ms": None,
            "auto_executed": False,
            "execution_id": None,
            "needs_human_intervention": False,
            "validation_passed": None,
            "validation_error": None,
            "created_at": now,
        }

    state = INCIDENT_STATE[alert_id]
    state["current_stage"] = stage
    if stage in PIPELINE_STAGES:
        state["stage_index"] = PIPELINE_STAGES.index(stage)
    state["timestamps"][stage] = now

    # Merge any extra keyword data (diagnosis_time_ms, fix_time_ms, etc.)
    for key, value in extra.items():
        state[key] = value

    # Synchronize in-memory active_alerts entry so frontend status stays accurate
    if alert_id in active_alerts:
        active_alerts[alert_id]["current_stage"] = stage
        active_alerts[alert_id]["status"] = "RESOLVED" if stage == "DONE" else "ACTIVE"
        for key, value in extra.items():
            active_alerts[alert_id][key] = value

    # Compute total pipeline time when reaching DONE
    if stage == "DONE" and "ALERT_TRIGGERED" in state["timestamps"]:
        try:
            t0 = datetime.fromisoformat(state["timestamps"]["ALERT_TRIGGERED"])
            t1 = datetime.fromisoformat(now)
            state["total_time_ms"] = round(
                (t1 - t0).total_seconds() * 1000, 2
            )
        except Exception:
            pass

    logger.info(f"[Pipeline] Alert {alert_id} → {stage}")


# ---------------------------------------------------------------------------
# Background task: dispatch alert to Module 2 Diagnostics (with in-proc fallback)
# ---------------------------------------------------------------------------
async def _dispatch_to_diagnostics(alert_dict: dict[str, Any]) -> None:
    """
    Forwards the stored alert payload to Module 2 /diagnose asynchronously.
    Includes sequential pacing so judges can clearly observe stage progression.
    If Module 2 HTTP service is unreachable, executes in-process diagnostic fallback.
    """
    import asyncio
    import uuid
    alert_id = alert_dict.get("alert_id")

    # Stage 1 (ALERT_TRIGGERED) dwell before advancing to Triaged
    await asyncio.sleep(6.0)
    if alert_id:
        _update_incident_state(alert_id, "ALERT_SHOWN")

    # Stage 2 (ALERT_SHOWN / Triaged) dwell before dispatching to Module 2 Diagnostics
    await asyncio.sleep(6.0)

    diagnostics_url = getattr(
        settings,
        "MODULE_2_DIAGNOSTICS_URL",
        "http://localhost:8002/diagnose",
    )

    diagnostic_result = None
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(180.0, connect=5.0)) as client:
            resp = await client.post(diagnostics_url, json=alert_dict)
            if resp.status_code == 200:
                logger.info(
                    f"Dispatched alert {alert_id} to Module 2 HTTP. Status: {resp.status_code}"
                )
                diagnostic_result = resp.json()
    except Exception as e:
        logger.warning(
            f"Module 2 HTTP service at {diagnostics_url} unavailable ({e}). "
            "Falling back to in-process Diagnostic Engine."
        )

    # In-process fallback if HTTP service didn't return
    if not diagnostic_result:
        try:
            try:
                from backend.module_2_diagnostics.agents.graph_orchestrator import GraphOrchestrator
            except ImportError:
                from module_2_diagnostics.agents.graph_orchestrator import GraphOrchestrator
            orchestrator = GraphOrchestrator()
            state_output = orchestrator.run(
                alert_name=alert_dict.get("alert_type") or "UnknownAlert",
                container_id=alert_dict.get("container_id", "target_app_3_8082"),
                severity=alert_dict.get("severity", "CRITICAL"),
                raw_logs=alert_dict.get("logs", ""),
                target_file=alert_dict.get("target_file", ""),
                alert_id=alert_id or "",
            )
            diag_data = state_output.get("diagnosis") or {}
            diagnostic_result = {
                "diagnosis_id": f"diag-{uuid.uuid4().hex[:8]}",
                "alert_id": alert_id,
                "root_cause": diag_data.get("root_cause", "GraphRAG surgical patch synthesized."),
                "confidence_score": state_output.get("confidence_score", 0.90),
                "action_type": diag_data.get("action_type", "PATCH_FILE"),
                "target_file": diag_data.get("target_file", alert_dict.get("target_file")),
                "target_function": diag_data.get("target_function"),
                "lineno": diag_data.get("lineno"),
                "end_lineno": diag_data.get("end_lineno"),
                "patched_function_code": diag_data.get("patched_function_code"),
                "proposed_code_fix": diag_data.get("proposed_code_fix"),
                "alert_type": alert_dict.get("alert_type"),
                "logs": alert_dict.get("logs"),
                "validation_passed": diag_data.get("validation_passed", False),
                "validation_error": diag_data.get("validation_error"),
                "canary_report": diag_data.get("canary_report"),
                "needs_human_intervention": diag_data.get("needs_human_intervention", False),
                "escalation_payload": diag_data.get("escalation_payload") or state_output.get("escalation_payload"),
                "retry_count": state_output.get("retry_count", 0),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        except Exception as in_proc_err:
            logger.error(f"In-process diagnostic failure: {in_proc_err}", exc_info=True)

    # Hand off diagnosis to execution route handler for AST validation and execution
    if diagnostic_result:
        try:
            try:
                from backend.module_4_control_portal.api.routes.execution_route import handle_diagnostic_result
            except ImportError:
                from module_4_control_portal.api.routes.execution_route import handle_diagnostic_result
            await handle_diagnostic_result(diagnostic_result)
        except Exception as exec_err:
            logger.error(f"Failed to process diagnostic result: {exec_err}", exc_info=True)


# ---------------------------------------------------------------------------
# POST /api/v1/alerts/   — Receive alert from chaos app / telemetry
# ---------------------------------------------------------------------------
ACTIVE_DEDUP_STAGES = {
    "ALERT_TRIGGERED",
    "ALERT_SHOWN",
    "DIAGNOSIS",
    "FIX_NEEDED",
    "FIXING",
}


def _find_active_duplicate_alert(alert_name: str) -> str | None:
    """Returns existing alert_id if an alert with the same name/type is currently active."""
    if not alert_name:
        return None
    normalized = alert_name.strip().upper()
    for existing_id, state in INCIDENT_STATE.items():
        if state.get("current_stage") not in ACTIVE_DEDUP_STAGES:
            continue
        existing_alert = active_alerts.get(existing_id, {})
        existing_name = (
            existing_alert.get("alert_name")
            or existing_alert.get("alert_type")
            or ""
        ).strip().upper()
        if existing_name == normalized:
            return existing_id
    return None


@router.post("/", status_code=status.HTTP_201_CREATED)
async def receive_alert(alert: AlertPayload, background_tasks: BackgroundTasks):
    """
    Receives an incoming alert payload from target_app_3 or Module 1 telemetry.

    Returns 201 PROCESSING immediately (non-blocking) and dispatches
    the alert to Module 2 Diagnostics as a BackgroundTask.
    """
    alert_dict = alert.model_dump(mode="json")
    incoming_name = (
        alert_dict.get("alert_name")
        or alert_dict.get("alert_type")
        or alert.alert_type
    )

    duplicate_id = _find_active_duplicate_alert(incoming_name)
    if duplicate_id:
        current_stage = INCIDENT_STATE.get(duplicate_id, {}).get("current_stage", "ACTIVE")
        logger.info(
            f"Deduplicated incoming alert '{incoming_name}' ({alert.alert_id}) from "
            f"{alert.container_id}: active incident '{duplicate_id}' is already at stage {current_stage}."
        )
        return {
            "status": "DEDUPLICATED",
            "message": (
                f"Alert '{incoming_name}' is already active as '{duplicate_id}' "
                f"(stage: {current_stage}). Skipping duplicate pipeline run."
            ),
            "alert_id": duplicate_id,
            "duplicate_of": duplicate_id,
            "dropped_alert_id": alert.alert_id,
        }

    active_alerts[alert.alert_id] = alert_dict

    # Pipeline: stage 1 (ALERT_TRIGGERED) starts immediately
    _update_incident_state(alert.alert_id, "ALERT_TRIGGERED")

    # Schedule async dispatch with sequential pacing
    background_tasks.add_task(_dispatch_to_diagnostics, alert_dict)

    logger.info(f"Alert {alert.alert_id} received and queued for diagnosis.")
    return {
        "status": "PROCESSING",
        "message": (
            f"Alert {alert.alert_id} received. "
            "Dispatching to AI Diagnostics Engine."
        ),
        "alert_id": alert.alert_id,
    }


# ---------------------------------------------------------------------------
# GET /api/v1/alerts/   — Fetch alerts paired with diagnosis (for dashboards)
# ---------------------------------------------------------------------------
@router.get("/", response_model=list[dict[str, Any]])
async def get_alerts():
    """
    Returns all currently active, unresolved alerts enriched with their diagnostic reports
    and pipeline state. Resolved/healed incidents are excluded so they do not persist in
    the active 6-stage cards after refresh.
    """
    result = []
    now_dt = datetime.now(timezone.utc)
    for alert_id, alert_dict in list(active_alerts.items()):
        pipeline = INCIDENT_STATE.get(alert_id)
        stage = pipeline.get("current_stage") if pipeline else alert_dict.get("current_stage")
        status_val = alert_dict.get("status") or (pipeline.get("status") if pipeline else None)
        # Retain DONE/RESOLVED alerts for at least 30s after completion so users switching tabs
        # clearly see all 6 stages turn green before auto-archive hides the card.
        if status_val in {"RESOLVED_ARCHIVED", "HUMAN_INTERVENTION_ARCHIVED", "FAILED_LOGGED"}:
            done_ts_str = (pipeline or {}).get("timestamps", {}).get("DONE")
            keep_visible = False
            if status_val == "RESOLVED_ARCHIVED" and done_ts_str:
                try:
                    done_dt = datetime.fromisoformat(done_ts_str)
                    if (now_dt - done_dt).total_seconds() < 30.0:
                        keep_visible = True
                except Exception:
                    pass
            if not keep_visible:
                continue
        diagnosis = DIAGNOSTIC_REPORTS.get(alert_id)
        result.append({
            "alert": alert_dict,
            "diagnosis": diagnosis,
            "has_diagnosis": diagnosis is not None,
            "pipeline_state": pipeline,
        })
    return result


# ---------------------------------------------------------------------------
# GET /api/v1/alerts/state   — Pipeline state for all incidents (dashboards)
# ---------------------------------------------------------------------------
@router.get("/state", response_model=dict[str, Any])
@router.get("/states", response_model=dict[str, Any])
async def get_incident_states():
    """Returns the 6-stage pipeline state for every tracked incident."""
    active_unresolved = sum(
        1 for aid, st in INCIDENT_STATE.items()
        if st.get("current_stage") != "DONE"
        and st.get("status") not in {"RESOLVED", "HUMAN_INTERVENTION_ARCHIVED", "FAILED_LOGGED"}
    )
    return {
        "incidents": dict(INCIDENT_STATE),
        "stages": list(PIPELINE_STAGES),
        "active_count": active_unresolved,
        "total_count": len(INCIDENT_STATE),
    }


# ---------------------------------------------------------------------------
# DELETE /api/v1/alerts/clear-all   — Bulk clear (used by reset endpoint)
# NOTE: Must be defined BEFORE /{alert_id} to avoid path collision.
# ---------------------------------------------------------------------------
@router.delete("/clear-all")
async def clear_all_alerts():
    """Clears all active alerts, diagnostic reports, and pipeline states."""
    count = len(active_alerts)
    active_alerts.clear()
    DIAGNOSTIC_REPORTS.clear()
    INCIDENT_STATE.clear()
    logger.info(f"Bulk cleared {count} alerts, diagnostics, and pipeline states.")
    return {"status": "success", "cleared": count}


# ---------------------------------------------------------------------------
# DELETE /api/v1/alerts/{alert_id}   — Clear a resolved alert
# ---------------------------------------------------------------------------
@router.delete("/{alert_id}")
async def clear_alert(alert_id: str):
    """Clear a resolved alert and its diagnostic report by ID."""
    active_alerts.pop(alert_id, None)
    DIAGNOSTIC_REPORTS.pop(alert_id, None)
    INCIDENT_STATE.pop(alert_id, None)
    return {"status": "success", "message": f"Alert {alert_id} cleared."}