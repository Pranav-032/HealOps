from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ExecutionStatus(str, Enum):
    """Execution status returned by the Action Engine runner."""
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    BLOCKED_BY_GUARDRAIL = "BLOCKED_BY_GUARDRAIL"
    DRY_RUN = "DRY_RUN"


class AlertPayload(BaseModel):
    """
    Unified alert payload schema covering:
      - Direct chaos-app dispatches (target_app_2)
      - Prometheus-pipeline forwarded alerts from Module 1
      - Manual curl/test injections

    All fields that target_app_2 sends are declared here so Module 4
    never returns 422 Unprocessable Content.
    """

    # --- Core identifiers (required) ---
    alert_id: str = Field(..., description="Unique alert identifier, e.g. alt-abc12345")
    container_id: str = Field(..., description="Target container ID or name")

    # --- Service metadata ---
    service_name: str = Field(default="healops-target-app", description="Logical service name")
    source_service: str = Field(default="", description="Service that generated this alert")
    alert_type: str = Field(default="UNKNOWN", description="Alert category, e.g. HIGH_MEMORY_USAGE")

    # --- Metric data ---
    metric_name: str = Field(default="memory_usage_mb", description="Triggering metric key")
    metric_value: float = Field(default=0.0, description="Current observed metric value")
    threshold_value: float = Field(default=100.0, description="Configured threshold that was breached")

    # --- Status & severity ---
    severity: str = Field(default="CRITICAL", description="Severity level: WARNING | CRITICAL | FATAL")
    status: str = Field(default="FIRING", description="Alert lifecycle status: FIRING | RESOLVED")

    # --- Payload context ---
    logs: str | None = Field(default="", description="Recent stack traces or container logs snippet")
    target_file: str | None = Field(
        default=None,
        description="Absolute path of the source file containing the fault (used by LLM code-fix)"
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp when the alert fired"
    )
    details: dict[str, Any] = Field(
        default_factory=dict,
        description="Arbitrary extra context, e.g. {'cached_items_count': 15}"
    )


class RemediationExecutionResult(BaseModel):
    """Schema defining the execution outcome of a remediation action."""
    execution_id: str = Field(..., description="Unique execution run identifier (UUID)")
    alert_id: str = Field(..., description="Alert ID associated with this remediation execution")
    container_id: str = Field(..., description="Target container ID or name that was acted upon")
    action_taken: str = Field(..., description="Name of the action executed (e.g., PATCH_FILE, RESTART)")
    status: ExecutionStatus = Field(..., description="Status outcome of the execution")
    execution_time_ms: float = Field(default=0.0, description="Time taken to execute the remediation in milliseconds")
    error_message: str | None = Field(default=None, description="Error details if status is FAILED")
    details: dict[str, Any] = Field(
        default_factory=dict,
        description="Additional technical telemetry or response logs"
    )