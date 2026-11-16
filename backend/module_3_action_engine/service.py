"""
Module 3 Action Engine Service entrypoint alias.
Re-exports the FastAPI app from module_3_action_engine.executor.remediation_runner.
"""
try:
    from backend.module_3_action_engine.executor.remediation_runner import ExecutionPayload, app, execute_remediation
except ImportError:
    from module_3_action_engine.executor.remediation_runner import ExecutionPayload, app, execute_remediation

__all__ = ["ExecutionPayload", "app", "execute_remediation"]

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.module_3_action_engine.service:app",
        host="0.0.0.0",
        port=8003,
        reload=True,
        reload_dirs=["backend/module_3_action_engine"],
    )
