"""
HealOps Ephemeral Shadow Canary Sandbox.

Executes pre-flight AST compilation, isolated workspace cloning, and a real
subprocess FastAPI `TestClient` execution against an ephemeral SQLite DB copy
to reproduce the exact failing endpoint/defect before promoting any candidate patch.
"""

from __future__ import annotations

import ast
import json
import logging
import os
import shutil
import subprocess
import sys
import time
import uuid
from typing import Any

logger = logging.getLogger("healops.canary_sandbox")

_REPO_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
_SANDBOX_BASE_DIR = os.path.join(_REPO_ROOT, "backend", "data", "canary_sandbox")

# In-memory audit history of canary runs (available to SRE Dashboard)
CANARY_EXECUTION_HISTORY: list[dict[str, Any]] = []


_ISOLATED_PROBE_RUNNER = r'''
import json
import os
import sys
import tempfile
import threading
import time

sandbox_app_dir = sys.argv[1]
alert_type = (sys.argv[2] or "UNKNOWN").upper()
module_file = sys.argv[3]

sys.path.insert(0, sandbox_app_dir)
os.environ["SHOPSTREAM_PORT"] = "18082"

results = {"ok": False, "probes": [], "error": None}

try:
    import main as target_mod
    from fastapi.testclient import TestClient

    # Isolate SQLite DB and alert dispatcher per canary run so production is never touched
    iso_db = os.path.join(sandbox_app_dir, "canary_shopstream.db")
    target_mod.DB_PATH = iso_db
    target_mod.dispatch_healops_alert = lambda *a, **kw: None
    target_mod._init_db()

    _last_canary_tb = []

    @target_mod.app.middleware("http")
    async def _canary_capture_exc(request, call_next):
        try:
            return await call_next(request)
        except Exception:
            import traceback as _tb
            _last_canary_tb.append(_tb.format_exc()[-900:])
            raise

    def _resp_detail(resp) -> str:
        if _last_canary_tb:
            return _last_canary_tb[-1]
        return (resp.text or "")[:300]

    with TestClient(target_mod.app, raise_server_exceptions=False) as client:
        # 1. Baseline invariant probes (must return HTTP 200)
        for ep in ["/health", "/api/products", "/api/inventory"]:
            _last_canary_tb.clear()
            t0 = time.monotonic()
            resp = client.get(ep)
            lat = round((time.monotonic() - t0) * 1000, 2)
            if resp.status_code != 200:
                raise AssertionError(f"Baseline endpoint {ep} returned HTTP {resp.status_code}: {_resp_detail(resp)}")
            results["probes"].append({
                "name": f"BASELINE_HTTP_{ep}",
                "status": "PASSED",
                "details": f"GET {ep} returned HTTP 200",
                "latency_ms": lat,
            })

        # 2. Alert-specific crash reproduction HTTP/runtime probes
        t_probe = time.monotonic()
        probe_detail = ""
        _last_canary_tb.clear()

        if "COUPON" in alert_type or "ZERODIV" in alert_type:
            r_val = client.get("/api/coupon/validate?code=FLASH100&cart_total=5000")
            if r_val.status_code != 200:
                raise AssertionError(f"/api/coupon/validate returned HTTP {r_val.status_code}: {_resp_detail(r_val)}")
            r_crash = client.post("/cause-coupon-crash")
            if r_crash.status_code >= 500:
                raise AssertionError(f"/cause-coupon-crash returned HTTP {r_crash.status_code}: {_resp_detail(r_crash)}")
            body_txt = r_crash.text or ""
            if "FAULT_TRIGGERED" in body_txt or "ZeroDivisionError" in body_txt:
                raise AssertionError(f"/cause-coupon-crash still triggered ZeroDivisionError: {body_txt[:300]}")
            probe_detail = "Replayed FLASH100 via HTTP GET /api/coupon/validate & POST /cause-coupon-crash: HTTP 200, 0 ZeroDivisionError."

        elif "PRODUCT" in alert_type or "DETAIL" in alert_type or "NONETYPE" in alert_type or "TYPEERROR" in alert_type:
            r_prod = client.get("/api/products/LT-DELL-XPS15")
            if r_prod.status_code != 200:
                raise AssertionError(f"/api/products/LT-DELL-XPS15 returned HTTP {r_prod.status_code}: {_resp_detail(r_prod)}")
            r_crash = client.get("/cause-product-crash")
            if r_crash.status_code != 200:
                raise AssertionError(f"/cause-product-crash returned HTTP {r_crash.status_code}: {_resp_detail(r_crash)}")
            probe_detail = "Replayed GET /api/products/LT-DELL-XPS15 (specs=None): HTTP 200."

        elif "KEYERROR" in alert_type or "SCHEMA" in alert_type:
            r_key = client.post("/cause-fault-4")
            if r_key.status_code != 200:
                raise AssertionError(f"/cause-fault-4 returned HTTP {r_key.status_code}: {_resp_detail(r_key)}")
            probe_detail = "Replayed POST /cause-fault-4 with missing payment_details: HTTP 200."

        elif "ENV_VAR" in alert_type or "SECRET" in alert_type:
            os.environ.pop("PAYMENT_SECRET_KEY", None)
            r_env = client.post("/cause-fault-6")
            if r_env.status_code != 200:
                raise AssertionError(f"/cause-fault-6 returned HTTP {r_env.status_code}: {_resp_detail(r_env)}")
            probe_detail = "Replayed POST /cause-fault-6 without PAYMENT_SECRET_KEY: HTTP 200."

        elif "DB_CONN" in alert_type:
            r_db = client.post("/cause-fault-5")
            if r_db.status_code != 200:
                raise AssertionError(f"/cause-fault-5 returned HTTP {r_db.status_code}: {_resp_detail(r_db)}")
            with open(os.path.join(sandbox_app_dir, module_file), "r", encoding="utf-8") as mf:
                msrc = mf.read()
            fn_src = msrc[msrc.find("def fetch_order_analytics_leaky"):msrc.find("def fetch_order_analytics_leaky") + 1200]
            if "with " not in fn_src and ".close()" not in fn_src:
                raise AssertionError("fetch_order_analytics_leaky still lacks context manager or close().")
            probe_detail = "Replayed POST /cause-fault-5 and verified connection closure."

        elif "SESSION" in alert_type or "MEMORY" in alert_type or "HEAP" in alert_type or "LEAK" in alert_type:
            target_mod.ANALYTICS_STREAM.clear()
            target_mod.PRODUCT_VIEW_LOG.clear()
            r_leak = client.post("/cause-memory-leak?cycles=550")
            if r_leak.status_code != 200:
                raise AssertionError(f"/cause-memory-leak returned HTTP {r_leak.status_code}: {_resp_detail(r_leak)}")
            buf_len = max(len(target_mod.ANALYTICS_STREAM), len(target_mod.PRODUCT_VIEW_LOG))
            if buf_len > 505:
                raise AssertionError(f"PRODUCT_VIEW_LOG/ANALYTICS_STREAM exceeded 500-entry bound after 550 views: len={buf_len} (expected <= 500)")
            probe_detail = f"Replayed 550 view events: buffer bounded at {buf_len} entries."

        elif "INVENTORY" in alert_type or "RACE" in alert_type:
            codes = []
            def _buy(idx):
                resp_c = client.post(
                    "/api/orders/checkout",
                    json={
                        "customer_name": f"CanaryUser{idx}",
                        "email": f"canary{idx}@example.com",
                        "cart_items": [{"sku": "LT-DELL-XPS15", "quantity": 8}],
                        "payment_method": "UPI",
                    },
                )
                codes.append(resp_c.status_code)
            t1 = threading.Thread(target=_buy, args=(1,))
            t2 = threading.Thread(target=_buy, args=(2,))
            t1.start(); t2.start(); t1.join(); t2.join()
            inv = client.get("/api/inventory").json()
            rem = inv["LT-DELL-XPS15"]["stock"]
            if rem < 0 or sorted(codes) != [201, 409]:
                raise AssertionError(f"Concurrent checkout race failed: codes={codes}, remaining_stock={rem}")
            probe_detail = f"Replayed concurrent checkouts (qty 8+8 vs stock 12): HTTP {codes}, stock={rem}."

        elif "REDOS" in alert_type:
            t_rx = time.monotonic()
            _ = target_mod.validate_promo_input("A" * 26 + "!")
            rx_ms = (time.monotonic() - t_rx) * 1000
            if rx_ms > 200:
                raise AssertionError(f"ReDoS backtracking still slow: {rx_ms:.1f}ms > 200ms")
            probe_detail = f"Replayed crafted 27-char ReDoS input in {rx_ms:.2f}ms (<200ms SLA)."

        elif "DEADLOCK" in alert_type:
            r_dl = client.post("/cause-fault-8")
            if r_dl.status_code != 200:
                raise AssertionError(f"/cause-fault-8 returned HTTP {r_dl.status_code}: {_resp_detail(r_dl)}")
            probe_detail = "Replayed POST /cause-fault-8 (atomic_bundle_decrement): HTTP 200."

        elif "N_PLUS_1" in alert_type or "N+1" in alert_type:
            r_n1 = client.post("/cause-fault-10")
            if r_n1.status_code != 200:
                raise AssertionError(f"/cause-fault-10 returned HTTP {r_n1.status_code}: {_resp_detail(r_n1)}")
            probe_detail = "Replayed POST /cause-fault-10 (get_orders_with_lifetime_value): HTTP 200."

        elif "TIMEOUT" in alert_type:
            seen_timeouts = []
            orig_requests_get = target_mod.requests.get

            def _canary_timeout_probe_get(url, *args, **kwargs):
                t_val = kwargs.get("timeout")
                seen_timeouts.append(t_val)
                if t_val is None or (isinstance(t_val, (int, float)) and t_val <= 0):
                    raise RuntimeError("verify_with_payment_gateway() called requests.get() without a positive timeout= argument.")
                raise target_mod.requests.exceptions.ReadTimeout("Simulated 30s upstream gateway stall in Canary Sandbox")

            target_mod.requests.get = _canary_timeout_probe_get
            try:
                gw_res = target_mod.verify_with_payment_gateway("canary-timeout-tok")
                if not seen_timeouts or any(t is None or (isinstance(t, (int, float)) and t <= 0) for t in seen_timeouts):
                    raise AssertionError(f"verify_with_payment_gateway did not enforce timeout= on requests.get(): {seen_timeouts}")
                if not isinstance(gw_res, dict):
                    raise AssertionError(f"verify_with_payment_gateway returned non-dict response: {gw_res!r}")
                r_to = client.post("/cause-fault-7")
                if r_to.status_code != 200:
                    raise AssertionError(f"/cause-fault-7 returned HTTP {r_to.status_code}: {_resp_detail(r_to)}")
                probe_detail = f"Replayed verify_with_payment_gateway() & POST /cause-fault-7 under simulated ReadTimeout (timeout={seen_timeouts[0]}): HTTP 200."
            finally:
                target_mod.requests.get = orig_requests_get

        else:
            # Generic checkout smoke probe
            r_chk = client.post(
                "/api/orders/checkout",
                json={
                    "customer_name": "CanarySmoke",
                    "email": "canary@example.com",
                    "cart_items": [{"sku": "SN-NIKE-AIR1", "quantity": 1}],
                    "payment_method": "UPI",
                },
            )
            if r_chk.status_code != 201:
                raise AssertionError(f"Checkout smoke test returned HTTP {r_chk.status_code}: {r_chk.text[:300]}")
            probe_detail = "Executed full FastAPI TestClient checkout & catalog smoke tests (HTTP 200/201)."

        results["probes"].append({
            "name": "ISOLATED_HTTP_REPLAY_PROBE",
            "status": "PASSED",
            "details": probe_detail,
            "latency_ms": round((time.monotonic() - t_probe) * 1000, 2),
        })
        results["ok"] = True

except Exception as exc:
    results["ok"] = False
    results["error"] = f"{type(exc).__name__}: {exc}"
    results["probes"].append({
        "name": "ISOLATED_HTTP_REPLAY_PROBE",
        "status": "FAILED",
        "details": results["error"],
        "latency_ms": 0.0,
    })

print(json.dumps(results))
sys.exit(0 if results["ok"] else 1)
'''


class ShadowCanarySandbox:
    """Manages isolated temp workspace pre-flight patch verification and automatic clean-up."""

    @classmethod
    def get_history(cls, limit: int = 20) -> list[dict[str, Any]]:
        return list(reversed(CANARY_EXECUTION_HISTORY[-limit:]))

    @classmethod
    def verify_patch(
        cls,
        target_file: str,
        proposed_code_fix: str,
        alert_type: str = "UNKNOWN",
    ) -> dict[str, Any]:
        """
        Spawns an ephemeral isolated copy of the target app directory, applies the
        candidate patch, boots an isolated FastAPI `TestClient` subprocess against an
        isolated DB copy, replays the failing HTTP endpoint/payload, and cleans up.
        Returns `verified=False` on ANY syntax error, HTTP 500, timeout, or exception.
        """
        t_start = time.monotonic()
        sandbox_id = f"canary-{uuid.uuid4().hex[:8]}"
        sandbox_dir = os.path.join(_SANDBOX_BASE_DIR, sandbox_id)

        syntax_valid = False
        ast_nodes_count = 0
        error_message = None
        probes: list[dict[str, Any]] = []
        status = "SANDBOX_VERIFICATION_FAILED"
        verification_note = ""

        try:
            if not proposed_code_fix or not proposed_code_fix.strip():
                raise ValueError("Empty proposed_code_fix rejected by canary sandbox.")

            # 1. Clone target application directory into isolated sandbox workspace
            abs_target = os.path.abspath(target_file) if target_file else ""
            src_app_dir = (
                os.path.dirname(abs_target)
                if abs_target and os.path.isdir(os.path.dirname(abs_target))
                else os.path.join(_REPO_ROOT, "target_app_3")
            )
            os.makedirs(_SANDBOX_BASE_DIR, exist_ok=True)
            shutil.copytree(
                src_app_dir,
                sandbox_dir,
                ignore=shutil.ignore_patterns(
                    "__pycache__",
                    ".ruff_cache",
                    ".pytest_cache",
                    "*.db-wal",
                    "*.db-shm",
                    ".drained_*",
                    ".main_faulty_backup.py",
                ),
            )

            target_name = os.path.basename(abs_target) if abs_target else "main.py"
            sandbox_file = os.path.join(sandbox_dir, target_name)

            # 2. Write candidate patch exclusively inside isolated sandbox
            with open(sandbox_file, "w", encoding="utf-8") as f:
                f.write(proposed_code_fix)

            # 3. Bytecode Compilation & AST Audit
            t_comp = time.monotonic()
            compile(proposed_code_fix, sandbox_file, "exec")
            parsed_ast = ast.parse(proposed_code_fix)
            ast_nodes_count = sum(1 for _ in ast.walk(parsed_ast))
            func_names = [
                node.name
                for node in ast.walk(parsed_ast)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            ]
            syntax_valid = True
            probes.append({
                "name": "COMPILATION_AND_AST_AUDIT",
                "status": "PASSED",
                "details": f"Compiled cleanly; {ast_nodes_count} AST nodes across {len(func_names)} functions.",
                "latency_ms": round((time.monotonic() - t_comp) * 1000, 2),
            })

            # 4. Run isolated TestClient subprocess executing real HTTP probes
            runner_path = os.path.join(sandbox_dir, "_canary_probe_runner.py")
            with open(runner_path, "w", encoding="utf-8") as rf:
                rf.write(_ISOLATED_PROBE_RUNNER)

            proc = subprocess.run(
                [sys.executable, runner_path, sandbox_dir, alert_type or "UNKNOWN", target_name],
                cwd=sandbox_dir,
                capture_output=True,
                text=True,
                timeout=20,
            )

            stdout_lines = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
            probe_payload = None
            for ln in reversed(stdout_lines):
                if ln.startswith("{"):
                    try:
                        probe_payload = json.loads(ln)
                        break
                    except json.JSONDecodeError:
                        continue

            if probe_payload and isinstance(probe_payload.get("probes"), list):
                probes.extend(probe_payload["probes"])

            if proc.returncode != 0 or not (probe_payload and probe_payload.get("ok")):
                err_detail = (
                    (probe_payload or {}).get("error")
                    or (proc.stderr or "").strip()[-400:]
                    or f"Isolated TestClient subprocess exited with code {proc.returncode}"
                )
                raise RuntimeError(err_detail)

            elapsed_ms = round((time.monotonic() - t_start) * 1000, 2)
            status = "SANDBOX_VERIFIED_PASS"
            verification_note = (
                f"Isolated TestClient canary passed ({len(probes)} probes, {ast_nodes_count} AST nodes, "
                f"{elapsed_ms}ms). Safe for production promotion."
            )
            logger.info(f"[{sandbox_id}] Canary passed: {verification_note}")

        except SyntaxError as se:
            elapsed_ms = round((time.monotonic() - t_start) * 1000, 2)
            status = "SANDBOX_SYNTAX_ERROR"
            error_message = f"Syntax error at line {se.lineno}: {se.msg}"
            verification_note = f"Canary failed syntax verification: {error_message}"
            probes.append({
                "name": "COMPILATION_AND_AST_AUDIT",
                "status": "FAILED",
                "details": error_message,
                "latency_ms": elapsed_ms,
            })
            logger.error(f"[{sandbox_id}] Canary syntax error: {error_message}")

        except subprocess.TimeoutExpired:
            elapsed_ms = round((time.monotonic() - t_start) * 1000, 2)
            status = "SANDBOX_TIMEOUT"
            error_message = "Isolated canary HTTP probe timed out after 20s."
            verification_note = f"Canary rejected patch: {error_message}"
            probes.append({
                "name": "ISOLATED_HTTP_REPLAY_PROBE",
                "status": "FAILED",
                "details": error_message,
                "latency_ms": elapsed_ms,
            })
            logger.error(f"[{sandbox_id}] Canary timeout.")

        except Exception as exc:
            elapsed_ms = round((time.monotonic() - t_start) * 1000, 2)
            status = "SANDBOX_VERIFICATION_FAILED"
            error_message = str(exc)
            verification_note = f"Canary rejected candidate patch: {error_message}"
            if not any(p.get("status") == "FAILED" for p in probes):
                probes.append({
                    "name": "ISOLATED_HTTP_REPLAY_PROBE",
                    "status": "FAILED",
                    "details": error_message,
                    "latency_ms": elapsed_ms,
                })
            logger.error(f"[{sandbox_id}] Canary rejection: {exc}")

        finally:
            cleaned = False
            try:
                if os.path.exists(sandbox_dir):
                    shutil.rmtree(sandbox_dir, ignore_errors=True)
                    cleaned = True
            except Exception as clean_err:
                logger.warning(f"[{sandbox_id}] Ephemeral clean error: {clean_err}")

        result = {
            "sandbox_id": sandbox_id,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "status": status,
            "verified": (status == "SANDBOX_VERIFIED_PASS"),
            "syntax_valid": syntax_valid,
            "ast_nodes_count": ast_nodes_count,
            "execution_time_ms": elapsed_ms,
            "ephemeral_cleaned": cleaned,
            "alert_type": alert_type,
            "verification_note": verification_note,
            "error_message": error_message,
            "probes": probes,
        }

        CANARY_EXECUTION_HISTORY.append(result)
        if len(CANARY_EXECUTION_HISTORY) > 50:
            CANARY_EXECUTION_HISTORY.pop(0)

        return result
