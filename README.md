# 🛡️ HealOps — Autonomous Self-Healing Infrastructure & SRE Platform

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.141-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![LangGraph](https://img.shields.io/badge/LangGraph-1.2-FF6F00)](https://langchain-ai.github.io/langgraph/)
[![Ollama Llama 3](https://img.shields.io/badge/Ollama-Llama%203-000000)](https://ollama.com)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-GraphRAG-6C47FF)](https://www.trychroma.com/)
[![React 19](https://img.shields.io/badge/React-19.3%20%2B%20Vite%208-61DAFB?logo=react&logoColor=black)](https://react.dev)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> **HealOps** is an autonomous Site Reliability Engineering (SRE) platform that intercepts runtime failures, isolates crashing functions via **AST Dependency GraphRAG + ChromaDB**, synthesizes and critiques surgical Python fixes using local **Ollama (`llama3`)**, validates patches inside an **isolated Shadow Canary Sandbox**, and atomically hot-reloads dual-node services with zero downtime.

---

## 🎯 Problem Statement & Key Features

Modern microservice outages require manual log triage, context switching, and risky hotfixes under SLA pressure. **HealOps** automates the full closed-loop remediation lifecycle while keeping every mutation verifiable and reversible:

- **GraphRAG + ChromaDB Incident Memory:** Indexes target modules into a `NetworkX` AST call graph (`backend/data/code_graph.json`) to slice only the failing function and its 1-hop dependencies, paired with persistent `ChromaDB` (`all-MiniLM-L6-v2`) similarity retrieval (`distance < 0.30` fast-path for repeat incidents).
- **Local LLM Surgical Patching & Critic Review:** `DiagnosticAgent` prompts local `OllamaLLM(model="llama3")` with traceback frames, AST-sliced code, module imports, and RAG context, enforces placeholder/syntax checks (`ast.parse`), runs a diff critic pass, and splices repairs strictly over `lineno`–`end_lineno`.
- **Isolated Shadow Canary Verification:** Before touching live code, `ShadowCanarySandbox` clones the target app into an ephemeral scratch directory, boots an isolated FastAPI `TestClient` against an ephemeral SQLite DB copy, and replays failing HTTP/concurrency/regex probes. Failed patches loop back for self-correction (`MAX_CANARY_RETRIES = 2`) or escalate via LangGraph `interrupt()` and auto-archive to SQLite `audit.db`.
- **Atomic Multi-Node Self-Healing & Load Balancing:** `remediation_runner.py` (`:8003`) applies lock-guarded `tempfile` + `os.replace()` writes, triggering Uvicorn hot-reload across both Primary (`:8082`) and Replica (`:8084`) ShopStream nodes behind a round-robin health-checking Load Balancer (`:8080`).
- **Live FinOps, Persistent ChatOps & DB Index Optimizer:**
  - **FinOps Optimizer:** On-demand `psutil.oneshot()` process RSS/CPU telemetry (`P50`/`P90`/`P99`) with monthly/annual cloud cost-savings estimates and `docker-compose` resource limit overrides.
  - **Local ChatOps Console:** Formats Slack Block Kit cards persisted locally in `data/chatops_history/` (with optional `SLACK_WEBHOOK_URL` delivery) and per-card persistent acknowledgement (`POST /api/v1/chatops/{alert_id}/ack`).
  - **SQL Query Index Optimizer:** Inspects `shopstream.db` via `PRAGMA index_list('orders')` and applies safe `CREATE INDEX` migrations.
  - **Post-Heal Artifacts:** Generates exportable GitHub PR markdown/CLI payloads (`data/github_prs/`) and `pytest` regression tests (`tests/regression/`).
- **11 Injectable Chaos Fault Archetypes:** Includes `ZeroDivisionError`, Inventory Race Condition, Unbounded Session Heap Leak, Schema `KeyError`, SQLite Connection Leak, Missing Env Var Crash, API Timeout Cascade, DB Deadlock, ReDoS Backtracking, N+1 SQL Query Cascade, and `NoneType` Spec Subscript Crash.

---

## 🏗️ Architecture Overview

```mermaid
flowchart LR
    U["Storefront & Chaos UI (:3001)"] --> LB["Load Balancer (:8080)"]
    LB --> NA["ShopStream Primary (:8082)"]
    LB --> NB["ShopStream Replica (:8084)"]

    NA & NB -- "Alert Payload (POST /api/v1/alerts/)" --> GW["Control Gateway (:8000)"]
    PROM["Prometheus / Module 1 (:8001)"] -. "Alertmanager Webhook" .-> GW

    GW -- "POST /diagnose" --> DIAG["AI Diagnostics (:8002)"]
    subgraph GraphRAG["LangGraph StateGraph"]
        VS["ChromaDB + MiniLM"] --> FP{"Fast-Path? (<0.30)"}
        FP -- "Miss" --> AST["NetworkX AST Slicer + Ollama llama3"]
        FP -- "Hit" --> CAN["Shadow Canary Sandbox"]
        AST --> CAN
        CAN -- "Retry (<2)" --> AST
        CAN -- "Escalate" --> INT["LangGraph interrupt()"]
    end
    DIAG --- GraphRAG

    DIAG -- "Callback (/api/v1/diagnostics/)" --> GW
    GW -- "POST /api/v1/execute" --> ACT["Action Engine (:8003)"]
    ACT -- "Atomic os.replace() + Hot-Reload" --> NA & NB

    GW --> DB[("SQLite audit.db")]
    GW --> UI["React SRE Command Center (:3000)"]
```

### 6-Stage Autonomous Remediation Pipeline

1. **Detected (`ALERT_TRIGGERED`)** — Target service or telemetry hook dispatches structured error payload.
2. **Triaged (`ALERT_SHOWN`)** — Gateway deduplicates active alerts and initializes pipeline state.
3. **RAG Diagnosis (`DIAGNOSIS`)** — LangGraph queries ChromaDB (`k=2`) and runs AST GraphRAG + Llama 3 RCA.
4. **AST Synthesized (`FIX_NEEDED`)** — Candidate function patch passes `ast.parse()`, placeholder checks, and line-range splicing.
5. **Canary Sandbox (`FIXING`)** — Isolated `TestClient` executes compilation, baseline health, and fault-replay probes.
6. **Live Healed (`DONE`)** — Action Engine atomically patches disk; both nodes reload; fix is indexed into ChromaDB and logged in `audit.db`.

---

## 🧰 Tech Stack

| Category | Technologies & Versions (Verified in Repo) |
|---|---|
| **Backend & APIs** | Python `3.10+`, FastAPI `0.141.1`, Uvicorn `0.52.1`, Pydantic Settings `2.15.0`, HTTPX `0.28.1` |
| **Frontend Dashboards** | React `19.3.1`, Vite `8.3.5`, Tailwind CSS `4.3.3`, Lucide React `1.63.0` |
| **AI / LLM & GraphRAG** | LangGraph `1.2.11` (`MemorySaver`, `interrupt`), Ollama (`llama3`), `langchain-ollama` `1.1.0`, NetworkX `3.6.1`, Python `ast` |
| **Vector Store & Embeddings** | ChromaDB `1.5.9`, `langchain-chroma` `1.1.0`, `sentence-transformers` `5.7.0` (`all-MiniLM-L6-v2`) |
| **Observability & Infra** | Prometheus (`prom/prometheus`), `prometheus-client` `0.26.0`, `psutil` `7.2.2`, Docker SDK `7.2.0`, Docker Compose |
| **Database & Storage** | SQLite (WAL mode for `shopstream.db`, `audit.db`, `chroma.sqlite3`), JSON state artifacts (`code_graph.json`, ChatOps/PR logs) |

---

## 📁 Project Directory Structure

```text
HealOps/
├── backend/
│   ├── module_1_telemetry/         # Alertmanager webhook receiver (:8001) & Prometheus config
│   ├── module_2_diagnostics/       # LangGraph orchestrator, DiagnosticAgent, AST GraphRAG & ChromaDB (:8002)
│   ├── module_3_action_engine/     # Isolated patch executor, remediation_runner (:8003) & Docker SDK wrapper
│   └── module_4_control_portal/    # Gateway API (:8000), Load Balancer (:8080), & Streamlit portal
├── common/                         # Shared config, schemas, ShadowCanarySandbox, FinOps, ChatOps, DB & PR helpers
├── target_app_3/                   # ShopStream FastAPI storefront (Primary :8082 & Replica :8084) with 11 faults
├── frontend_sre_dashboard/         # React 19 + Vite SRE Command Center (:3000)
├── frontend_shopstream/            # React 19 + Vite Storefront UI + Chaos Injection HUD (:3001)
├── tests/                          # Unit & auto-generated regression tests
├── docker-compose.yml              # Optional Prometheus (:9090) & Ollama (:11434) containers
├── pyproject.toml                  # Ruff & Pyright configuration
├── .env.example                    # Environment variable template
├── start_all_windows.ps1           # Launches all 8 service windows on Windows
├── start_all_tabs.ps1              # Launches services in Windows Terminal tabs
└── stop_all.ps1                    # Stops all HealOps processes
```

---

## ⚙️ Prerequisites & Quickstart Setup

### Prerequisites
- **Python 3.10+** (tested on Python 3.13)
- **Node.js 18+** & **npm** (for the React frontends)
- **Ollama** installed locally (or via `docker-compose.yml`) with `llama3` pulled:
  ```bash
  ollama pull llama3
  ```
- **Docker** *(optional)* — only needed if running `docker-compose.yml` (`prom/prometheus`, `ollama/ollama`) or container actions via `DockerSDKClient`.

### 1. Clone & Create Virtual Environment

```powershell
git clone https://github.com/Pranav-032/HealOps.git
cd HealOps

python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 2. Install Python & Frontend Dependencies

```powershell
pip install -r backend/module_1_telemetry/requirements.txt
pip install -r backend/module_2_diagnostics/requirements.txt
pip install -r backend/module_3_action_engine/requirements.txt
pip install -r backend/module_4_control_portal/requirements.txt
pip install -r target_app_3/requirements.txt

cd frontend_sre_dashboard; npm install; cd ..
cd frontend_shopstream; npm install; cd ..
```

### 3. Configure Environment & Start Services

```powershell
copy .env.example .env
# Ensure Ollama Desktop or `ollama serve` is running on http://localhost:11434

# Launch all 8 services in separate Windows consoles:
.\start_all_windows.ps1
# Or in Windows Terminal tabs:
.\start_all_tabs.ps1
```

Optional infrastructure containers (Prometheus `:9090` + Ollama `:11434`):
```bash
docker compose up -d
```

To stop all local processes cleanly:
```powershell
.\stop_all.ps1
```

---

## 🔐 Environment Variables

All configuration defaults are managed in `common/config.py` and templated in [`.env.example`](.env.example):

| Variable | Default / Example | Purpose |
|---|---|---|
| `OLLAMA_HOST` / `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama inference server URL |
| `OLLAMA_MODEL` / `MODEL_NAME` | `llama3` | Local LLM model for RCA & patch synthesis |
| `CHROMA_DB_DIR` | `./backend/module_2_diagnostics/data/chroma_db` | Persistent ChromaDB directory |
| `PROMETHEUS_URL` | `http://localhost:9090` | Prometheus server URL |
| `DOCKER_SOCKET_PATH` | `npipe:////./pipe/docker_engine` | Docker socket/pipe URI |
| `MODULE_1_TELEMETRY_URL` | `http://localhost:8001` | Telemetry webhook microservice |
| `MODULE_2_DIAGNOSTICS_URL` | `http://localhost:8002/diagnose` | AI Diagnostics endpoint |
| `MODULE_3_ACTION_ENGINE_URL` | `http://localhost:8003/api/v1/execute` | Action Engine patch endpoint |
| `MODULE_4_CONTROL_PORTAL_URL` | `http://localhost:8000/api/v1/alerts/` | Gateway alert ingestion URL |
| `MODULE_4_DIAGNOSTICS_CALLBACK_URL` | `http://localhost:8000/api/v1/diagnostics/` | Gateway diagnostics callback URL |
| `SHOPSTREAM_PORT` | `8082` | Target app port (`8084` for `replica_runner.py`) |
| `SLACK_WEBHOOK_URL` | *(empty)* | Optional external Slack webhook for ChatOps cards |
| `LOG_LEVEL` | `INFO` | Service logging verbosity |

---

## 🚀 Usage / Demo Flow

1. Open the **ShopStream Storefront** at `http://localhost:3001` (routed via Load Balancer `http://localhost:8080`) and the **SRE Command Center** at `http://localhost:3000`.
2. Click **Reset Codebase to Baseline** in the Chaos HUD to guarantee all 11 faults are active on both Node A (`:8082`) and Node B (`:8084`).
3. Inject any fault (for example, **Fault 1: `FLASH100` Coupon Crash** or **Fault 11: Dell XPS 15 `NoneType` Specs Crash**).
4. Watch the **SRE Command Center (`:3000`)**:
   - The 6-stage pipeline advances chronologically (`Detected → Triaged → RAG Diagnosis → AST Synthesized → Canary Sandbox → Live Healed`).
   - Expand the **AST Dual-Pane Diff** and **Executive & SRE Summary Card** to inspect the exact line-range splice and all 5 Canary probe latencies.
   - Explore the **Load Balancer**, **FinOps Memory Optimizer** (`psutil.oneshot` telemetry), and **ChatOps & SQL Profiler** tabs.
5. Verify both Node A (`:8082`) and Node B (`:8084`) return `HTTP 200` on the previously failing endpoint.

---

## 👤 Author & License

**Pranav Kanade** — GitHub: [@Pranav-032](https://github.com/Pranav-032)

Released under the [MIT License](https://opensource.org/licenses/MIT).
