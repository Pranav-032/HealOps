# 🛡️ HealOps — Autonomous Self-Healing Infrastructure & SRE Platform

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.141-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![LangGraph](https://img.shields.io/badge/LangGraph-1.2-FF6F00)](https://langchain-ai.github.io/langgraph/)
[![Ollama Llama 3](https://img.shields.io/badge/Ollama-Llama%203-000000)](https://ollama.com)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-GraphRAG-6C47FF)](https://www.trychroma.com/)
[![React 19](https://img.shields.io/badge/React-19.3%20%2B%20Vite%208-61DAFB?logo=react&logoColor=black)](https://react.dev)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> **HealOps** is an autonomous Site Reliability Engineering (SRE) platform that intercepts live application failures across a load-balanced target service (`ShopStream`), isolates crashing functions via **AST Dependency GraphRAG + ChromaDB**, synthesizes and critiques surgical Python fixes using local **Ollama (`llama3`)**, validates patches inside an **isolated Shadow Canary Sandbox**, and atomically hot-reloads dual-node services with zero downtime.

---

## 🎯 Project Overview & Key Features

Modern microservice outages demand rapid log triage, codebase context isolation, and safe patch verification under SLA pressure. **HealOps** closes the remediation loop autonomously while persisting full auditability:

- **Multi-Node ShopStream (`:8082` / `:8084`) & Load Balancer (`:8080`):** Runs Primary (`:8082`) and Replica (`:8084`) FastAPI instances sharing SQLite WAL state (`target_app_3/shopstream.db`) behind a round-robin health-probing reverse proxy (`:8080`) with instant failover and dual-node atomic reset.
- **GraphRAG + AST Dependency Slicing & ChromaDB:** `ast_graph_indexer.py` builds a `NetworkX` directed call graph (`backend/data/code_graph.json`) to extract only the failing function and its 1-hop helpers from traceback frames, paired with `ChromaDB` (`all-MiniLM-L6-v2`) incident memory and a fast-path check (`distance < 0.30` with verified fix metadata).
- **Local `OllamaLLM(model="llama3")` Synthesis & Critic Pass:** `DiagnosticAgent` prompts local `llama3` with raw logs, AST-sliced code, module imports, and top RAG documents, enforces placeholder and `ast.parse()` syntax guards, runs a second diff-critic pass, and splices repairs strictly across `lineno`–`end_lineno` while preserving `async def`/signature parity.
- **Isolated Shadow Canary Sandbox:** Before modifying production code, `ShadowCanarySandbox` clones `target_app_3` into an ephemeral scratch workspace, boots an isolated FastAPI `TestClient` against a temporary SQLite copy, and runs compilation, baseline `/health` + catalog checks, and fault-specific replay probes. Failures loop back for up to 2 self-correction retries before escalating via LangGraph `interrupt()` and auto-archiving after 15 seconds.
- **Atomic Action Engine (`:8003`) & SQLite Ledger (`audit.db`):** `remediation_runner.py` guards canary pre-flight + `tempfile` + `os.replace()` writes under a thread lock, triggering Uvicorn hot-reload on both nodes and persisting structured execution records into `backend/module_4_control_portal/data/audit.db`.
- **Live FinOps Telemetry (`psutil`):** On-demand `psutil.oneshot()` inspection of running service PIDs (`rss_mb`, non-blocking `cpu_percent`, rolling `P50`/`P90`/`P99` windows) with cost-savings recommendations and `docker-compose` resource limit overrides.
- **Persistent Local ChatOps & Post-Heal Artifacts:** Formats Slack Block Kit cards persisted in `data/chatops_history/` with per-card persistent acknowledgement (`POST /api/v1/chatops/{alert_id}/ack`), optional `SLACK_WEBHOOK_URL` webhook delivery, SQL index optimization (`common/db_query_optimizer.py`), GitHub PR payloads (`data/github_prs/`), and regression tests (`tests/regression/`).

---

## 🏗️ Architecture & Self-Healing Flowchart

```mermaid
flowchart LR
    U["Storefront & Chaos UI (:3001)"] --> LB["Load Balancer (:8080)"]
    LB --> NA["ShopStream Primary (:8082)"]
    LB --> NB["ShopStream Replica (:8084)"]

    NA & NB -- "Alert Payload (POST /api/v1/alerts/)" --> GW["Control Gateway (:8000)"]
    PROM["Telemetry Webhook (:8001)"] -. "Alertmanager Hook" .-> GW

    GW -- "POST /diagnose" --> DIAG["AI Diagnostics (:8002)"]
    subgraph GraphRAG["LangGraph StateGraph (MemorySaver)"]
        VS["ChromaDB + MiniLM"] --> FP{"Fast-Path Hit? (<0.30)"}
        FP -- "Miss" --> AST["AST GraphRAG Slicer + Ollama llama3 + Critic"]
        FP -- "Hit" --> CAN["Shadow Canary Sandbox (Isolated TestClient)"]
        AST --> CAN
        CAN -- "Fail & Retry < 2" --> AST
        CAN -- "Fail >= 2" --> INT["LangGraph interrupt() -> Human Escalation"]
    end
    DIAG --- GraphRAG

    DIAG -- "Callback (/api/v1/diagnostics/)" --> GW
    GW -- "POST /api/v1/execute" --> ACT["Action Engine (:8003)"]
    ACT -- "Lock + Atomic os.replace() -> Dual-Node Reload" --> NA & NB

    GW --> DB[("SQLite audit.db")]
    GW --> UI["React SRE Command Center (:3000)"]
    GW --> CHAT["Local ChatOps + FinOps"]
```

### 6-Stage Autonomous Remediation Pipeline

1. **Detected (`ALERT_TRIGGERED`)** — Target service or telemetry hook dispatches an `AlertPayload` with port-scoped `container_id`.
2. **Triaged (`ALERT_SHOWN`)** — Gateway deduplicates active incidents by `alert_type` and initializes pipeline tracking.
3. **RAG Diagnosis (`DIAGNOSIS`)** — LangGraph queries ChromaDB (`k=2`) and runs GraphRAG + local Llama 3 root-cause analysis.
4. **AST Synthesized (`FIX_NEEDED`)** — Candidate repair passes `ast.parse()`, placeholder guards, `async def`/signature parity checks, and `lineno`–`end_lineno` splicing.
5. **Canary Sandbox (`FIXING`)** — Isolated subprocess `TestClient` executes compilation, baseline HTTP 200 checks, and fault-replay probes.
6. **Live Healed (`DONE`)** — Action Engine atomically writes the verified patch, both `:8082` and `:8084` hot-reload, the verified fix is indexed back into ChromaDB, and the execution is recorded in `audit.db`.

---

## 🌐 Service & Port Map

| Port | Service | Entrypoint / Directory | Role |
|:---:|---|---|---|
| **`3000`** | **React SRE Command Center** | `frontend_sre_dashboard` (`npm run dev`) | Live 6-stage pipeline UI, AST Dual-Pane Diff, Canary checklist, FinOps, Load Balancer & ChatOps tabs |
| **`3001`** | **React ShopStream Storefront** | `frontend_shopstream` (`npm run dev`) | Consumer e-commerce UI routed through `:8080` with chaos fault triggers |
| **`8000`** | **Module 4 Control Gateway** | `backend.module_4_control_portal.api.main:app` | Central alert ingestion/dedup, diagnostics callback, execution approval, FinOps, ChatOps & `audit.db` |
| **`8001`** | **Module 1 Telemetry Ingest** | `backend.module_1_telemetry.app:app` | Optional Prometheus Alertmanager webhook receiver forwarding to `:8002` and `:8000` |
| **`8002`** | **Module 2 AI Diagnostics** | `backend.module_2_diagnostics.service:app` | LangGraph orchestrator, AST GraphRAG (`code_graph.json`), ChromaDB & Ollama `llama3` |
| **`8003`** | **Module 3 Action Engine** | `backend.module_3_action_engine.service:app` | Pre-flight canary verification + lock-guarded atomic file patching (`remediation_runner.py`) |
| **`8080`** | **HealOps Load Balancer** | `backend.module_4_control_portal.load_balancer.lb_service:app` | Round-robin reverse proxy across `:8082` & `:8084` with sub-10ms failover |
| **`8082`** | **ShopStream Primary (Node A)** | `target_app_3/main.py` | Primary FastAPI e-commerce target service with embedded storefront & SQLite WAL DB |
| **`8084`** | **ShopStream Replica (Node B)** | `target_app_3/replica_runner.py` | Hot-reloading replica node sharing `target_app_3/shopstream.db` |
| **`11434`** | **Ollama Local LLM** | Ollama Desktop / `ollama serve` | Local inference server hosting `llama3` |

---

## 🔥 The 11 Fault Scenarios (`target_app_3/main.py`)

| # | Fault Archetype (`alert_type`) | Target Function | Trigger Endpoint(s) | Defect Behavior |
|:---:|---|---|---|---|
| **1** | `COUPON_ZERODIV_CRASH` | `calculate_discount()` | `GET/POST /cause-coupon-crash`, `GET /api/coupon/validate`, `POST /api/orders/checkout` (`FLASH100` / `ZEROFEES`) | Divides `cart_total` by `discount_factor = 0` (`ZeroDivisionError`) |
| **2** | `INVENTORY_RACE_CORRUPTION` | `stock_update_unsafe()` | `GET/POST /cause-fault-2`, `POST /api/orders/checkout` | Concurrent checkout race test *(baseline function currently pre-hardened with SQLite `BEGIN IMMEDIATE`; trigger still probes & emits alert)* |
| **3** | `SESSION_LEAK_HIGH_MEMORY` | `log_product_view()` | `GET/POST /cause-memory-leak`, `GET /api/products` | Appends unbounded ~4KB catalog snapshots into global `ANALYTICS_STREAM` / `PRODUCT_VIEW_LOG` |
| **4** | `KEYERROR_SCHEMA_CRASH` | `process_payment_details()` | `GET/POST /cause-fault-4`, `POST /api/orders/checkout` (`CARD`) | Direct `payment_data['payment_details']['token']` indexing raises `KeyError` when nested keys are absent |
| **5** | `DB_CONN_LEAK` | `fetch_order_analytics_leaky()` | `GET/POST /cause-fault-5`, `GET /api/orders/analytics` | Opens raw `sqlite3.connect(DB_PATH)` without closing or `with` management |
| **6** | `ENV_VAR_CRASH` | `read_payment_secret()` | `GET/POST /cause-fault-6`, `GET /api/deals/vip` | Direct `os.environ['PAYMENT_SECRET_KEY']` raises `KeyError` when unset |
| **7** | `API_TIMEOUT_CASCADE` | `verify_with_payment_gateway()` | `GET/POST /cause-fault-7` | Calls `requests.get(gateway_url)` with no `timeout=` argument or exception handling |
| **8** | `DB_DEADLOCK` | `atomic_bundle_decrement()` | `GET/POST /cause-fault-8` | Two `INSERT INTO inventory_log` writes without canonical SKU lock ordering or deadlock retry |
| **9** | `REDOS_CPU_SPIKE` | `validate_promo_input()` | `GET/POST /cause-fault-9` | Nested quantifier regex `r'^([a-zA-Z0-9]+)+$'` triggers catastrophic backtracking |
| **10** | `N_PLUS_1_QUERY` | `get_orders_with_lifetime_value()` | `GET/POST /cause-fault-10` | Executes `SELECT SUM(total_inr)` per order inside loop instead of single `GROUP BY` query |
| **11** | `PRODUCT_DETAIL_CRASH` | `get_product_detail()` | `GET/POST /cause-product-crash`, `GET /api/products/LT-DELL-XPS15` | Direct `product["specs"]["dimensions"]["depth"]` subscript fails with `TypeError` when `specs` is `None` |

*(Additional CPU starvation check: `unindexed_search()` at `GET /api/products/search` and `GET/POST /cause-cpu-starvation` emits `HIGH_CPU_LOAD`.)*

---

## ⚙️ Prerequisites & Quick Start

### Prerequisites
- **Python 3.10+** (tested on Python 3.13)
- **Node.js 18+** & **npm**
- **Ollama** running locally (`http://localhost:11434`) with `llama3` pulled:
  ```powershell
  ollama pull llama3
  ```

### First-Time Setup

```powershell
git clone https://github.com/Pranav-032/HealOps.git
cd HealOps

python -m venv venv
.\venv\Scripts\Activate.ps1

pip install -r backend/module_1_telemetry/requirements.txt
pip install -r backend/module_2_diagnostics/requirements.txt
pip install -r backend/module_3_action_engine/requirements.txt
pip install -r backend/module_4_control_portal/requirements.txt
pip install -r target_app_3/requirements.txt

cd frontend_sre_dashboard; npm install; cd ..
cd frontend_shopstream; npm install; cd ..

copy .env.example .env
```

### Start & Stop Commands

Ensure Ollama Desktop (or `ollama serve`) is running first, then manage the entire stack with the two PowerShell scripts:

```powershell
# Start all HealOps services in separate desktop windows:
.\start_all_windows.ps1

# Stop all HealOps services cleanly:
.\stop_all.ps1
```

Optional Docker infrastructure containers (Prometheus `:9090` & Ollama `:11434`):
```powershell
docker compose up -d
```

---

## 🚀 Usage, Fast-Path & Reset Flow

1. Open **ShopStream Storefront** at `http://localhost:3001` (or `http://localhost:8080`) and the **SRE Command Center** at `http://localhost:3000`.
2. Verify cluster health:
   ```powershell
   @("http://localhost:8000/health","http://localhost:8002/health","http://localhost:8003/health","http://localhost:8080/api/lb/status","http://localhost:8082/health","http://localhost:8084/health") | ForEach-Object {
       try { $r = Invoke-RestMethod $_ -TimeoutSec 3; Write-Host "✅ $_" -ForegroundColor Green }
       catch { Write-Host "❌ $_" -ForegroundColor Red }
   }
   ```
3. **Trigger & Heal:** Click any chaos trigger in ShopStream (e.g., `FLASH100` or Dell XPS 15 `specs` crash). Observe the 6 stages advance on `http://localhost:3000`, inspect the AST Dual-Pane Diff and Canary probe checklist, then confirm HTTP `200` recovery on both `:8082` and `:8084`.
4. **RAG Fast-Path:** Re-triggering an already-healed fault queries ChromaDB (`distance < 0.30` with `VERIFIED FIX:`) to bypass full Llama 3 generation while still running Shadow Canary verification before atomic promotion.
5. **Reset for Next Demo:**
   ```powershell
   Invoke-RestMethod -Uri "http://localhost:8082/api/reset-codebase" -Method Post
   ```
   This restores `target_app_3/main.py` atomically from `.main_faulty_backup.py`, resets `shopstream.db` inventory/orders, clears active alerts on `:8000`, and syncs the peer replica (`:8084`).

---

## 🔐 Environment Variables

Defaults are loaded in `common/config.py` and templated in [`.env.example`](.env.example):

| Variable | Default / Example | Purpose |
|---|---|---|
| `OLLAMA_HOST` / `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama inference server URL |
| `OLLAMA_MODEL` / `MODEL_NAME` | `llama3` | Local LLM model for RCA, patch synthesis & diff critic |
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

## 🛠️ Troubleshooting

- **`[WinError 10061]` on Diagnostics / Llama 3 Offline:** Start Ollama Desktop or `ollama serve` on port `11434` and verify `ollama list` includes `llama3`.
- **Port Already in Use (`10048` / `EADDRINUSE`):** Run `.\stop_all.ps1` to kill orphaned listeners on ports `3000`, `3001`, `8000`, `8002`, `8003`, `8080`, `8082`, `8084`, `8501`.
- **`ModuleNotFoundError: No module named 'common'`:** Always launch services from `d:\HealOps` (handled automatically by `.\start_all_windows.ps1`).
- **Corrupted Vector Store:** Remove `backend/module_2_diagnostics/data/chroma_db` and restart `:8002` to re-seed default SRE runbooks.

---

## 🧰 Tech Stack & Repository Structure

| Category | Technologies & Verified Versions |
|---|---|
| **Backend & APIs** | Python `3.10+`, FastAPI `0.141.1`, Uvicorn `0.52.1`, Pydantic Settings `2.15.0`, HTTPX `0.28.1` |
| **Frontend Dashboards** | React `19.3.1`, Vite `8.3.5`, Tailwind CSS `4.3.3`, Lucide React `1.63.0` |
| **AI / LLM & GraphRAG** | LangGraph `1.2.11` (`MemorySaver`, `interrupt`), Ollama (`llama3`), `langchain-ollama` `1.1.0`, NetworkX `3.6.1`, Python `ast` |
| **Vector Store & Embeddings** | ChromaDB `1.5.9`, `langchain-chroma` `1.1.0`, `sentence-transformers` `5.7.0` (`all-MiniLM-L6-v2`) |
| **Observability & Storage** | Prometheus, `prometheus-client` `0.26.0`, `psutil` `7.2.2`, Docker SDK `7.2.0`, SQLite WAL (`shopstream.db`, `audit.db`) |

```text
HealOps/
├── backend/
│   ├── module_1_telemetry/         # Alertmanager webhook receiver (:8001) & Prometheus config
│   ├── module_2_diagnostics/       # LangGraph orchestrator, DiagnosticAgent, AST GraphRAG & ChromaDB (:8002)
│   ├── module_3_action_engine/     # Isolated patch executor, remediation_runner (:8003) & Docker SDK wrapper
│   └── module_4_control_portal/    # Gateway API (:8000), Load Balancer (:8080) & legacy dashboard assets
├── common/                         # Shared config, schemas, ShadowCanarySandbox, FinOps, ChatOps, DB & PR helpers
├── target_app_3/                   # ShopStream Primary (:8082) & Replica (:8084) with 11 faults + .main_faulty_backup.py
├── frontend_sre_dashboard/         # React 19 + Vite SRE Command Center (:3000)
├── frontend_shopstream/            # React 19 + Vite Storefront UI (:3001)
├── tests/regression/               # Auto-generated pytest regression suites
├── docker-compose.yml              # Optional Prometheus (:9090) & Ollama (:11434) containers
├── start_all_windows.ps1           # Primary 1-click multi-window Windows launcher
├── stop_all.ps1                    # Primary 1-click service terminator (calls stop_all.py)
└── stop_all.py                     # Cross-platform port process terminator
```

---

## 👤 Author & License

**Pranav Kanade** — GitHub: [@Pranav-032](https://github.com/Pranav-032)

Released under the [MIT License](https://opensource.org/licenses/MIT).
