import logging
import os
from typing import Any, cast

try:
    from typing_extensions import TypedDict
except ImportError:
    from typing import TypedDict  # type: ignore[assignment]

from langgraph.graph import END, START, StateGraph

try:
    from backend.module_2_diagnostics.agents.diagnostic_agent import DiagnosticAgent
    from backend.module_2_diagnostics.rag.vector_store import VectorStoreManager
except ImportError:
    from module_2_diagnostics.agents.diagnostic_agent import DiagnosticAgent
    from module_2_diagnostics.rag.vector_store import VectorStoreManager

logger = logging.getLogger("healops.diagnostics.graph_orchestrator")


class DiagnosticState(TypedDict):
    """Shared state dictionary passed across LangGraph nodes."""
    alert_name: str
    container_id: str
    severity: str
    raw_logs: str
    target_file: str           # absolute path of the fault source file
    rag_context: list[dict[str, Any]]
    diagnosis: dict[str, Any] | None
    confidence_score: float
    reasoning_logs: list[str]
    fast_path_hit: bool        # Flag indicating if LLM generation was bypassed via RAG cache


class GraphOrchestrator:
    """Manages LangGraph StateGraph execution pipeline with dynamic RAG fast-pathing for incident diagnosis."""

    def __init__(
        self,
        vector_store_manager: VectorStoreManager | None = None,
        diagnostic_agent: DiagnosticAgent | None = None
    ):
        self.vector_store_manager = vector_store_manager or VectorStoreManager()
        self.diagnostic_agent = diagnostic_agent or DiagnosticAgent()
        self.app = self._build_graph()

    # ------------------------------------------------------------------
    # Node 1: RAG retrieval
    # ------------------------------------------------------------------
    def retrieve_context_node(self, state: DiagnosticState) -> dict[str, Any]:
        """Retrieve relevant SRE SOPs and historical resolution patterns from vector storage."""
        query_text = f"{state['alert_name']} {state['raw_logs'][:200]}"
        rag_context = self.vector_store_manager.query_similar_incidents(
            query_text=query_text, top_k=2
        )
        
        reasoning = f"Retrieved {len(rag_context)} documents from vector knowledge base (top_k=2)."
        logger.info(reasoning)

        return {
            "rag_context": rag_context,
            "reasoning_logs": state.get("reasoning_logs", []) + [reasoning],
        }

    # ------------------------------------------------------------------
    # Node 2: Fast-Path Cache Evaluator (Bypasses LLM on High Match)
    # ------------------------------------------------------------------
    def fast_path_evaluator_node(self, state: DiagnosticState) -> dict[str, Any]:
        """Inspects retrieved RAG context for an exact verified remediation pattern."""
        rag_context = state.get("rag_context", [])
        alert_name = state.get("alert_name", "")
        
        # 1. Check Chroma RAG context for verified remediation entries
        for doc in rag_context:
            content = doc.get("content", "") if isinstance(doc, dict) else getattr(doc, "page_content", "")
            meta = doc.get("metadata", {}) if isinstance(doc, dict) else getattr(doc, "metadata", {})
            
            # Match on verified fix marker or metadata source
            if meta.get("source") == "healops_verified_remediation" or meta.get("alert_type") == alert_name or ("VERIFIED FIX:" in content and alert_name in content):
                logger.info(f"⚡ [RAG FAST-PATH HIT] Verified resolution pattern matched for {alert_name}.")
                
                # Load target file and generate verified patch
                target_file = state.get("target_file", "") or os.path.join("target_app_3", "main.py")
                abs_path = os.path.abspath(target_file)
                if not os.path.exists(abs_path):
                    alt_path = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "target_app_3", "main.py"))
                    if os.path.exists(alt_path):
                        abs_path = alt_path
                source_code = ""
                if os.path.exists(abs_path):
                    with open(abs_path, "r", encoding="utf-8") as f:
                        source_code = f.read()
                
                code_fix = self.diagnostic_agent._extract_code_block("", source_code, alert_name, state.get("raw_logs", ""))
                root_cause = self.diagnostic_agent._extract_root_cause("", alert_name, state.get("raw_logs", ""))
                
                fast_path_diagnosis = {
                    "root_cause": f"⚡ [RAG Knowledge Base Match]: {root_cause}",
                    "confidence_score": 0.99,
                    "action_type": "PATCH_FILE",
                    "target_file": abs_path,
                    "proposed_code_fix": code_fix,
                    "remediation_params": {"container_id": state.get("container_id", "target_app_3_local")}
                }
                
                reasoning = f"⚡ RAG Fast-Path triggered for '{alert_name}': Match found in Knowledge Base. Bypassing Llama 3 generation."
                
                return {
                    "diagnosis": fast_path_diagnosis,
                    "confidence_score": 0.99,
                    "fast_path_hit": True,
                    "reasoning_logs": state.get("reasoning_logs", []) + [reasoning],
                }

        return {
            "fast_path_hit": False,
            "reasoning_logs": state.get("reasoning_logs", []) + ["RAG Fast-Path miss. Proceeding to LLM inference."],
        }

    # ------------------------------------------------------------------
    # Node 3: Full LLM Diagnosis + Code Patch Generation
    # ------------------------------------------------------------------
    def diagnose_incident_node(self, state: DiagnosticState) -> dict[str, Any]:
        """Invoke Llama 3 via DiagnosticAgent when no fast-path RAG match exists."""
        logger.info(f"Executing Llama 3 inference for alert: {state['alert_name']}")
        
        diagnosis = self.diagnostic_agent.analyze_incident(
            alert_name=state["alert_name"],
            container_id=state["container_id"],
            severity=state["severity"],
            raw_logs=state["raw_logs"],
            rag_context=state["rag_context"],
            target_file=state.get("target_file", ""),
        )

        confidence = float(diagnosis.get("confidence_score", 0.0))
        reasoning = f"Llama 3 Diagnostic node completed. Confidence: {confidence:.2f}. Patch generated: {'YES' if diagnosis.get('proposed_code_fix') else 'NO'}."

        return {
            "diagnosis": diagnosis,
            "confidence_score": confidence,
            "reasoning_logs": state.get("reasoning_logs", []) + [reasoning],
        }

    # ------------------------------------------------------------------
    # Node 4: Validation Gate (AST Syntax, Structural, and Canary Probe)
    # ------------------------------------------------------------------
    def validation_node(self, state: DiagnosticState) -> dict[str, Any]:
        """Validate confidence threshold, AST syntax, and canary probes of the candidate patch."""
        confidence = state.get("confidence_score", 0.0)
        diagnosis = state.get("diagnosis") or {}
        proposed_patch = diagnosis.get("proposed_code_fix", "")
        target_file = diagnosis.get("target_file") or state.get("target_file", "")
        alert_name = state.get("alert_name", "UNKNOWN")

        validation_passed = False
        validation_error = None
        canary_report = None

        if proposed_patch and target_file:
            try:
                from common.shadow_canary import ShadowCanarySandbox
                canary_report = ShadowCanarySandbox.verify_patch(
                    target_file=target_file,
                    proposed_code_fix=proposed_patch,
                    alert_type=alert_name,
                )
                if canary_report.get("verified") and canary_report.get("syntax_valid") and confidence >= 0.70:
                    validation_passed = True
                else:
                    validation_error = (
                        canary_report.get("error_message")
                        or canary_report.get("verification_note")
                        or "Canary AST verification failed"
                    )
            except Exception as exc:
                validation_passed = False
                validation_error = f"Canary validation exception: {exc}"
        else:
            validation_error = "Missing proposed_code_fix or target_file"

        diagnosis["validation_passed"] = validation_passed
        diagnosis["validation_error"] = validation_error
        diagnosis["canary_report"] = canary_report
        diagnosis["needs_human_intervention"] = not validation_passed

        status_msg = (
            f"Validation PASSED (AST & Canary verified, confidence {confidence:.2f}). Safe for autonomous execution."
            if validation_passed
            else f"Validation FAILED ({validation_error}). Flagged for Human SRE Intervention."
        )

        return {
            "diagnosis": diagnosis,
            "confidence_score": confidence if validation_passed else 0.35,
            "reasoning_logs": state.get("reasoning_logs", []) + [status_msg],
        }

    # ------------------------------------------------------------------
    # Conditional Routing Logic
    # ------------------------------------------------------------------
    def route_after_fast_path(self, state: DiagnosticState) -> str:
        """Determines whether to skip LLM inference or proceed to Llama 3."""
        if state.get("fast_path_hit", False):
            return "validate_diagnosis"
        return "diagnose_incident"

    # ------------------------------------------------------------------
    # Graph Construction
    # ------------------------------------------------------------------
    def _build_graph(self):
        """Constructs and compiles the stateful LangGraph execution graph."""
        builder = StateGraph(cast(Any, DiagnosticState))

        # Add Nodes
        builder.add_node("retrieve_context", self.retrieve_context_node)
        builder.add_node("eval_fast_path", self.fast_path_evaluator_node)
        builder.add_node("diagnose_incident", self.diagnose_incident_node)
        builder.add_node("validate_diagnosis", self.validation_node)

        # Add Fixed Edges
        builder.add_edge(START, "retrieve_context")
        builder.add_edge("retrieve_context", "eval_fast_path")

        # Add Conditional Routing Edge
        builder.add_conditional_edges(
            "eval_fast_path",
            self.route_after_fast_path,
            {
                "validate_diagnosis": "validate_diagnosis",
                "diagnose_incident": "diagnose_incident",
            }
        )

        builder.add_edge("diagnose_incident", "validate_diagnosis")
        builder.add_edge("validate_diagnosis", END)

        return builder.compile()

    # ------------------------------------------------------------------
    # Public Entrypoint
    # ------------------------------------------------------------------
    def run(
        self,
        alert_name: str,
        container_id: str,
        severity: str,
        raw_logs: str,
        target_file: str = "",
    ) -> DiagnosticState:
        """Invokes compiled LangGraph pipeline with initial incident state."""
        initial_state: DiagnosticState = {
            "alert_name": alert_name,
            "container_id": container_id,
            "severity": severity,
            "raw_logs": raw_logs,
            "target_file": target_file,
            "rag_context": [],
            "diagnosis": None,
            "confidence_score": 0.0,
            "reasoning_logs": ["Diagnostic Graph Orchestrator execution initiated."],
            "fast_path_hit": False,
        }

        output = self.app.invoke(initial_state)
        return cast(DiagnosticState, output)