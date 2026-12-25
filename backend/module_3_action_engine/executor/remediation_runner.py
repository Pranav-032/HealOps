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
    return ShadowCanarySandbox.verify_patch(
        target_file=abs_path,
        proposed_code_fix=payload.proposed_code_fix,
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
        if not abs_path.startswith(WORKSPACE_ROOT):
            raise HTTPException(
                status_code=400,
                detail=f"Rejected: target path '{abs_path}' is outside the workspace root."
            )

        # ── Pre-flight Ephemeral Shadow Canary Sandbox Verification ──
        from common.shadow_canary import ShadowCanarySandbox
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

        # Guard patch write with lock and perform atomic replacement
        with _FILE_WRITE_LOCK:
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