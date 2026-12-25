import logging
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx
from fastapi import BackgroundTasks, Body, FastAPI, HTTPException, status

from common.config import settings
from common.schemas.diagnostics import DiagnosticResult
from common.schemas.telemetry import AlertPayload  # unified schema (covers chaos-app fields)
try:
    from backend.module_2_diagnostics.agents.graph_orchestrator import GraphOrchestrator
except ImportError:
    from module_2_diagnostics.agents.graph_orchestrator import GraphOrchestrator

# Setup logging
logging.basicConfig(level=settings.LOG_LEVEL)
logger = logging.getLogger("healops.diagnostics.service")

app = FastAPI(
    title="HealOps Agentic AI Diagnostic Service",
    version="0.1.0",
    description="Cognitive AI Engine executing RAG and LangGraph orchestration for automated RCA."
)

orchestrator = GraphOrchestrator()


# --------------------------------------------------------------------------
# Downstream dispatcher — called from BackgroundTasks
# --------------------------------------------------------------------------
async def dispatch_diagnostic_downstream(result: DiagnosticResult) -> None:
    """
    Asynchronously dispatches the completed DiagnosticResult to Module 4
    Control Portal callback so the dashboard can display the XAI report
    and enable the [⚡ Approve Fix] button.
    """
    # Module 4 diagnostics callback — stores result into DIAGNOSTIC_REPORTS
    control_portal_callback = getattr(
        settings,
        "MODULE_4_CONTROL_PORTAL_URL",
        "http://localhost:8000/api/v1/alerts/"
    ).replace("/api/v1/alerts/", "/api/v1/diagnostics/")

    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            resp = await client.post(
                control_portal_callback,
                json=result.model_dump(mode="json")
            )
            logger.info(
                f"Dispatched diagnosis {result.diagnosis_id} to Module 4 callback. "
                f"Status: {resp.status_code}"
            )
        except Exception as e:
            logger.error(
                f"Failed to dispatch diagnosis {result.diagnosis_id} to Module 4: {e}"
            )


# --------------------------------------------------------------------------
# Health
# --------------------------------------------------------------------------
@app.get("/health")
def health_check():
    """Health check endpoint for Module 2."""
    return {"status": "healthy", "service": "module_2_diagnostics"}


@app.post("/rag/index", status_code=status.HTTP_200_OK)
def index_remediation(payload: dict[str, Any] = Body(...)):
    """Indexes a verified remediation into ChromaDB using the preloaded VectorStoreManager."""
    orchestrator.vector_store_manager.index_successful_remediation(
        alert_type=str(payload.get("alert_type", "UNKNOWN")),
        logs=str(payload.get("logs", "No log context available.")),
        proposed_code_fix=str(payload.get("proposed_code_fix", "")),
        execution_id=str(payload.get("execution_id", "")),
    )
    return {"indexed": True, "alert_type": payload.get("alert_type")}


# --------------------------------------------------------------------------
# Primary diagnosis endpoint
# --------------------------------------------------------------------------
@app.post("/diagnose", response_model=DiagnosticResult, status_code=status.HTTP_200_OK)
async def diagnose_alert(payload: AlertPayload, background_tasks: BackgroundTasks):
    """
    Ingests an AlertPayload from Module 4, runs LangGraph RCA pipeline
    (RAG retrieval → Llama 3 → validation), constructs a DiagnosticResult
    including the proposed code patch, and schedules downstream dispatch.
    """
    logger.info(
        f"Received alert {payload.alert_id} ({payload.alert_type}) "
        f"for container '{payload.container_id}' — starting diagnosis."
    )

    try:
        # Run LangGraph diagnostic state machine
        state_output = orchestrator.run(
            alert_name=payload.alert_type or "UnknownAlert",
            container_id=payload.container_id,
            severity=payload.severity,
            raw_logs=payload.logs or "",
            target_file=payload.target_file or "",
            alert_id=payload.alert_id,
        )

        diagnosis_data = state_output.get("diagnosis") or {}

        # Build validated DiagnosticResult instance
        diagnostic_result = DiagnosticResult(
            diagnosis_id=f"diag-{uuid.uuid4().hex[:8]}",
            alert_id=payload.alert_id,
            alert_type=payload.alert_type,
            root_cause=diagnosis_data.get(
                "root_cause",
                "Root cause undetermined. Manual investigation required."
            ),
            confidence_score=state_output.get("confidence_score", 0.0),
            recommended_action=diagnosis_data.get("action_type", "PATCH_FILE"),
            target_file=diagnosis_data.get("target_file", payload.target_file),
            target_function=diagnosis_data.get("target_function"),
            lineno=diagnosis_data.get("lineno"),
            end_lineno=diagnosis_data.get("end_lineno"),
            patched_function_code=diagnosis_data.get("patched_function_code"),
            proposed_code_fix=diagnosis_data.get("proposed_code_fix"),
            rag_references=[
                doc.get("content", "")[:200]
                for doc in state_output.get("rag_context", [])[:2]
            ],
            reasoning_chain=state_output.get("reasoning_logs", []),
            remediation_params=diagnosis_data.get(
                "remediation_params",
                {"container_id": payload.container_id}
            ),
            validation_passed=diagnosis_data.get("validation_passed"),
            validation_error=diagnosis_data.get("validation_error"),
            canary_report=diagnosis_data.get("canary_report"),
            needs_human_intervention=bool(diagnosis_data.get("needs_human_intervention", False)),
            escalation_payload=diagnosis_data.get("escalation_payload") or state_output.get("escalation_payload"),
            retry_count=int(state_output.get("retry_count", 0)),
            timestamp=datetime.now(timezone.utc),
        )

        # Schedule async dispatch to Module 4 callback
        background_tasks.add_task(dispatch_diagnostic_downstream, diagnostic_result)

        logger.info(
            f"Diagnosis {diagnostic_result.diagnosis_id} completed. "
            f"Confidence: {diagnostic_result.confidence_score:.2f}. "
            f"Patch ready: {bool(diagnostic_result.proposed_code_fix)}"
        )
        return diagnostic_result

    except Exception as e:
        logger.error(f"Diagnostic failure for alert {payload.alert_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Diagnostic processing failed: {e!s}"
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.module_2_diagnostics.service:app",
        host="0.0.0.0",
        port=8002,
        reload=True,
        reload_dirs=["backend/module_2_diagnostics"]
    )