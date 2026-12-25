from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class RemediationAction(str, Enum):
    """Supported remediation action types for automated execution."""
    RESTART = "RESTART"
    ROLLBACK = "ROLLBACK"
    SCALE = "SCALE"
    PATCH_FILE = "PATCH_FILE"
    NO_ACTION = "NO_ACTION"


class DiagnosticResult(BaseModel):
    """
    Schema representing the full output contract from the AI Diagnostic Agent.
    Includes the LLM-generated code patch so Module 4 can forward it to Module 3
    via the /api/v1/execute endpoint.
    """

    # --- Identifiers ---
    diagnosis_id: str = Field(
        ...,
        description="Unique identifier for this diagnostic run, e.g. diag-a1b2c3d4"
    )
    alert_id: str = Field(
        ...,
        description="ID of the alert that triggered this diagnosis"
    )

    # --- Analysis output ---
    root_cause: str = Field(
        ...,
        description="Concise natural-language explanation of the identified root cause (≤2 sentences)"
    )
    confidence_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Agent confidence level between 0.0 and 1.0"
    )
    recommended_action: str = Field(
        default=RemediationAction.PATCH_FILE,
        description="Primary action recommended by the agent"
    )

    # --- Code patch fields (used by Module 3 /api/v1/execute) ---
    target_file: str | None = Field(
        default=None,
        description="Absolute path of the source file to be patched on disk"
    )
    proposed_code_fix: str | None = Field(
        default=None,
        description="Complete, runnable patched Python source code to overwrite target_file"
    )

    # --- XAI transparency fields ---
    rag_references: list[str] = Field(
        default_factory=list,
        description="Snippets or document references retrieved from ChromaDB RAG knowledge base"
    )
    reasoning_chain: list[str] = Field(
        default_factory=list,
        description="Step-by-step reasoning steps for XAI auditing in Streamlit"
    )

    # --- Audit metadata ---
    remediation_params: dict[str, Any] = Field(
        default_factory=dict,
        description="Extra parameters for Docker SDK or file executor"
    )
    alert_type: str | None = Field(default=None, description="Alert type / signature")
    target_function: str | None = Field(default=None, description="AST-isolated target function name")
    lineno: int | None = Field(default=None, description="Start line of spliced AST node")
    end_lineno: int | None = Field(default=None, description="End line of spliced AST node")
    patched_function_code: str | None = Field(default=None, description="Repaired single-function snippet")
    validation_passed: bool | None = Field(default=None, description="Whether isolated canary & AST gate passed")
    validation_error: str | None = Field(default=None, description="Canary rejection reason if failed")
    canary_report: dict[str, Any] | None = Field(default=None, description="Full isolated canary probe report")
    needs_human_intervention: bool = Field(default=False, description="True if escalated to human SRE")
    escalation_payload: dict[str, Any] | None = Field(default=None, description="Structured LangGraph interrupt payload")
    retry_count: int = Field(default=0, description="Number of canary self-correction retries performed")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp when this diagnosis was produced"
    )