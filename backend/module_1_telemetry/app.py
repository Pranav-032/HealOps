import logging
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx
from fastapi import BackgroundTasks, FastAPI, status
from pydantic import BaseModel, Field

from common.config import settings
from common.schemas.alerts import AlertPayload
try:
    from backend.module_1_telemetry.scrapers.log_parser import LogParser
except ImportError:
    from module_1_telemetry.scrapers.log_parser import LogParser

# Setup logging
logging.basicConfig(level=settings.LOG_LEVEL)
logger = logging.getLogger("healops.telemetry.app")

app = FastAPI(
    title="HealOps Telemetry & Event Ingestion Microservice",
    version="0.1.0",
    description="Receives Prometheus alerts, extracts container logs, and dispatches AlertPayload downstream."
)

log_parser = LogParser(socket_path=settings.DOCKER_SOCKET_PATH)


class PrometheusAlertmanagerPayload(BaseModel):
    """Pydantic model matching the incoming Webhook payload from Prometheus Alertmanager."""
    version: str = "4"
    groupKey: str = ""
    status: str = "firing"
    receiver: str = "webhook"
    alerts: list[dict[str, Any]] = Field(default_factory=list)


async def dispatch_alert_downstream(payload: AlertPayload) -> None:
    """Asynchronously dispatches formatted AlertPayload to Module 2 and Module 4."""
    diagnostics_url = getattr(settings, "MODULE_2_DIAGNOSTICS_URL", "http://localhost:8002/diagnose")
    control_portal_url = getattr(settings, "MODULE_4_CONTROL_PORTAL_URL", "http://localhost:8000/api/v1/alerts/")

    async with httpx.AsyncClient(timeout=5.0) as client:
        # Dispatch to Module 2 (AI Diagnostics Engine)
        try:
            resp_diag = await client.post(diagnostics_url, json=payload.model_dump(mode="json"))
            logger.info(f"Dispatched alert {payload.alert_id} to Module 2. Status: {resp_diag.status_code}")
        except Exception as e:
            logger.error(f"Failed to dispatch alert {payload.alert_id} to Module 2: {e}")

        # Dispatch to Module 4 (Control Portal API)
        try:
            resp_portal = await client.post(control_portal_url, json=payload.model_dump(mode="json"))
            logger.info(f"Dispatched alert {payload.alert_id} to Module 4. Status: {resp_portal.status_code}")
        except Exception as e:
            logger.error(f"Failed to dispatch alert {payload.alert_id} to Module 4: {e}")


@app.get("/health")
def health_check():
    """Health check endpoint for Module 1."""
    return {"status": "healthy", "service": "module_1_telemetry"}


@app.post("/alerts", status_code=status.HTTP_202_ACCEPTED)
async def receive_prometheus_alert(
    raw_payload: PrometheusAlertmanagerPayload,
    background_tasks: BackgroundTasks
):
    """
    Webhook endpoint listening for Prometheus Alertmanager notifications.
    Extracts log traces and converts raw alerts into AlertPayload instances.
    """
    processed_alerts = []

    for alert in raw_payload.alerts:
        labels = alert.get("labels", {})
        annotations = alert.get("annotations", {})

        alert_name = labels.get("alertname", "UnknownAlert")
        container_id = labels.get("container_name", labels.get("instance", "unknown_container"))
        severity = labels.get("severity", "CRITICAL")

        # Step 1: Fetch container stdout/stderr log snippet
        extracted_logs = log_parser.fetch_container_logs(container_id=container_id, tail=100)

        # Step 2: Build standardized AlertPayload object
        formatted_payload = AlertPayload(
            alert_id=f"alt-{uuid.uuid4().hex[:8]}",
            alert_name=alert_name,
            container_id=container_id,
            severity=severity,
            timestamp=datetime.now(timezone.utc),
            metrics={
                "starts_at": alert.get("startsAt"),
                "summary": annotations.get("summary", ""),
                "description": annotations.get("description", "")
            },
            raw_logs=extracted_logs
        )

        # Step 3: Schedule asynchronous downstream dispatch
        background_tasks.add_task(dispatch_alert_downstream, formatted_payload)
        processed_alerts.append(formatted_payload.alert_id)

    return {
        "status": "accepted",
        "alerts_processed_count": len(processed_alerts),
        "alert_ids": processed_alerts
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.module_1_telemetry.app:app", host="0.0.0.0", port=8001, reload=True)