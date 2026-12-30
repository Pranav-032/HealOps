import logging
import uuid
from typing import Any, cast

try:
    from typing_extensions import TypedDict
except ImportError:
    from typing import TypedDict  # type: ignore[assignment]

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

try:
    from backend.module_2_diagnostics.agents.diagnostic_agent import DiagnosticAgent
    from backend.module_2_diagnostics.rag.vector_store import VectorStoreManager
except ImportError:
    from module_2_diagnostics.agents.diagnostic_agent import DiagnosticAgent
    from module_2_diagnostics.rag.vector_store import VectorStoreManager

logger = logging.getLogger("healops.diagnostics.graph_orchestrator")

FAST_PATH_DISTANCE_THRESHOLD = 0.30
MAX_CANARY_RETRIES = 2


class DiagnosticState(TypedDict):
    """Shared state dictionary passed across LangGraph nodes."""
    alert_id: str
    alert_name: str
    container_id: str
    severity: str
    raw_logs: str
    target_file: str           # absolute path of the fault source file
    rag_context: list[dict[str, Any]]
    retrieved_fix_doc: str     # actual retrieved document content from ChromaDB
    diagnosis: dict[str, Any] | None
    confidence_score: float
    reasoning_logs: list[str]
    fast_path_hit: bool        # Flag indicating if LLM generation was bypassed via RAG cache
    retry_count: int
    attempted_patches: list[dict[str, Any]]
    canary_failure_logs: str
    escalation_payload: dict[str, Any] | None


class GraphOrchestrator:
    """
    Manages LangGraph StateGraph execution pipeline with:
      - ChromaDB GraphRAG retrieval & strict fast-path gating
      - AST-sliced Llama 3 code synthesis + critic verification
      - Isolated TestClient Canary verification
      - Persistent MemorySaver checkpointer per incident thread_id
      - Self-correction retry loop (retry_count < 2)
      - DevOps human escalation via LangGraph `interrupt()` + ChatOps alert
    """

    def __init__(
        self,
        vector_store_manager: VectorStoreManager | None = None,
        diagnostic_agent: DiagnosticAgent | None = None,
        checkpointer: Any | None = None,
    ):
        self.vector_store_manager = vector_store_manager or VectorStoreManager()
        self.diagnostic_agent = diagnostic_agent or DiagnosticAgent()
        self.checkpointer = checkpointer or MemorySaver()
        self.app = self._build_graph()

    # ------------------------------------------------------------------
    # Node 1: RAG retrieval
    # ------------------------------------------------------------------
    def retrieve_context_node(self, state: DiagnosticState) -> dict[str, Any]:
        """Retrieve relevant SRE SOPs and historical resolution patterns from ChromaDB."""
        query_text = VectorStoreManager.build_query_signature(
            state["alert_name"], state["raw_logs"]
        )
        rag_context = self.vector_store_manager.query_similar_incidents(
            query_text=query_text, top_k=2
        )

        reasoning = f"Retrieved {len(rag_context)} documents from ChromaDB knowledge base (top_k=2)."
        logger.info(reasoning)

        return {
            "rag_context": rag_context,
            "reasoning_logs": state.get("reasoning_logs", []) + [reasoning],
        }

    # ------------------------------------------------------------------
    # Node 2: Fast-Path Cache Evaluator (Requires alert_type match AND distance < 0.30)
    # ------------------------------------------------------------------
    def fast_path_evaluator_node(self, state: DiagnosticState) -> dict[str, Any]:
        """
        Inspects retrieved RAG context for a high-confidence verified remediation.
        Requires BOTH `meta.get('alert_type') == alert_name` AND cosine distance < 0.30,
        passing the actual retrieved document text into state instead of an empty string.
        """
        rag_context = state.get("rag_context", [])
        alert_name = state.get("alert_name", "")

        for doc in rag_context:
            content = doc.get("content", "") if isinstance(doc, dict) else getattr(doc, "page_content", "")
            meta = doc.get("metadata", {}) if isinstance(doc, dict) else getattr(doc, "metadata", {})
            distance = float(doc.get("relevance_score", 999.0)) if isinstance(doc, dict) else 999.0

            if (
                meta.get("alert_type") == alert_name
                and distance < FAST_PATH_DISTANCE_THRESHOLD
                and "VERIFIED FIX:" in content
            ):
                logger.info(
                    f"⚡ [RAG FAST-PATH HIT] Exact alert_type='{alert_name}' matched "
                    f"(distance={distance:.4f} < {FAST_PATH_DISTANCE_THRESHOLD})."
                )
                fast_path_diagnosis = self.diagnostic_agent.apply_retrieved_rag_fix(
                    retrieved_doc_text=content,
                    raw_logs=state.get("raw_logs", ""),
                    target_file=state.get("target_file", ""),
                    alert_name=alert_name,
                )
                if fast_path_diagnosis:
                    fast_path_diagnosis["remediation_params"]["container_id"] = state.get(
                        "container_id", "target_app_3_8082"
                    )
                    reasoning = (
                        f"⚡ RAG Fast-Path triggered for '{alert_name}' (distance={distance:.4f}). "
                        "Applied verified function fix from ChromaDB via AST splice."
                    )
                    attempted = list(state.get("attempted_patches", [])) + [{
                        "attempt": state.get("retry_count", 0) + 1,
                        "source": "RAG_FAST_PATH",
                        "function": fast_path_diagnosis.get("target_function", ""),
                        "patch_preview": (fast_path_diagnosis.get("patched_function_code") or "")[:400],
                    }]
                    return {
                        "retrieved_fix_doc": content,
                        "diagnosis": fast_path_diagnosis,
                        "confidence_score": float(fast_path_diagnosis.get("confidence_score", 0.96)),
                        "fast_path_hit": True,
                        "attempted_patches": attempted,
                        "reasoning_logs": state.get("reasoning_logs", []) + [reasoning],
                    }

        top_doc_text = ""
        if rag_context and isinstance(rag_context[0], dict):
            top_doc_text = rag_context[0].get("content", "")

        return {
            "retrieved_fix_doc": top_doc_text,
            "fast_path_hit": False,
            "reasoning_logs": state.get("reasoning_logs", []) + [
                f"RAG Fast-Path miss (requires alert_type='{alert_name}' & distance < {FAST_PATH_DISTANCE_THRESHOLD}). Proceeding to Llama 3 GraphRAG synthesis."
            ],
        }

    # ------------------------------------------------------------------
    # Node 3: Full LLM Diagnosis + AST Surgical Code Patch Generation
    # ------------------------------------------------------------------
    def diagnose_incident_node(self, state: DiagnosticState) -> dict[str, Any]:
        """Invoke Llama 3 via DiagnosticAgent with AST GraphRAG context (and optional retry feedback)."""
        retry_num = state.get("retry_count", 0)
        logger.info(
            f"Executing Llama 3 GraphRAG inference for alert '{state['alert_name']}' "
            f"(attempt={retry_num + 1})"
        )

        diagnosis = self.diagnostic_agent.analyze_incident(
            alert_name=state["alert_name"],
            container_id=state["container_id"],
            severity=state["severity"],
            raw_logs=state["raw_logs"],
            rag_context=state["rag_context"],
            target_file=state.get("target_file", ""),
            retrieved_fix_doc=state.get("retrieved_fix_doc", ""),
            retry_feedback=state.get("canary_failure_logs", ""),
        )

        confidence = float(diagnosis.get("confidence_score", 0.0))
        attempted = list(state.get("attempted_patches", [])) + [{
            "attempt": retry_num + 1,
            "source": "LLAMA3_GRAPHRAG",
            "function": diagnosis.get("target_function", ""),
            "patch_preview": (diagnosis.get("patched_function_code") or "")[:400],
            "critic_note": diagnosis.get("critic_note", ""),
        }]

        reasoning = (
            f"Llama 3 Diagnostic attempt #{retry_num + 1} completed. "
            f"Confidence: {confidence:.2f}. Patch generated: {'YES' if diagnosis.get('proposed_code_fix') else 'NO'}."
        )

        return {
            "diagnosis": diagnosis,
            "confidence_score": confidence,
            "attempted_patches": attempted,
            "reasoning_logs": state.get("reasoning_logs", []) + diagnosis.get("reasoning_chain", []) + [reasoning],
        }

    # ------------------------------------------------------------------
    # Node 4: Validation Gate (AST Syntax + Isolated TestClient Canary Probe)
    # ------------------------------------------------------------------
    def validation_node(self, state: DiagnosticState) -> dict[str, Any]:
        """Validate AST syntax and run real isolated HTTP probes against candidate patch."""
        confidence = state.get("confidence_score", 0.0)
        diagnosis = dict(state.get("diagnosis") or {})
        proposed_patch = diagnosis.get("proposed_code_fix", "")
        target_file = diagnosis.get("target_file") or state.get("target_file", "")
        alert_name = state.get("alert_name", "UNKNOWN")
        current_retry = state.get("retry_count", 0)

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
                if canary_report.get("verified") and canary_report.get("syntax_valid"):
                    validation_passed = True
                    if confidence < 0.70:
                        logger.info(
                            f"[ValidationGate] Real Canary probes PASSED; overriding false-positive "
                            f"critic rejection (confidence {confidence:.2f} -> 0.85)."
                        )
                        confidence = 0.85
                        diagnosis["confidence_score"] = confidence
                        diagnosis["critic_overridden"] = True
                else:
                    validation_error = (
                        canary_report.get("error_message")
                        or canary_report.get("verification_note")
                        or "Isolated Canary verification rejected the candidate patch"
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

        if validation_passed:
            status_msg = (
                f"Validation PASSED on attempt #{current_retry + 1} "
                f"(Isolated Canary & AST verified, confidence {confidence:.2f})."
            )
            return {
                "diagnosis": diagnosis,
                "confidence_score": confidence,
                "canary_failure_logs": "",
                "reasoning_logs": state.get("reasoning_logs", []) + [status_msg],
            }

        next_retry = current_retry + 1
        failure_trace = (
            f"Attempt #{next_retry} Canary Failure: {validation_error}\n"
            f"Probes: {(canary_report or {}).get('probes', [])}"
        )
        status_msg = (
            f"Validation FAILED on attempt #{next_retry} ({validation_error}). "
            + ("Routing back to Llama 3 for self-correction." if next_retry < MAX_CANARY_RETRIES else "Max retries reached; escalating to Human SRE.")
        )

        return {
            "diagnosis": diagnosis,
            "confidence_score": 0.35,
            "retry_count": next_retry,
            "canary_failure_logs": failure_trace,
            "reasoning_logs": state.get("reasoning_logs", []) + [status_msg],
        }

    # ------------------------------------------------------------------
    # Node 5: DevOps Human Escalation via LangGraph interrupt() + ChatOps
    # ------------------------------------------------------------------
    def escalate_human_node(self, state: DiagnosticState) -> dict[str, Any]:
        """
        Transitions incident to HUMAN_INTERVENTION_REQUIRED, emits a ChatOps/UI
        escalation alert, and pauses execution via LangGraph `interrupt()`.
        """
        diagnosis = dict(state.get("diagnosis") or {})
        target_file = diagnosis.get("target_file") or state.get("target_file", "target_app_3/main.py")
        lineno = str(diagnosis.get("lineno") or "unknown")
        escalation_payload = {
            "status": "HUMAN_INTERVENTION_REQUIRED",
            "alert_id": state.get("alert_id", "unknown"),
            "alert_name": state.get("alert_name", "UNKNOWN"),
            "container_id": state.get("container_id", "unknown"),
            "target_file": target_file,
            "stack_trace": state.get("raw_logs", ""),
            "attempted_patches": state.get("attempted_patches", []),
            "canary_failure_logs": state.get("canary_failure_logs", ""),
            "retry_count": state.get("retry_count", 0),
        }

        # Emit ChatOps escalation card for SRE operators
        try:
            from common.chatops_dispatcher import ChatOpsDispatcher
            ChatOpsDispatcher.dispatch_alert(
                alert_id=escalation_payload["alert_id"],
                alert_type=f"ESCALATION:{escalation_payload['alert_name']}",
                service_name=escalation_payload["container_id"],
                root_cause=(
                    f"Autonomous Canary failed {escalation_payload['retry_count']} time(s): "
                    f"{escalation_payload['canary_failure_logs'][:300]}"
                ),
                target_file=target_file,
                line_number=lineno,
                prev_code=escalation_payload["stack_trace"][:300],
                next_code="# HUMAN_INTERVENTION_REQUIRED: Automated patch rejected by Canary",
            )
        except Exception as chat_err:
            logger.warning(f"[Escalation] ChatOps dispatch warning: {chat_err}")

        diagnosis["validation_passed"] = False
        diagnosis["needs_human_intervention"] = True
        diagnosis["escalation_payload"] = escalation_payload

        logger.warning(
            f"[Escalation] Alert '{escalation_payload['alert_name']}' escalated to "
            f"HUMAN_INTERVENTION_REQUIRED after {escalation_payload['retry_count']} failed canary attempts."
        )

        # Pause graph with LangGraph interrupt() so human SRE can inspect/approve/override
        human_decision = interrupt(escalation_payload)

        return {
            "diagnosis": diagnosis,
            "escalation_payload": escalation_payload,
            "reasoning_logs": state.get("reasoning_logs", []) + [
                f"Human SRE escalation resolved/resumed: {human_decision}"
            ],
        }

    # ------------------------------------------------------------------
    # Conditional Routing Logic
    # ------------------------------------------------------------------
    def route_after_fast_path(self, state: DiagnosticState) -> str:
        if state.get("fast_path_hit", False):
            return "validate_diagnosis"
        return "diagnose_incident"

    def route_after_validation(self, state: DiagnosticState) -> str:
        diagnosis = state.get("diagnosis") or {}
        if diagnosis.get("validation_passed"):
            return "end"
        if state.get("retry_count", 0) < MAX_CANARY_RETRIES:
            return "diagnose_incident"
        return "escalate_human"

    # ------------------------------------------------------------------
    # Graph Construction
    # ------------------------------------------------------------------
    def _build_graph(self):
        """Constructs and compiles the stateful LangGraph execution graph with MemorySaver."""
        builder = StateGraph(cast(Any, DiagnosticState))

        builder.add_node("retrieve_context", self.retrieve_context_node)
        builder.add_node("eval_fast_path", self.fast_path_evaluator_node)
        builder.add_node("diagnose_incident", self.diagnose_incident_node)
        builder.add_node("validate_diagnosis", self.validation_node)
        builder.add_node("escalate_human", self.escalate_human_node)

        builder.add_edge(START, "retrieve_context")
        builder.add_edge("retrieve_context", "eval_fast_path")

        builder.add_conditional_edges(
            "eval_fast_path",
            self.route_after_fast_path,
            {
                "validate_diagnosis": "validate_diagnosis",
                "diagnose_incident": "diagnose_incident",
            },
        )

        builder.add_edge("diagnose_incident", "validate_diagnosis")

        builder.add_conditional_edges(
            "validate_diagnosis",
            self.route_after_validation,
            {
                "end": END,
                "diagnose_incident": "diagnose_incident",
                "escalate_human": "escalate_human",
            },
        )

        builder.add_edge("escalate_human", END)

        return builder.compile(checkpointer=self.checkpointer)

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
        alert_id: str = "",
        thread_id: str | None = None,
    ) -> dict[str, Any]:
        """Invokes compiled LangGraph pipeline with a unique thread_id per incident."""
        incident_thread = thread_id or alert_id or f"inc-{uuid.uuid4().hex[:8]}"
        config = {"configurable": {"thread_id": incident_thread}}

        initial_state: DiagnosticState = {
            "alert_id": alert_id or incident_thread,
            "alert_name": alert_name,
            "container_id": container_id,
            "severity": severity,
            "raw_logs": raw_logs,
            "target_file": target_file,
            "rag_context": [],
            "retrieved_fix_doc": "",
            "diagnosis": None,
            "confidence_score": 0.0,
            "reasoning_logs": ["Diagnostic Graph Orchestrator execution initiated."],
            "fast_path_hit": False,
            "retry_count": 0,
            "attempted_patches": [],
            "canary_failure_logs": "",
            "escalation_payload": None,
        }

        output = dict(self.app.invoke(initial_state, config=config))

        # When interrupted inside escalate_human, LangGraph surfaces `__interrupt__`;
        # enrich returned dict with full checkpointed state so downstream handlers have
        # diagnosis, canary_report, retry_count, and escalation_payload cleanly.
        if "__interrupt__" in output:
            snap = self.app.get_state(config)
            snap_vals = dict(getattr(snap, "values", {}) or {})
            interrupts = output["__interrupt__"]
            escalation_val = None
            if interrupts:
                first_int = interrupts[0]
                escalation_val = getattr(first_int, "value", first_int)
            merged = {**snap_vals, **output}
            diag = dict(merged.get("diagnosis") or {})
            diag["validation_passed"] = False
            diag["needs_human_intervention"] = True
            diag["escalation_payload"] = escalation_val
            diag["validation_error"] = diag.get("validation_error") or "Escalated to HUMAN_INTERVENTION_REQUIRED"
            merged["diagnosis"] = diag
            merged["escalation_payload"] = escalation_val
            merged["confidence_score"] = 0.35
            return merged

        return output
