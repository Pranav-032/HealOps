# Module 2: Agentic AI Diagnostic & RAG Engine

## Overview
`module_2_diagnostics` operates as the cognitive decision-making brain of **HealOps Orchestrator**. It ingests structured `AlertPayload` objects from Module 1, performs semantic Retrieval-Augmented Generation (RAG) against ChromaDB using SRE knowledge base docs, and executes stateful multi-agent reasoning via LangGraph and local Llama 3 (via Ollama) to produce typed `DiagnosticResult` objects.

## Technical Architecture & Workflow
1. **Alert Ingestion (`service.py`):** Exposes FastAPI endpoint `POST /diagnose` listening for `AlertPayload` models.
2. **Context Retrieval (`rag/vector_store.py`):** Encodes error signatures into embeddings and queries the local ChromaDB instance for top-$K$ semantically matching SRE troubleshooting guides.
3. **Multi-Agent Orchestration (`agents/`):**
   - **`diagnostic_agent.py`:** Leverages Ollama (Llama 3) to execute Root Cause Analysis (RCA) and formulate remediation parameters.
   - **`graph_orchestrator.py`:** Manages a stateful `LangGraph` graph handling document retrieval, diagnostic execution, and XAI reasoning tracking.
4. **Structured Output:** Produces a validated `DiagnosticResult` schema and dispatches it downstream to Module 3 (`http://localhost:8003/execute`) and Module 4 (`http://localhost:8000/api/execution`).

## Setup & Running Locally

### 1. Install Dependencies
```bash
pip install -r module_2_diagnostics/requirements.txt