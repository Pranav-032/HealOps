"""
Common Data Contracts and Pydantic Schemas.
Exposes data models for Telemetry Ingestion, AI Diagnostics, and Action Engine Execution.

AlertPayload is the unified schema (common.schemas.telemetry) that covers all
chaos-app fields (target_file, severity, alert_type, source_service, threshold_value).

The legacy common.schemas.alerts.AlertPayload (Prometheus-oriented, with alert_name
and raw_logs) is preserved for Module 1 Telemetry compatibility but NOT re-exported
at the package level to avoid confusion.
"""

from common.schemas.diagnostics import DiagnosticResult, RemediationAction
from common.schemas.telemetry import AlertPayload, ExecutionStatus, RemediationExecutionResult

__all__ = [
    # Unified alert payload (chaos-app + gateway contract)
    "AlertPayload",
    # Execution
    "RemediationExecutionResult",
    "ExecutionStatus",
    # Diagnostics
    "DiagnosticResult",
    "RemediationAction",
]