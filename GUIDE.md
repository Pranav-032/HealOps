# 🛡️ HealOps Orchestrator — Complete Production & SRE Operational Guide

> **Autonomous Self-Healing DevOps & SRE Framework**  
> HealOps detects container anomalies, extracts live application telemetry, executes cognitive AI root-cause analysis (RCA) via LangGraph & Llama 3, and applies verified AST-validated code patches with Human-in-the-Loop (HITL) approval — featuring sub-second RAG fast-path remediation.

---

## 📋 Table of Contents

1. [System Architecture & Port Allocation](#-system-architecture--port-allocation)
2. [Target App 3 Architecture & "Where is the HTML?"](#-target-app-3-architecture--where-is-the-html)
3. [Prerequisites & Environment Setup](#-prerequisites--environment-setup)
4. [Step-by-Step Multi-Terminal Startup Guide](#-step-by-step-multi-terminal-startup-guide)
5. [Comprehensive Problem Simulation & Self-Healing Walkthrough](#-comprehensive-problem-simulation--self-healing-walkthrough)
   - [Fault 1: Unhandled Discount Crash (`ZeroDivisionError`)](#fault-1-unhandled-discount-crash-zerodivisionerror)
   - [Fault 2: Unbounded Analytics Memory Leak (`HIGH_MEMORY_USAGE`)](#fault-2-unbounded-analytics-memory-leak-high_memory_usage)
   - [Fault 3: Blocking CPU Event-Loop Starvation (`HIGH_CPU_LOAD`)](#fault-3-blocking-cpu-event-loop-starvation-high_cpu_load)
6. [RAG Fast-Path Verification Instructions](#-rag-fast-path-verification-instructions)
7. [API Endpoints Reference](#-api-endpoints-reference)
8. [SRE Operational Troubleshooting Runbook](#-sre-operational-troubleshooting-runbook)

---

## 🏗️ System Architecture & Port Allocation

HealOps coordinates five decoupled microservices operating in a closed-loop autonomous remediation lifecycle:

```
                  ┌────────────────────────────────────────────────────────┐
                  │                 PROMETHEUS / TELEMETRY                 │
                  └───────────────────────────┬────────────────────────────┘
                                              │ Alerts / Metrics
                                              ▼
┌───────────────────────────────┐     ┌────────────────────────────────────┐
│   TARGET APP 3: SHOPSTREAM    │────►│  PORT 8000: MODULE 4 GATEWAY API   │
│     (E-Commerce Storefront)   │     │  (/api/v1/alerts/ & /execution/)   │
│          Port: 8082           │     └─────────────┬──────────────────────┘
└───────────────▲───────────────┘                   │ Dispatches Alert
                │                                   ▼
                │                     ┌────────────────────────────────────┐
                │                     │  PORT 8002: MODULE 2 DIAGNOSTICS   │
                │                     │  (LangGraph + Vector RAG + Llama3) │
                │                     └─────────────┬──────────────────────┘
                │ Patches                           │ Callback with RCA & Fix
                │ Code                              ▼
┌───────────────┴───────────────┐     ┌────────────────────────────────────┐
│  PORT 8003: MODULE 3 ACTION   │◄────│   PORT 3000: REACT SRE DASHBOARD   │
│  (Remediation Patch Executor) │Approve│ (Incident Review & [⚡ Approve Fix])│
└───────────────────────────────┘     └────────────────────────────────────┘
```

### Complete Service Port Matrix

| Service | Port | Process / Entrypoint | Responsibility |
|---|:---:|---|---|
| **Module 4 Control Gateway** | `8000` | `uvicorn module_4_control_portal.api.main:app` | Central REST API gateway, active alert cache, SQLite audit trail, static portal hosting |
| **Module 2 AI Diagnostics** | `8002` | `uvicorn module_2_diagnostics.service:app` | Cognitive RCA engine, LangGraph state machine, ChromaDB / FAISS RAG, Llama 3 inference |
| **Module 3 Action Engine** | `8003` | `uvicorn module_3_action_engine.service:app` | Secure workspace patch execution, atomic file overwriter, AST validation |
| **Target App 3 Backend ("ShopStream")** | `8082` | `uvicorn target_app_3.main:app` | Production-grade E-Commerce API with 8 defensible engineering defects & SQLite persistence |
| **React SRE Command Center** | `3000` | `cd frontend_sre_dashboard && npm run dev` | Modern dark-mode SRE cockpit for real-time telemetry, 6-stage lifecycle, and 1-click approvals |
| **React ShopStream Storefront** | `3001` | `cd frontend_shopstream && npm run dev` | Luxury Apple/Stripe-tier e-commerce storefront with interactive crash triggers & SRE console |
| **Module 4 Streamlit (Legacy)** | `8501` | `streamlit run module_4_control_portal/dashboard/app.py` | Optional legacy Streamlit dashboard fallback |
| **Ollama Local LLM** | `11434` | `ollama serve` | Local GPU/CPU inference server hosting `llama3` |

---

## 🛒 Target App 3 Architecture & "Where is the HTML?"

### Why There Is No Separate Frontend Directory or `.html` File

In enterprise chaos engineering and live evaluator assessments, multi-tier target apps frequently suffer from frontend/backend synchronization issues (e.g., node_modules drift, Vite dev-server crashes, CORS misconfigurations, or broken bundler caches).

To eliminate brittle frontend dependencies while delivering an authentic, visually stunning user experience, **Target App 3 ("ShopStream") adopts a Single-File Production Sandbox Pattern**:

1. **Embedded Zero-Build Single-Page Application (SPA):**
   - The entire frontend DOM, reactive state management, cart calculation engine, and Tailwind CSS responsive interface are embedded directly as a pristine raw string constant (`STOREFRONT_HTML`) inside `target_app_3/main.py`.
   - When any browser navigates to `GET http://localhost:8082/`, FastAPI executes:
     ```python
     @app.get("/", response_class=HTMLResponse)
     async def storefront():
         return HTMLResponse(content=STOREFRONT_HTML)
     ```
2. **Real DOM & Genuine State (Not a Toy Simulation):**
   - Uses CDN-delivered **Tailwind CSS**, Google Fonts (`Inter`), and modern glassmorphic styling.
   - Maintains real client-side cart state, coupon application logic, dynamic order summary rendering with 18% GST calculation, and interactive modal overlays.
3. **Dual Path Compatibility:**
   - Standalone Root: `d:\HealOps\target_app_3\main.py`
   - Module Sandbox Alias: `d:\HealOps\module_3_action_engine\chaos_sandbox\target_app_3\main.py`
   - Both entrypoints reference the same underlying code and SQLite database (`shopstream.db`), guaranteeing that any CLI invocation or automated script works without path errors.
4. **Backend Persistence & Telemetry Integration:**
   - Every order placed is persisted into a local SQLite database (`shopstream.db`).
   - Every product request hits live in-memory catalog structures.
   - When an exception or anomaly occurs, `dispatch_healops_alert()` immediately dispatches structured payloads to `http://localhost:8000/api/v1/alerts/`.

---

## ⚙️ Prerequisites & Environment Setup

### System Prerequisites
- **OS:** Windows 10/11, macOS, or Linux
- **Python:** 3.10 to 3.13 (installed and added to PATH)
- **Ollama:** Installed with `llama3` pulled (`ollama pull llama3`)
- **Docker Desktop:** Running (optional for local mock testing, required for container log scraping)

### Workspace Initialization

```powershell
# 1. Clone or navigate to the HealOps root directory
cd D:\HealOps

# 2. Verify Python Virtual Environment
# If not already created:
python -m venv venv

# 3. Activate the virtual environment
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# Windows CMD:
.\venv\Scripts\activate.bat
# Linux/macOS:
source venv/bin/activate

# 4. Verify environment variables (.env file in D:\HealOps)
cat .env
```

Ensure `.env` contains:
```env
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=llama3
PROMETHEUS_URL=http://localhost:9090
DOCKER_SOCKET_PATH=npipe:////./pipe/docker_engine

MODULE_1_TELEMETRY_URL=http://localhost:8001
MODULE_2_DIAGNOSTICS_URL=http://localhost:8002/diagnose
MODULE_3_ACTION_ENGINE_URL=http://localhost:8003/api/v1/execute
MODULE_4_CONTROL_PORTAL_URL=http://localhost:8000/api/v1/alerts/
MODULE_4_DIAGNOSTICS_CALLBACK_URL=http://localhost:8000/api/v1/diagnostics/
LOG_LEVEL=INFO
```

---

## 🚀 Step-by-Step Multi-Terminal Startup Guide

To operate the autonomous healing loop, open **5 dedicated terminals** from `D:\HealOps` with the virtual environment activated:

```
┌────────────────────────────────────────────────────────────────────────┐
│  TERMINAL STARTUP SEQUENCE                                             │
│  Terminal 1: Module 4 Control Gateway API        (Port 8000)           │
│  Terminal 2: Module 3 Action Engine Executor     (Port 8003)           │
│  Terminal 3: Module 2 AI Diagnostics Service     (Port 8002)           │
│  Terminal 4: Module 4 Streamlit Dashboard        (Port 8501)           │
│  Terminal 5: Target App 3 Storefront             (Port 8082)           │
└────────────────────────────────────────────────────────────────────────┘
```

### Terminal 1: Module 4 Control Gateway (Port 8000)
> *Starts the central message broker, active alert cache, and execution dispatcher.*
```powershell
cd D:\HealOps
.\venv\Scripts\Activate.ps1
python -m uvicorn module_4_control_portal.api.main:app --host 0.0.0.0 --port 8000 --reload
```
*Health Probe:* `http://localhost:8000/health` (Expect: `{"status":"ONLINE","gateway_port":8000}`)

---

### Terminal 2: Module 3 Action Engine (Port 8003)
> *Starts the secure code patch execution service.*
```powershell
cd D:\HealOps
.\venv\Scripts\Activate.ps1
python -m uvicorn module_3_action_engine.service:app --host 0.0.0.0 --port 8003 --reload
```
*(Alternatively: `python -m uvicorn module_3_action_engine.executor.remediation_runner:app --host 0.0.0.0 --port 8003 --reload`)*  
*Health Probe:* `http://localhost:8003/health` (Expect: `{"status":"healthy","service":"module_3_action_engine"}`)

---

### Terminal 3: Module 2 Diagnostics Service (Port 8002)
> *Starts the LangGraph orchestrator, Vector RAG retriever, and Llama 3 connector.*  
> *(Ensure `ollama serve` is running in the background).*
```powershell
cd D:\HealOps
.\venv\Scripts\Activate.ps1
python -m uvicorn module_2_diagnostics.service:app --host 0.0.0.0 --port 8002 --reload
```
*Health Probe:* `http://localhost:8002/health` (Expect: `{"status":"healthy","service":"module_2_diagnostics"}`)

---

### Terminal 4: Streamlit SRE Dashboard (Port 8501)
> *Launches the interactive operations cockpit for alert monitoring and one-click patch approval.*
```powershell
cd D:\HealOps
.\venv\Scripts\Activate.ps1
streamlit run module_4_control_portal/dashboard/app.py --server.port 8501 --server.headless true
```
*Access UI:* Open your browser to `http://localhost:8501`

---

### Terminal 5: Target App 3 "ShopStream" Storefront (Port 8082)
> *Launches the target e-commerce storefront with live defects.*
```powershell
cd D:\HealOps
.\venv\Scripts\Activate.ps1
python -m uvicorn module_3_action_engine.chaos_sandbox.target_app_3.main:app --host 0.0.0.0 --port 8082 --reload
```
*(Alternatively: `python -m uvicorn target_app_3.main:app --host 0.0.0.0 --port 8082 --reload`)*  
*Access Storefront:* Open your browser to `http://localhost:8082`  
*Health Probe:* `http://localhost:8082/health`

---

### Unified Health Verification Script
To verify that all services are online simultaneously, run this PowerShell snippet:
```powershell
$endpoints = @(
    "http://localhost:8000/health",
    "http://localhost:8002/health",
    "http://localhost:8003/health",
    "http://localhost:8082/health"
)
foreach ($url in $endpoints) {
    try {
        $res = Invoke-RestMethod -Uri $url -TimeoutSec 3
        Write-Host "✅ $url is ONLINE ->" ($res | ConvertTo-Json -Compress) -ForegroundColor Green
    } catch {
        Write-Host "❌ $url is OFFLINE" -ForegroundColor Red
    }
}
```

---

## 🧪 Comprehensive Problem Simulation & Self-Healing Walkthrough

`target_app_3` contains three authentic, production-rooted software defects designed for live demonstration to SRE evaluators.

---

### Fault 1: Unhandled Discount Crash (`ZeroDivisionError`)

#### Root Cause Analysis
In `target_app_3/main.py` (around line 370), marketing registered flash promo codes (`SAVE100` and `ZEROFEES`) with `discount_factor = 0` (intended as "zero service fees"). The checkout calculation function computes an inverse fee scaling multiplier without a zero guard:
```python
# VULNERABLE LINE in calculate_discount():
discount_multiplier = coupon.get("discount_factor", 0)
fee_adjustment = cart_total / discount_multiplier  # 💥 ZeroDivisionError when factor is 0
```

#### Step 1: Trigger via Storefront UI or CLI
**Option A — Via the Live Storefront UI:**
1. Navigate to `http://localhost:8082`
2. Add any item (e.g., **Dell XPS 15** or **Bose QC45**) to your Cart.
3. Open the Cart drawer (click top-right **Cart** button).
4. Enter promo code `ZEROFEES` (or `SAVE100`) and click **Apply** or proceed to **Checkout →**.
5. Fill in the modal details and click **Place Order →**.

**Option B — Via Raw CLI Command:**
```powershell
# Direct checkout crash injection:
$body = @{
    customer_name  = "John Doe"
    email          = "john@example.com"
    cart_items     = @(@{ sku = "HP-BOSE-QC45"; quantity = 1; name = "Bose QC45"; price_inr = 24990 })
    coupon_code    = "ZEROFEES"
    payment_method = "CARD"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8082/api/orders/checkout" -Method Post -ContentType "application/json" -Body $body
```
*(Or invoke the dedicated chaos trigger: `Invoke-RestMethod -Uri "http://localhost:8082/cause-coupon-crash" -Method Post`)*

#### Step 2: What Happens On-Screen
- **Storefront UI:** The checkout modal turns red, rendering an authentic `500 Internal Server Error` message:  
  *"Payment Processing Failed: A ZeroDivisionError occurred while computing the discount for coupon 'ZEROFEES'..."*
- **Terminal 5 (Storefront):** Outputs the full Python traceback:
  ```
  ZeroDivisionError: division by zero in calculate_discount() at line 372
  [HealOps Alert] COUPON_ZERODIV_CRASH dispatched -> HTTP 200
  ```

#### Step 3: What Happens Under the Hood
1. `target_app_3` catches the exception and calls `dispatch_healops_alert()`, sending a structured JSON payload to Module 4 Gateway (`http://localhost:8000/api/v1/alerts/`).
2. Module 4 caches the alert and dispatches it to Module 2 AI Diagnostics (`http://localhost:8002/diagnose`).
3. Module 2 initializes its **LangGraph pipeline**:
   - Node 1: Vector RAG query for matching SRE runbooks.
   - Node 2: Fast-Path evaluator (misses on cold incident).
   - Node 3: **Llama 3** performs root-cause analysis, identifying the unguarded division by zero.
   - Node 4: Generates a surgical Python patch adding `if discount_multiplier == 0: return 0.0`.
4. Module 2 sends the diagnostic report and proposed code fix back to Module 4.

#### Step 4: Human-in-the-Loop (HITL) Approval
1. Open the **Streamlit Operations Portal** at `http://localhost:8501`.
2. Observe the active incident card: `COUPON_ZERODIV_CRASH` marked as **CRITICAL**.
3. Review the **AI Diagnostic Report**:
   - Confidence: `0.95+`
   - Root Cause: Division by zero on `discount_factor == 0`.
   - Proposed Patch Diff: Inserts zero check before division.
4. Click the button: **`[⚡ Approve Fix]`**.

#### Step 5: Autonomous Patch Execution & Verification
1. Module 4 invokes Module 3 Action Engine (`POST http://localhost:8003/api/v1/execute`).
2. Module 3 validates that the path is within `D:\HealOps`, updates `target_app_3/main.py`, and records an audit record in SQLite (`audit.db`).
3. In **Terminal 5**, observe Uvicorn detect the file modification and reload instantly:
   ```
   INFO:     WARNING:  StatReload detected changes in 'target_app_3/main.py'. Reloading...
   INFO:     Application startup complete.
   ```
4. **Verification:** Refresh `http://localhost:8082`, re-apply coupon `ZEROFEES`, and complete checkout. The order completes with `201 Created` and displays **Order Confirmed! 🎉**.

---

### Fault 2: Unbounded Analytics Memory Leak (`HIGH_MEMORY_USAGE`)

#### Root Cause Analysis
In `target_app_3/main.py` (around line 460), every incoming request to `GET /api/products` invokes `log_product_view()`, which appends client headers, timestamps, and catalog snapshots into a global list `PRODUCT_VIEW_LOG`:
```python
# VULNERABLE LINE in log_product_view():
PRODUCT_VIEW_LOG.append({
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "catalog_snapshot": [...],  # ~4KB per entry, never evicted
})
```
Without eviction, a traffic spike quickly drives memory consumption into critical territory.

#### Step 1: Trigger via Chaos Endpoint
Execute the memory inflation command via PowerShell:
```powershell
Invoke-RestMethod -Uri "http://localhost:8082/cause-memory-leak?cycles=1000" -Method Post
```

#### Step 2: What Happens Under the Hood
1. `PRODUCT_VIEW_LOG` expands by 1,000 deep-copied snapshot objects.
2. The endpoint detects that buffer allocation has crossed threshold guidelines and dispatches a `SESSION_LEAK_HIGH_MEMORY` alert to Port 8000.
3. Module 2 analyzes the memory growth and isolates the unbounded append in `log_product_view`.
4. Llama 3 generates an AST-compliant patch refactoring `PRODUCT_VIEW_LOG` into a fixed-size ring buffer (`collections.deque(maxlen=1000)`).
5. SRE reviews the diagnosis in Streamlit (`http://localhost:8501`) and clicks **`[⚡ Approve Fix]`**.
6. Module 3 patches the code; Uvicorn reloads. Inspect `http://localhost:8082/api/diagnostics/memory-leak` to verify memory stabilization.

---

### Fault 3: Blocking CPU Event-Loop Starvation (`HIGH_CPU_LOAD`)

#### Root Cause Analysis
In `target_app_3/main.py` (around line 1505), `unindexed_search()` handles wildcard product queries by executing quadratic nested loops synchronously inside the async event loop:
```python
# VULNERABLE PATTERN in unindexed_search():
iterations = 3_000_000 if len(q) >= 2 else 500_000
for i in range(iterations):
    accum += (i ^ 0x55) & 0xFF  # Blocks the entire FastAPI single-threaded event loop
```
This blocks all concurrent requests (such as `/health` probes), breaching SLAs.

#### Step 1: Trigger via Search Query or Chaos Endpoint
```powershell
# Trigger unindexed wildcard search:
Invoke-RestMethod -Uri "http://localhost:8082/api/products/search?q=.*" -Method Get

# Or trigger via direct chaos endpoint:
Invoke-RestMethod -Uri "http://localhost:8082/cause-cpu-starvation" -Method Post
```

#### Step 2: What Happens Under the Hood
1. Event-loop execution latency spikes past the 50ms SLA threshold.
2. `target_app_3` dispatches a `HIGH_CPU_LOAD` alert to Module 4 (`http://localhost:8000/api/v1/alerts/`).
3. Module 2's LangGraph pipeline detects the synchronous CPU block and proposes offloading the search computation to a worker pool or refactoring to a pre-indexed dictionary filter.
4. SRE clicks **`[⚡ Approve Fix]`** in the dashboard.
5. Action Engine applies the patch, restoring sub-millisecond query performance.

---

## ⚡ RAG Fast-Path Verification Instructions

A core innovation of HealOps is its **Dual-Stage Cognitive Architecture**:
- **Cold Incident:** Involves full multi-step LangGraph reasoning and local Llama 3 generation (~8–12 seconds).
- **Recurring Incident:** Triggered through **RAG Fast-Path**, retrieving the verified solution from the vector index in **sub-second time (~200ms)**.

### RAG Fast-Path Verification Protocol

```
Cold Incident (First Occurrence)
Alert ──► Vector RAG (Miss) ──► Llama 3 Inference (~8-10s) ──► SRE Approves ──► Patch Applied ──► Index to Vector DB
                                                                                                        │
Repeat Incident (Second Occurrence)                                                                     │
Alert ──► Vector RAG (Hit) ────► ⚡ [RAG FAST-PATH HIT] ───────► Immediate Fix (~200ms) ◄───────────────┘
```

#### Step 1: Execute the Cold Incident
1. Trigger the coupon crash for the first time:
   ```powershell
   Invoke-RestMethod -Uri "http://localhost:8082/cause-coupon-crash" -Method Post
   ```
2. Monitor **Terminal 3 (Module 2 Diagnostics)**. Observe the cold diagnosis logs:
   ```
   INFO:     Executing Llama 3 inference for alert: COUPON_ZERODIV_CRASH
   INFO:     Llama 3 Diagnostic node completed. Confidence: 0.95.
   ```
   *Execution Time:* ~8,000ms – 12,000ms.
3. In Streamlit (`http://localhost:8501`), click **`[⚡ Approve Fix]`**.
4. Module 4 approves the fix and invokes `VectorStoreManager.index_successful_remediation()`, storing the incident signature, logs, and verified patch into the vector store.

#### Step 2: Trigger the Repeat Incident
Re-inject the exact same alert to demonstrate fast-path caching:
```powershell
Invoke-RestMethod -Uri "http://localhost:8082/cause-coupon-crash" -Method Post
```

#### Step 3: Verify the Fast-Path Hit in Logs
Check **Terminal 3 (Module 2 Diagnostics)**. You will see:
```
INFO:     [rag] Querying similar incidents for alert: COUPON_ZERODIV_CRASH
INFO:     ⚡ [RAG FAST-PATH HIT] Verified resolution pattern matched for COUPON_ZERODIV_CRASH.
INFO:     ⚡ RAG Fast-Path triggered: Match found in Knowledge Base. Bypassing Llama 3 generation.
INFO:     Diagnosis completed in 184.2 ms. Confidence: 0.99.
```

#### Performance Comparison

| Metric | Cold Path (LLM Generation) | Fast Path (RAG Vector Cache) |
|---|:---:|:---:|
| **Processing Engine** | Llama 3 via LangGraph | ChromaDB / FAISS Semantic Cache |
| **Response Latency** | `8,500 ms - 12,000 ms` | `150 ms - 250 ms` (Sub-Second) |
| **Confidence Score** | `0.85 - 0.95` | `0.99` (Deterministic Verified) |
| **LLM Compute Cost** | High (GPU/CPU Bound) | Zero (Bypassed) |

---

## 📡 API Endpoints Reference

### Module 4 Control Gateway (`http://localhost:8000`)
- `GET /health` — Service health probe and gateway status.
- `POST /api/v1/alerts/` — Ingests incoming alerts from telemetry or target apps.
- `GET /api/v1/alerts/` — Returns all active cached alerts with diagnostic results.
- `DELETE /api/v1/alerts/{alert_id}` — Dismisses an alert from active memory.
- `POST /api/v1/diagnostics/` — Callback endpoint for Module 2 to deliver diagnostic reports.
- `POST /api/v1/execution/approve?diagnosis_id={id}` — HITL approval endpoint triggering Module 3 execution.
- `GET /api/v1/execution/history` — Returns SQLite remediation audit trail.
- `GET /dashboard/` — Serves static HTML/JS dashboard alternative.

### Module 2 AI Diagnostics (`http://localhost:8002`)
- `GET /health` — Health status of diagnostic service.
- `POST /diagnose` — Accepts `AlertPayload`, runs LangGraph state machine, returns `DiagnosticResult`.

### Module 3 Action Engine (`http://localhost:8003`)
- `GET /health` — Health status of patch executor.
- `POST /api/v1/execute` — Receives `ExecutionPayload`, validates path security, patches code.

### Target App 3 "ShopStream" (`http://localhost:8082`)
- `GET /` — Serves embedded Tailwind CSS e-commerce storefront.
- `GET /health` — Health probe, catalog status, and active fault list.
- `GET /api/products` — Product catalog (12 items across 4 categories).
- `GET /api/coupon/validate?code={code}&cart_total={total}` — Validates coupon codes (exposes Fault 1).
- `POST /api/orders/checkout` — Executes checkout (exposes Fault 1 and Fault 2).
- `GET /api/orders` — Lists confirmed orders from SQLite.
- `GET /api/inventory` — Live SKU inventory levels.
- `GET /api/products/search?q={query}` — Search endpoint (exposes Fault 3).
- `POST /cause-coupon-crash` — Explicit trigger for Fault 1 (`COUPON_ZERODIV_CRASH`).
- `POST /cause-memory-leak?cycles=1000` — Explicit trigger for Fault 2 (`SESSION_LEAK_HIGH_MEMORY`).
- `POST /cause-cpu-starvation` — Explicit trigger for Fault 3 (`HIGH_CPU_LOAD`).

---

## 🛠️ SRE Operational Troubleshooting Runbook

### 1. `ModuleNotFoundError: No module named 'common'`
- **Cause:** Running uvicorn from inside a subdirectory rather than the workspace root.
- **Fix:** Always execute commands from `D:\HealOps`:
  ```powershell
  cd D:\HealOps
  .\venv\Scripts\Activate.ps1
  python -m uvicorn module_4_control_portal.api.main:app ...
  ```

### 2. Port Already in Use (`Errno 10048` / `EADDRINUSE`)
- **Cause:** An orphaned Python or Uvicorn process is occupying one of the ports.
- **Fix:** Identify and terminate the blocking PID:
  ```powershell
  # Find PID for port 8082 (example):
  netstat -ano | findstr :8082
  # Terminate process:
  taskkill /PID <PID> /F
  ```

### 3. Ollama Connection Refused (`http://localhost:11434`)
- **Cause:** Ollama service is stopped or model is not pulled.
- **Fix:**
  ```powershell
  ollama serve
  ollama list
  ollama pull llama3
  ```

### 4. Vector Store Corrupted or Needs Reset
- **Cause:** Inconsistent embeddings or invalid schema in local vector directory.
- **Fix:** Remove the Chroma data folder and reboot Module 2:
  ```powershell
  Remove-Item -Recurse -Force D:\HealOps\module_2_diagnostics\data\chroma_db
  # Restart Module 2 in Terminal 3
  ```

### 5. Target App 3 Reset to Original Defective State
- **Cause:** After successful patching, you wish to reset `target_app_3/main.py` back to its initial faulty state for a fresh demonstration.
- **Fix:** Restore the original buggy calculation line:
  ```python
  # In target_app_3/main.py, ensure line 372 is:
  discount_multiplier = coupon.get("discount_factor", 0)
  fee_adjustment = cart_total / discount_multiplier
  ```
  Or pull the original version from git:
  ```powershell
  git checkout target_app_3/main.py
  ```

---

*HealOps Autonomous DevOps Framework — Built for High-Reliability Enterprise Distributed Systems.*
