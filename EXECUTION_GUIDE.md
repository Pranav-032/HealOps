# ⚡ HealOps Execution Guide — The 10 Production Failure Archetypes

> **Complete Terminal-by-Terminal Execution, Chaos Triggering, & Visual Problem Identification Guide for HealOps & Target App 3 ("ShopStream")**

---

## ⚡ Quick Start: 1-Click Multi-Service Launcher (Recommended)

To start all 6 HealOps services in **separate visible desktop windows**:
```powershell
# From d:\HealOps:
.\start_all_windows.ps1
# or
python start_all_windows.py
```
* **Window 1:** `🛡️ Gateway (:8000)`
* **Window 2:** `🧠 Diagnostics (:8002)`
* **Window 3:** `⚡ Action Engine (:8003)`
* **Window 4:** `🛒 Storefront Backend (:8082)`
* **Window 5:** `📊 React SRE Command Center (:3000)`
* **Window 6:** `🛍️ React ShopStream Storefront (:3001)`

To **STOP** all services at once:
```powershell
.\stop_all.ps1
# or
python stop_all.py
```

---

## 📑 Contents

1. [Prerequisites & Port Verification](#1-prerequisites--port-verification)
2. [Step-by-Step Terminal Startup (Terminals 1 to 5)](#2-step-by-step-terminal-startup)
3. [One-Click Cluster Health Verification](#3-one-click-cluster-health-verification)
4. [Interactive Storefront UI Chaos Panel (⚡ Floating Button)](#4-interactive-storefront-ui-chaos-panel)
5. [The 10 Production Failure Archetypes: Full Visual & Code Breakdown](#5-the-10-production-failure-archetypes)
   - [Archetype #1: Unbounded Global Memory Leak (OOM)](#archetype-1-unbounded-global-memory-leak-oom)
   - [Archetype #2: Blocking CPU Loops in Async Endpoints](#archetype-2-blocking-cpu-loops-in-async-endpoints)
   - [Archetype #3: Unhandled Math & Zero Division Crashes](#archetype-3-unhandled-math--zero-division-crashes)
   - [Archetype #4: Schema Mismatches & Missing Dictionary Keys](#archetype-4-schema-mismatches--missing-dictionary-keys)
   - [Archetype #5: Database Connection Pool Starvation](#archetype-5-database-connection-pool-starvation)
   - [Archetype #6: Missing Environment Variables on Startup](#archetype-6-missing-environment-variables-on-startup)
   - [Archetype #7: Cascading Third-Party API Outages](#archetype-7-cascading-third-party-api-outages)
   - [Archetype #8: Database Transaction Deadlocks](#archetype-8-database-transaction-deadlocks)
   - [Archetype #9: Regular Expression Denial of Service (ReDoS)](#archetype-9-regular-expression-denial-of-service-redos)
   - [Archetype #10: The N+1 Query Cascade](#archetype-10-the-n1-query-cascade)
6. [Sub-Second RAG Fast-Path Verification Test](#6-sub-second-rag-fast-path-verification-test)
7. [Resetting Target App 3 for Repeated Demos](#7-resetting-target-app-3-for-repeated-demos)

---

## 1. Prerequisites & Port Verification

> ⚠️ **Note on `[WinError 10013]`**: If you see `[WinError 10013] An attempt was made to access a socket in a way forbidden by its access permissions`, it means the port (8000, 8002, 8003, or 8082) is currently in use by an existing background process. All background tasks have been stopped so your ports are free.

Verify your environment before starting:

```powershell
# In PowerShell:
cd D:\HealOps
python --version
ollama list
```

---

## 2. Step-by-Step Terminal Startup

Open **5 separate PowerShell windows** and run each command in its own terminal:

---

### 🖥️ Terminal 1 — Module 4 Control Gateway (Port 8000)
> *Role: Central API gateway, alert broker, SQLite audit log, and static portal server.*

```powershell
cd D:\HealOps
.\venv\Scripts\Activate.ps1
python -m uvicorn module_4_control_portal.api.main:app --host 0.0.0.0 --port 8000 --reload
```
- **Live Endpoint:** `http://localhost:8000/health`

---

### 🖥️ Terminal 2 — Module 3 Action Engine (Port 8003)
> *Role: Secure code patcher that updates target application source files upon human approval.*

```powershell
cd D:\HealOps
.\venv\Scripts\Activate.ps1
python -m uvicorn module_3_action_engine.service:app --host 0.0.0.0 --port 8003 --reload
```
- **Live Endpoint:** `http://localhost:8003/health`

---

### 🖥️ Terminal 3 — Module 2 AI Diagnostics (Port 8002)
> *Role: Cognitive AI engine running LangGraph, Vector RAG (ChromaDB), and local Llama 3.*

```powershell
cd D:\HealOps
.\venv\Scripts\Activate.ps1
python -m uvicorn module_2_diagnostics.service:app --host 0.0.0.0 --port 8002 --reload
```
- **Live Endpoint:** `http://localhost:8002/health`

---

### 🖥️ Terminal 4 — React SRE Command Center (Port 3000)
> *Role: High-tech SRE Cockpit where alerts arrive, root cause is presented, and fixes are approved.*

```powershell
cd D:\HealOps\frontend_sre_dashboard
npm run dev
```
- **Live React SRE Dashboard:** Open `http://localhost:3000`
- *(Optional legacy fallback: `streamlit run module_4_control_portal/dashboard/app.py --server.port 8501`)*

---

### 🖥️ Terminal 5 — Target App 3 Backend API ("ShopStream", Port 8082)
> *Role: Python FastAPI Backend with real database interactions, SQLite persistence, and embedded defects.*

```powershell
cd D:\HealOps
.\venv\Scripts\Activate.ps1
python -m uvicorn target_app_3.main:app --host 0.0.0.0 --port 8082 --reload
```
- **Live API Endpoint:** `http://localhost:8082/health`

---

### 🖥️ Terminal 6 — React ShopStream Storefront (Port 3001)
> *Role: Luxury Apple/Stripe-tier consumer electronics e-commerce site with interactive fault triggers.*

```powershell
cd D:\HealOps\frontend_shopstream
npm run dev
```
- **Live Storefront UI:** Open `http://localhost:3001`

---

## 3. One-Click Cluster Health Verification

In a PowerShell terminal, verify that all services are online:

```powershell
@("http://localhost:8000/health",
  "http://localhost:8002/health",
  "http://localhost:8003/health",
  "http://localhost:8082/health") | ForEach-Object {
    try {
        $r = Invoke-RestMethod -Uri $_ -TimeoutSec 3
        Write-Host "✅ [ONLINE] $_ ->" ($r | ConvertTo-Json -Compress) -ForegroundColor Green
    } catch {
        Write-Host "❌ [OFFLINE] $_" -ForegroundColor Red
    }
}
```

---

## 4. Interactive Storefront UI Chaos Panel

When you open **`http://localhost:3001`** (or backend fallback `http://localhost:8082`), you will see the top **SRE Chaos Engineering Console Bar** and interactive crash triggers.

1. Use the top SRE bar or interactive product cards to trigger failures.
2. The UI will immediately display a response crash banner, dispatch the alert to HealOps, and link you directly to the **SRE Dashboard (`http://localhost:3000`)** to inspect the root cause and click **`[⚡ Approve Fix]`**.

---

## 5. The 10 Production Failure Archetypes

---

### Archetype #1: Unbounded Global Memory Leak (OOM)
- **Failure Category:** Resource Exhaustion
- **What Causes It:** `log_product_view()` appends catalog snapshots to a global list `PRODUCT_VIEW_LOG` on every catalog request without any eviction mechanism or bounded capacity.
- **Vulnerable Code (`target_app_3/main.py`):**
  ```python
  PRODUCT_VIEW_LOG.append({
      "timestamp": datetime.now(timezone.utc).isoformat(),
      ...
  })
  ```
- **Trigger via UI:** In React Storefront (or Chaos Panel), click **Trigger ② Memory Leak**
- **Trigger via PowerShell:**
  ```powershell
  Invoke-RestMethod -Uri "http://localhost:8082/cause-memory-leak" -Method Post
  ```
- **🔴 Before Fix UI:**
  - Diagnostic endpoint `http://localhost:8082/api/diagnostics/memory-leak` shows `view_log_entries` climbing indefinitely without garbage collection.
  - SRE Dashboard at `http://localhost:3000` receives `SESSION_LEAK_HIGH_MEMORY` alert with memory footprint warning.
- **🟢 After Fix UI:**
  - In React SRE Dashboard (`:3000`), click **`[⚡ Approve Fix]`**.
  - Action Engine inserts a bounded ring buffer eviction:
    ```python
    # AUTO-FIXED BY HEALOPS: Bounded eviction ring buffer (Archetype #1)
    if len(PRODUCT_VIEW_LOG) > 500:
        PRODUCT_VIEW_LOG.pop(0)
    PRODUCT_VIEW_LOG.append({
    ```
  - `http://localhost:8082/api/diagnostics/memory-leak` now caps the list size at 500 items, stabilizing RAM usage.

---

### Archetype #2: Blocking CPU Loops in Async Endpoints
- **Failure Category:** Concurrency & Event Loop
- **What Causes It:** `unindexed_search()` runs a synchronous 3,000,000 iteration quadratic loop inside an `async def` endpoint. Because Python's asyncio runs single-threaded, this freezes the event loop and starves all incoming requests.
- **Vulnerable Code (`target_app_3/main.py`):**
  ```python
  iterations = 3_000_000 if len(q) >= 2 else 500_000
  for i in range(iterations):
      accum += (i ^ 0x55) & 0xFF
  ```
- **Trigger via UI:** In Storefront Chaos Panel, click **Trigger ③ HIGH_CPU_LOAD**
- **Trigger via PowerShell:**
  ```powershell
  Invoke-RestMethod -Uri "http://localhost:8082/cause-cpu-starvation" -Method Post
  ```
- **🔴 Before Fix UI:**
  - Storefront search freezes for ~150–300ms; concurrent requests to `/health` or product clicks stall.
  - SRE Dashboard receives `HIGH_CPU_LOAD` incident reporting latency SLA breach (`> 50ms`).
- **🟢 After Fix UI:**
  - In Streamlit, click **`[⚡ Approve Fix]`**.
  - Action Engine caps non-blocking iteration:
    ```python
    # AUTO-FIXED BY HEALOPS: Capped non-blocking iteration (Archetype #2)
    iterations = 5_000  # bounded to prevent event-loop starvation
    ```
  - Storefront searches now respond in `< 2ms` with zero event loop lag.

---

### Archetype #3: Unhandled Math & Zero Division Crashes
- **Failure Category:** Runtime Logic
- **What Causes It:** `calculate_discount()` divides the `cart_total` by `discount_multiplier`. For promotional flash codes (`ZEROFEES`, `SAVE100`), `discount_factor` is 0. Python raises `ZeroDivisionError` and drops the user's connection with HTTP 500.
- **Vulnerable Code (`target_app_3/main.py`):**
  ```python
  fee_adjustment = cart_total / discount_multiplier
  ```
- **Trigger via UI:** Add item to cart -> apply promo `ZEROFEES` -> Checkout (or click **Trigger ① COUPON_ZERODIV** in Chaos Panel)
- **Trigger via PowerShell:**
  ```powershell
  Invoke-RestMethod -Uri "http://localhost:8082/cause-coupon-crash" -Method Post
  ```
- **🔴 Before Fix UI:**
  - Checkout modal stops and displays a prominent **red error banner**:
    > 💥 **HTTP 500 Server Crash: ZeroDivisionError in calculate_discount()**
    > *HealOps incident alert dispatched to SRE Control Portal.*
  - The order is blocked from completing.
- **🟢 After Fix UI:**
  - In Streamlit, click **`[⚡ Approve Fix]`**.
  - Action Engine inserts the zero-division guard:
    ```python
    # AUTO-FIXED BY HEALOPS: Guard against ZeroDivisionError (Archetype #3)
    if discount_multiplier == 0:
        return 0.0
    fee_adjustment = cart_total / discount_multiplier
    ```
  - Back on the storefront, click **Place Order** again: the red error disappears and a green **🎉 Order Confirmed (Order ID: SS-xxxxxx)** modal appears!

---

### Archetype #4: Schema Mismatches & Missing Dictionary Keys
- **Failure Category:** Data Contract
- **What Causes It:** `process_payment_details()` directly indexes nested dictionaries `payment_data['payment_details']['token']`. If an older client or malformed payload omits `payment_details`, the server crashes with `KeyError`.
- **Vulnerable Code (`target_app_3/main.py`):**
  ```python
  token = payment_data['payment_details']['token']
  ```
- **Trigger via UI:** In Storefront Chaos Panel, click **Trigger ④ KEYERROR_SCHEMA**
- **Trigger via PowerShell:**
  ```powershell
  Invoke-RestMethod -Uri "http://localhost:8082/cause-fault-4" -Method Post
  ```
- **🔴 Before Fix UI:**
  - Chaos Panel shows: `🚫 HTTP 500 — KeyError: 'payment_details' missing in request payload`.
  - SRE Dashboard shows `KEYERROR_SCHEMA_CRASH` card with 100% error rate.
- **🟢 After Fix UI:**
  - In Streamlit, click **`[⚡ Approve Fix]`**.
  - Action Engine applies defensive chained `.get()`:
    ```python
    # AUTO-FIXED BY HEALOPS: Defensive dictionary .get() access (Archetype #4)
    token = payment_data.get('payment_details', {}).get('token', 'FALLBACK_TOKEN_DEFENSIVE')
    ```
  - Payment endpoints handle partial payloads gracefully without throwing 500 errors.

---

### Archetype #5: Database Connection Pool Starvation
- **Failure Category:** Database Stability
- **What Causes It:** `fetch_order_analytics_leaky()` opens a raw `sqlite3.connect()` connection without using a context manager (`with` block) or `conn.close()`. Zombie connections leak OS file descriptors and lock the SQLite database.
- **Vulnerable Code (`target_app_3/main.py`):**
  ```python
  conn = sqlite3.connect(DB_PATH)  # Never closed!
  ```
- **Trigger via UI:** In Storefront Chaos Panel, click **Trigger ⑤ DB_CONN_LEAK**
- **Trigger via PowerShell:**
  ```powershell
  Invoke-RestMethod -Uri "http://localhost:8082/cause-fault-5" -Method Post
  ```
- **🔴 Before Fix UI:**
  - Chaos Panel alerts: `⚠️ DB_CONN_LEAK: sqlite3 connection was never closed`.
  - SRE Dashboard flags active connection leak.
- **🟢 After Fix UI:**
  - In Streamlit, click **`[⚡ Approve Fix]`**.
  - Action Engine wraps the connection in a safe context manager:
    ```python
    # AUTO-FIXED BY HEALOPS: Wrapped in safe context manager (Archetype #5)
    with sqlite3.connect(DB_PATH) as conn:
    ```
  - All DB connections are guaranteed closed immediately upon function return.

---

### Archetype #6: Missing Environment Variables on Startup
- **Failure Category:** Environment & Configuration
- **What Causes It:** `read_payment_secret()` uses `os.environ['PAYMENT_SECRET_KEY']`. When unconfigured, it raises an unhandled `KeyError` causing `CrashLoopBackOff` on container boot.
- **Vulnerable Code (`target_app_3/main.py`):**
  ```python
  secret = os.environ['PAYMENT_SECRET_KEY']
  ```
- **Trigger via UI:** In Storefront Chaos Panel, click **Trigger ⑥ ENV_VAR_CRASH**
- **Trigger via PowerShell:**
  ```powershell
  Invoke-RestMethod -Uri "http://localhost:8082/cause-fault-6" -Method Post
  ```
- **🔴 Before Fix UI:**
  - Chaos Panel displays `🚫 HTTP 500 — KeyError: 'PAYMENT_SECRET_KEY'`.
  - SRE Dashboard alerts on potential `CrashLoopBackOff` container exit.
- **🟢 After Fix UI:**
  - In Streamlit, click **`[⚡ Approve Fix]`**.
  - Action Engine replaces with safe `.getenv()` fallback:
    ```python
    # AUTO-FIXED BY HEALOPS: Safe os.getenv() with fallback secret (Archetype #6)
    secret = os.getenv('PAYMENT_SECRET_KEY', 'sandbox_default_secret_key')
    ```
  - App starts cleanly even in unconfigured dev/staging environments.

---

### Archetype #7: Cascading Third-Party API Outages
- **Failure Category:** Upstream Dependency
- **What Causes It:** `verify_with_payment_gateway()` calls `requests.get()` without specifying a `timeout=` argument. If the partner gateway is slow or down, all worker threads hang indefinitely, cascading into cluster-wide starvation.
- **Vulnerable Code (`target_app_3/main.py`):**
  ```python
  resp = requests.get(gateway_url)  # No timeout argument!
  ```
- **Trigger via UI:** In Storefront Chaos Panel, click **Trigger ⑦ API_TIMEOUT**
- **Trigger via PowerShell:**
  ```powershell
  Invoke-RestMethod -Uri "http://localhost:8082/cause-fault-7" -Method Post
  ```
- **🔴 Before Fix UI:**
  - Storefront requests hang waiting for 30s upstream response; thread slots saturate.
  - SRE Dashboard generates `API_TIMEOUT_CASCADE` alert.
- **🟢 After Fix UI:**
  - In Streamlit, click **`[⚡ Approve Fix]`**.
  - Action Engine adds timeout & circuit breaker fallback:
    ```python
    # AUTO-FIXED BY HEALOPS: Added explicit HTTP request timeout (Archetype #7)
    try:
        resp = requests.get(gateway_url, timeout=3.0)
    except requests.exceptions.RequestException:
        return {'status': 'timeout_handled_circuit_open', 'response': 504}
    ```
  - Hangs are capped at 3 seconds, keeping worker threads responsive.

---

### Archetype #8: Database Transaction Deadlocks
- **Failure Category:** Database Concurrency
- **What Causes It:** `atomic_bundle_decrement()` executes simultaneous row updates without standardised lock order or retry decorators. Two concurrent transactions updating SKUs in reverse order block each other permanently.
- **Vulnerable Code (`target_app_3/main.py`):**
  ```python
  conn.execute(
      "INSERT INTO inventory_log (sku, qty_delta, order_id, logged_at) VALUES (?,?,?,?)",
      (sku_a, -qty, ...)
  )
  ```
- **Trigger via UI:** In Storefront Chaos Panel, click **Trigger ⑧ DB_DEADLOCK**
- **Trigger via PowerShell:**
  ```powershell
  Invoke-RestMethod -Uri "http://localhost:8082/cause-fault-8" -Method Post
  ```
- **🔴 Before Fix UI:**
  - Concurrent checkout operations risk database lock timeout errors (`OperationalError: database is locked`).
  - SRE Dashboard flags deadlock risk.
- **🟢 After Fix UI:**
  - In Streamlit, click **`[⚡ Approve Fix]`**.
  - Action Engine enforces canonical alphabetical lock ordering:
    ```python
    # AUTO-FIXED BY HEALOPS: Canonical lock order (Archetype #8)
    sku_1, sku_2 = min(sku_a, sku_b), max(sku_a, sku_b)
    ```
  - Lock cycles are mathematically eliminated across concurrent threads.

---

### Archetype #9: Regular Expression Denial of Service (ReDoS)
- **Failure Category:** Security & Regex
- **What Causes It:** `validate_promo_input()` compiles the regex `r'^([a-zA-Z0-9]+)+$'`. Nested quantifiers `(group+)+` trigger catastrophic exponential backtracking on crafted strings ending in non-alphanumeric characters, pinning CPU cores at 100%.
- **Vulnerable Code (`target_app_3/main.py`):**
  ```python
  pattern = _re.compile(r'^([a-zA-Z0-9]+)+$')
  ```
- **Trigger via UI:** In Storefront Chaos Panel, click **Trigger ⑨ REDOS_CPU_SPIKE**
- **Trigger via PowerShell:**
  ```powershell
  Invoke-RestMethod -Uri "http://localhost:8082/cause-fault-9" -Method Post
  ```
- **🔴 Before Fix UI:**
  - Promo code validation locks CPU core spinning exponentially on invalid strings.
  - SRE Dashboard receives `REDOS_CPU_SPIKE` incident.
- **🟢 After Fix UI:**
  - In Streamlit, click **`[⚡ Approve Fix]`**.
  - Action Engine replaces pattern with linear non-backtracking regex:
    ```python
    # AUTO-FIXED BY HEALOPS: Non-backtracking linear regex pattern (Archetype #9)
    pattern = _re.compile(r'^[a-zA-Z0-9]+$')
    ```
  - Evaluation executes in $O(N)$ linear time regardless of payload structure.

---

### Archetype #10: The N+1 Query Cascade
- **Failure Category:** Database Performance
- **What Causes It:** `get_orders_with_lifetime_value()` fetches N orders and then iterates over each row executing a separate `SELECT SUM(total_inr)` query inside the loop. For 1,000 orders, this executes 1,001 database queries instead of 1 bulk `GROUP BY` query.
- **Vulnerable Code (`target_app_3/main.py`):**
  ```python
  for order in orders:
      user_total = conn.execute(
          "SELECT SUM(total_inr) FROM orders WHERE email=?", (order[2],)
      ).fetchone()[0]
  ```
- **Trigger via UI:** In Storefront Chaos Panel, click **Trigger ⑩ N_PLUS_1_QUERY**
- **Trigger via PowerShell:**
  ```powershell
  Invoke-RestMethod -Uri "http://localhost:8082/cause-fault-10" -Method Post
  ```
- **🔴 Before Fix UI:**
  - Order analytics latency scales linearly with database row count (N+1 database roundtrips).
  - SRE Dashboard generates `N_PLUS_1_QUERY` performance warning.
- **🟢 After Fix UI:**
  - In Streamlit, click **`[⚡ Approve Fix]`**.
  - Action Engine replaces the loop with a single bulk SQL `GROUP BY` map:
    ```python
    # AUTO-FIXED BY HEALOPS: Single bulk GROUP BY SQL query (Archetype #10)
    totals_map = dict(conn.execute("SELECT email, SUM(total_inr) FROM orders GROUP BY email").fetchall())
    for order in orders:
        user_total = totals_map.get(order[2], 0.0)
    ```
  - Reduces SQL execution from $N+1$ queries down to exactly 1 query!

---

## 6. Sub-Second RAG Fast-Path Verification Test

Demonstrate HealOps' sub-second learning capability:

```
First Fault Injection ────► Llama 3 Cognitive Diagnosis ──► SRE Approves ──► Vector Index Updated
                                                                                │
Repeat Fault Injection ───► ⚡ [RAG FAST-PATH HIT] ───────► Instant Fix (~200ms) ◄─┘
```

1. **First (Cold) Run:**
   ```powershell
   Invoke-RestMethod -Uri "http://localhost:8082/cause-coupon-crash" -Method Post
   ```
   - Llama 3 diagnoses in **~8–10s**. Click **`[⚡ Approve Fix]`** in Streamlit.
   - Verified solution is indexed in ChromaDB / SQLite.

2. **Second (Warm) Run:**
   ```powershell
   Invoke-RestMethod -Uri "http://localhost:8082/cause-coupon-crash" -Method Post
   ```
   - Terminal 3 logs: `⚡ [RAG FAST-PATH HIT] Verified resolution pattern matched.`
   - Diagnosis completes in **< 200ms** without re-querying the LLM!

---

## 7. Resetting Target App 3 for Repeated Demos

After demonstrating a live patch, reset `target_app_3/main.py` back to its initial faulty state:

```powershell
git checkout target_app_3/main.py
```
*(Or clear audit history in Gateway)*
```powershell
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/alerts/clear" -Method Post
```

---

*HealOps Execution Runbook — Production SRE Reference*

