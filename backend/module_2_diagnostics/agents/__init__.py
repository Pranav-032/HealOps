"""
Agents sub-package providing Llama 3 diagnostic reasoning and LangGraph workflow orchestration.
"""

try:
    from backend.module_2_diagnostics.agents.diagnostic_agent import DiagnosticAgent
    from backend.module_2_diagnostics.agents.graph_orchestrator import GraphOrchestrator
except ImportError:
    from module_2_diagnostics.agents.diagnostic_agent import DiagnosticAgent
    from module_2_diagnostics.agents.graph_orchestrator import GraphOrchestrator

__all__ = ["DiagnosticAgent", "GraphOrchestrator"]
