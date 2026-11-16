from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


class AlertPayload(BaseModel):
    """Schema defining the structure of an incoming incident alert payload."""

    alert_id: str = Field(
        ...,
        description="Unique identifier for the triggered alert occurrence",
        examples=["alt-8f92a10c"]
    )
    alert_name: str = Field(
        ...,
        description="Name of the alert rule (e.g., ContainerHighCPU, CrashLoopBackOff)",
        examples=["ContainerHighMemoryUsage"]
    )
    container_id: str = Field(
        ...,
        description="Target Docker container ID or name",
        examples=["healops-target-app"]
    )
    severity: str = Field(
        default="CRITICAL",
        description="Severity level (e.g., WARNING, CRITICAL, FATAL)",
        examples=["CRITICAL"]
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp when the alert fired"
    )
    metrics: dict[str, Any] = Field(
        default_factory=dict,
        description="Key-value pairs of raw telemetry metrics (e.g., CPU %, RAM usage bytes)",
        examples=[{"cpu_percent": 98.4, "memory_usage_mb": 1024.0}]
    )
    raw_logs: str | None = Field(
        default=None,
        description="Tail of stdout/stderr logs extracted at the time of alert firing",
        examples=["java.lang.OutOfMemoryError: Java heap space at app.Main.run"]
    )