import ast
import hashlib
import logging
import os
import tempfile
import threading
import time
import uuid

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

logger = logging.getLogger("healops.action_engine")

app = FastAPI(
    title="HealOps Action Engine Executor",
    version="0.2.0",
    description="Safely overwrites target application source files with LLM-generated patches.",
)

# Workspace root guard (Windows path normalisation)
WORKSPACE_ROOT = os.path.normcase(os.path.abspath("D:\\HealOps"))
_WORKSPACE_PREFIX = WORKSPACE_ROOT if WORKSPACE_ROOT.endswith(os.sep) else WORKSPACE_ROOT + os.sep


def _is_within_workspace(abs_path: str) -> bool:
    return abs_path == WORKSPACE_ROOT or abs_path.startswith(_WORKSPACE_PREFIX)

# Thread lock serializing file patches so concurrent threads cannot interleave writes
_FILE_WRITE_LOCK = threading.Lock()


def _atomic_write_text(abs_path: str, content: str) -> None:
    """Writes content to a same-directory temp file, fsyncs, and atomically replaces abs_path."""
    target_dir = os.path.dirname(abs_path)
    os.makedirs(target_dir, exist_ok=True)
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=target_dir,
            prefix=".healops_patch_",
            suffix=".tmp",
            delete=False,
        ) as tmp_file:
            tmp_path = tmp_file.name
            tmp_file.write(content)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())
        os.replace(tmp_path, abs_path)
    except Exception:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        raise


class ExecutionPayload(BaseModel):
    """Payload expected from Module 4 /execution/approve."""
    file_path: str
    proposed_code_fix: str
    alert_type: str = "UNKNOWN"
    canary_already_passed: bool = False
    verified_patch_sha256: str = ""


@app.get("/health")
def health():
    return {"status": "healthy", "service": "module_3_action_engine"}


@app.get("/api/v1/sandbox/history")
def get_sandbox_history():
    """Returns the recent ephemeral canary sandbox verification records."""
    from common.shadow_canary import ShadowCanarySandbox
    return {"history": ShadowCanarySandbox.get_history()}


@app.post("/api/v1/sandbox/dry-run")
def dry_run_sandbox(payload: ExecutionPayload):
    """Executes a pre-flight dry run in the canary sandbox without touching production."""
    from common.shadow_canary import ShadowCanarySandbox
    abs_path = os.path.normcase(os.path.abspath(payload.file_path))
    if not _is_within_workspace(abs_path):
        raise HTTPException(
            status_code=400,
            detail=f"Rejected: target path '{abs_path}' is outside the workspace root."
        )
    candidate_src = payload.proposed_code_fix
    if not (candidate_src or "").strip() and os.path.exists(abs_path):
        with open(abs_path, "r", encoding="utf-8") as f:
            candidate_src = f.read()
    return ShadowCanarySandbox.verify_patch(
        target_file=abs_path,
        proposed_code_fix=candidate_src,
        alert_type=payload.alert_type,
    )


@app.post("/api/v1/execute")
def execute_remediation(payload: ExecutionPayload):
    """
    Overwrites the target app file with the Llama 3 generated code fix.

    Returns a response shape compatible with Module 4 RemediationExecutionResult:
      { execution_id, status, message, file_path, execution_time_ms }
    """
    t_start = time.monotonic()

    try:
        abs_path = os.path.normcase(os.path.abspath(payload.file_path))

        # Security guard: only allow writes inside the HealOps workspace
        if not _is_within_workspace(abs_path):
            raise HTTPException(
                status_code=400,
                detail=f"Rejected: target path '{abs_path}' is outside the workspace root."
            )

        # Guard Canary pre-flight + atomic file replacement together to prevent TOCTOU races
        from common.shadow_canary import ShadowCanarySandbox
        patch_sha256 = hashlib.sha256(payload.proposed_code_fix.encode("utf-8")).hexdigest()
        with _FILE_WRITE_LOCK:
            if (
                payload.canary_already_passed
                and payload.verified_patch_sha256
                and payload.verified_patch_sha256 == patch_sha256
            ):
                ast.parse(payload.proposed_code_fix)
                canary_report = {
                    "verified": True,
                    "syntax_valid": True,
                    "deduplicated": True,
                    "patch_sha256": patch_sha256,
                    "verification_note": "Verified upstream by Module 2 ShadowCanarySandbox (deduplicated at Action Engine).",
                }
                logger.info(
                    f"[ActionEngine] Skipping duplicate Canary run for {abs_path} "
                    f"(sha256={patch_sha256[:12]}...)."
                )
            else:
                canary_report = ShadowCanarySandbox.verify_patch(
                    target_file=abs_path,
                    proposed_code_fix=payload.proposed_code_fix,
                    alert_type=payload.alert_type,
                )

                if not canary_report.get("verified"):
                    logger.error(f"Canary Sandbox verification failed: {canary_report.get('error_message')}")
                    raise HTTPException(
                        status_code=422,
                        detail=f"Shadow Canary Sandbox rejected patch: {canary_report.get('verification_note')}"
                    )

            _atomic_write_text(abs_path, payload.proposed_code_fix)

        elapsed_ms = round((time.monotonic() - t_start) * 1000, 2)
        exec_id = f"exec-{uuid.uuid4().hex[:8]}"

        logger.info(
            f"[{exec_id}] Successfully verified in Canary Sandbox and applied patch to {abs_path} "
            f"in {elapsed_ms} ms"
        )
        return {
            "execution_id": exec_id,
            "status": "SUCCESS",
            "message": f"Codebase patched successfully at {payload.file_path}",
            "file_path": abs_path,
            "execution_time_ms": elapsed_ms,
            "canary_sandbox": canary_report,
        }

    except HTTPException:
        raise
    except Exception as e:
        elapsed_ms = round((time.monotonic() - t_start) * 1000, 2)
        logger.error(f"Failed to execute remediation on '{payload.file_path}': {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Execution error: {e!s}"
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.module_3_action_engine.executor.remediation_runner:app",
        host="0.0.0.0",
        port=8003,
        reload=True,
        reload_dirs=["backend/module_3_action_engine"],
    )