# 📁 HealOps Concepts — Architecture, Directory Structure & Library Reference

## 1. Repository Purpose

`healops-concepts` serves as the modular testbed, architectural blueprint, and prototyping laboratory for **HealOps**—an enterprise autonomous self-healing container infrastructure powered by multi-agent graph workflows, deterministic telemetry, and RAG-guided code remediation. It defines the formal design patterns, cross-module interface boundaries, and operational runbooks required to detect, isolate, test, and hot-patch production incidents in sub-20 milliseconds. The workspace acts as the single source of truth for engineering teams onboarding microservices, evaluating chaos resilience, and verifying automated AST remediation pipelines.

---

## 2. Directory Architecture & Subfolder Breakdown

Below is the exhaustive mapping of the HealOps directory architecture, detailing the core responsibility of each top-level domain and a concise one-line functional explanation of every constituent subfolder and service module.

### Top-Level Architecture Overview

```
HealOps/
├── backend/                    # Core microservices orchestration hub housing all 4 modules
│   ├── module_1_telemetry/     # Observability sensors, Prometheus scrapers, and ingestion pipeline
│   ├── module_2_diagnostics/   # Multi-agent LangGraph reasoning, ChromaDB vector store, and RAG diagnostics
│   ├── module_3_action_engine/ # AST patch synthesis, security guardrails, Docker execution, and canary sandboxes
│   └── module_4_control_portal/# Governance portal, Layer 7 load balancer, and immutable SQLite audit store
├── common/                     # Reusable foundation layer, schemas, utilities, and resilience engines
├── target_app_3/               # Active production-grade target application (ShopStream) & replicas
├── frontend_sre_dashboard/     # React 19 mission-critical observability command center (:3000)
├── frontend_shopstream/        # React 19 consumer storefront & HealOps Cloud Marketplace (:8082 / :3001)
└── data/                       # Shared runtime staging directory and temporary canary isolation scratchpad
```

---

### Comprehensive Subfolder & Component Map

#### **`backend/`**
Central orchestration package consolidating the four core autonomous self-healing backend microservices into a unified, modular architecture.
- `__init__.py`: Initializes the backend package and guarantees runtime `sys.path` resolution for both relative and root executions.

#### **`backend/module_1_telemetry/`**
Non-blocking real-time observability sensor and aggregation pipeline responsible for capturing container health signals, system metrics, and application log events.
- `prometheus/`: Houses Prometheus scrape configurations, alert threshold rules (`alert.rules.yml`), and service discovery manifests.
- `scrapers/`: Parses streaming container stdout/stderr log buffers and extracts exception stack traces into structured JSON payloads.
- `app.py`: High-performance FastAPI telemetry ingestion server exposing metric collection endpoints on port `8001`.

#### **`backend/module_2_diagnostics/`**
AI-powered diagnostics reasoning engine coordinating multi-agent graph workflows, vector semantic search, and RAG-guided root cause analysis.
- `agents/`: Implements LangGraph state machine orchestrators and LLM diagnostic agents that formulate root-cause hypotheses.
- `rag/`: Manages ChromaDB vector embeddings and semantic similarity searches against historical incident runbooks.
- `knowledge_base/`: Stores curated incident post-mortems, failure patterns, and gold-standard remediation Markdown runbooks.
- `data/chroma_db/`: Persistent embedded vector database storing index segments and embeddings for fast semantic incident retrieval.
- `service.py`: FastAPI diagnostics coordinator exposing root-cause diagnosis and remediation proposal endpoints on port `8002`.

#### **`backend/module_3_action_engine/`**
Automated remediation execution engine that safely compiles, validates, and deploys AST code patches and container recovery commands.
- `guardrails/`: Enforces strict Abstract Syntax Tree (AST) security inspection, token limits, and command execution blacklists.
- `executor/`: Interfaces with the Docker Engine SDK and filesystem to execute hot patches, container restarts, and canary rollouts.
- `chaos_sandbox/`: Houses chaos engineering utilities and fault-injection scripts for resilience benchmarking.
- `chaos_sandbox/target_app`: *(Audited for retirement)* Legacy mock container environment.
- `chaos_sandbox/target_app_2`: *(Audited for retirement)* Deprecated experimental iteration of target application.
- `chaos_sandbox/target_app_3`: *(Audited for retirement)* Redundant sandbox copy superseded by active root `target_app_3`.
- `service.py`: FastAPI remediation execution service receiving diagnosed remediation plans on port `8003`.

#### **`backend/module_4_control_portal/`**
Administrative governance and traffic control hub managing human-in-the-loop approvals, audit logging, and Layer 7 load balancing.
- `api/`: Exposes backend REST APIs and FastAPI routing for incident approvals and audit histories.
- `api/routes/`: Contains modular route handlers for alert management, manual approval overrides, and audit query operations.
- `dashboard/`: Lightweight administrative web console (HTML5/CSS3/Vanilla JS) for manual operators.
- `load_balancer/`: Implements Layer 7 resilient traffic routing, circuit breaking, health checking, and replica failover on port `8080`.
- `data/`: Stores the immutable SQLite audit database (`audit.db`) recording all incident lifecycles and recovery latencies.

#### **`common/`**
Shared foundation layer providing reusable cross-module utilities, Pydantic schema definitions, enterprise resilience engines, and external integration clients.
- `schemas/`: Defines Pydantic data contracts, incident alert formats, and telemetry payload models across all microservices.
- `chatops_dispatcher.py`: Dispatches interactive incident notification cards and automated remediation summaries to Slack, Discord, and Teams webhooks.
- `config.py`: Centralized environment configuration and service registry defining network ports, API endpoints, and timeouts.
- `db_query_optimizer.py`: Analyzes active database query logs, identifies N+1 antipatterns, and calculates missing index recommendations.
- `env_recovery.py`: Validates runtime configuration schemas and automatically recovers missing or corrupted environment variables.
- `finops_optimizer.py`: Evaluates compute and memory allocation efficiency to recommend cost-saving instance rightsizing.
- `github_pr_generator.py`: Provisions isolated Git branches, formats AST patch diffs, and submits automated remediation pull requests to GitHub.
- `predictive_anomaly.py`: Evaluates rolling metric time-series trends using regression models to forecast impending container resource exhaustion.
- `regression_test_generator.py`: Generates targeted pytest regression test suites automatically from captured production exception stack traces.
- `shadow_canary.py`: Orchestrates pre-flight shadow canary isolation sandboxes to synthetically verify patches before production deployment.

#### **`target_app_3/`**
Active, standalone e-commerce target application (ShopStream) serving real traffic, hosting 11 embedded chaos fault archetypes and microservice replicas.
- `main.py`: Production-grade ShopStream FastAPI e-commerce backend running on port `8082`.
- `replica_runner.py`: Spawns and manages dynamic replica instances on ports `8084` and `8085`.
- `shopstream.db`: SQLite database for catalog inventory, customer carts, and discount vouchers.
- `pyproject.toml` & `requirements.txt`: Project dependencies and configuration definitions.
- `.main_faulty_backup.py`: Golden baseline backup for chaos fault reset cycles.

#### **`frontend_sre_dashboard/`**
React 19 + Vite + Tailwind CSS v4 mission-critical observability command center running on port `3000`.
- `src/components/`: Modular React components including TelemetryCard, AstDiffViewer, and MicroserviceTopology.

#### **`frontend_shopstream/`**
React 19 + Vite + Tailwind CSS v4 premium consumer e-commerce storefront and HealOps Cloud Marketplace running on port `8082` / port `3001`.
- `src/components/`: Glassmorphic storefront components, ChaosInjectionHud, ServiceTiers, ProcurementDrawer, and RoiCalculator.

#### **`data/`**
Central data staging directory.
- `canary_sandbox/`: Transient staging environment used during pre-flight shadow canary patch verification.

---

## 3. Complete Tech Stack & Library Reference

The HealOps autonomous infrastructure is engineered with a four-tier architecture designed for deterministic execution, strict security guardrails, and sub-20ms remediation.

### (1) Agentic Orchestration & Core LLM Workflows
- **`langgraph`**: Constructs deterministic, cyclic state graph workflows enabling multi-agent reflection, hypothesis generation, and verification loops.
- **`langchain`**: Provides foundational abstractions for prompt templating, output parsing, document loading, and LLM tool execution.
- **`ollama`**: Executes local, air-gapped open-weights models (Llama 3, CodeLlama) with zero external network egress, ensuring enterprise privacy and predictable inference latency.

### (2) Vector Storage & RAG (Retrieval-Augmented Generation)
- **`chromadb`**: High-performance embedded vector database for fast nearest-neighbor incident similarity indexing.
- **`sentence-transformers`**: Dense semantic text embedding models (`all-MiniLM-L6-v2`) converting stack traces, code snippets, and post-mortems into semantic vectors.
- **`tiktoken`**: Fast BPE token calculation and context-window budgeting for LLM prompt payloads.

### (3) Backend, APIs & Telemetry
- **`fastapi`**: High-performance asynchronous ASGI web framework powering all microservice endpoints.
- **`uvicorn`**: Asynchronous HTTP/1.1 and WebSocket ASGI production web server.
- **`pydantic` & `pydantic-settings`**: Strict data validation, environment variable management, and payload schemas.
- **`prometheus_client`**: Native Prometheus instrumentation providing counters, gauges, histograms, and `/metrics` scrape endpoints.
- **`httpx` & `requests`**: Async and sync HTTP networking clients for high-throughput inter-service communication.

### (4) System Inspection, AST & Execution Sandboxing
- **`ast` (Python Standard Library)**: Native Abstract Syntax Tree parser and transformer used to inspect, analyze, and rewrite code at the compiler level without string manipulation risks.
- **`docker` (Docker SDK for Python)**: Direct container lifecycle control for isolated sandboxes, live container reloads, and image management.
- **`sqlite3`**: Embedded relational database engine for immutable audit trails and target application storage.
