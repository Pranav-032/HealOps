# 🛡️ HealOps — Autonomous Self-Healing DevOps & SRE Platform

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688.svg)](https://fastapi.tiangolo.com)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.32+-FF4B4B.svg)](https://streamlit.io)
[![LangGraph](https://img.shields.io/badge/LangGraph-StateGraph-orange.svg)](https://langchain-ai.github.io/langgraph/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> **HealOps** is an autonomous, explainable AI-driven Site Reliability Engineering (SRE) platform. It monitors mission-critical production services, ingests real-time telemetry anomalies, executes cognitive root-cause analysis (RCA) via **LangGraph + Vector RAG + Llama 3**, and executes surgical AST-verified code mutations directly on disk in **< 20 milliseconds** with zero downtime.

---

## 🏗️ System Architecture

HealOps coordinates decoupled microservices operating in a closed-loop autonomous remediation lifecycle:

```
                   ┌────────────────────────────────────────────────────────┐
                   │           TELEMETRY ANOMALY & ERROR SCRAPER            │
                   └───────────────────────────┬────────────────────────────┘
                                               │ Alerts (POST /api/v1/alerts/)
                                               ▼
 ┌───────────────────────────────┐     ┌────────────────────────────────────┐
 │   TARGET APP 3: SHOPSTREAM    │────►│  PORT 8000: MODULE 4 GATEWAY API   │
 │    (E-Commerce Storefront)    │     │  • Alert Ingest & SQLite Audit DB  │
 │          Port: 8082           │     │  • 6-Stage Incident State Machine  │
 └───────────────▲───────────────┘     └─────────────┬──────────────────────┘
                 │                                   │ Dispatches Telemetry
                 │                                   ▼
                 │                     ┌────────────────────────────────────┐
                 │                     │  PORT 8002: MODULE 2 DIAGNOSTICS   │
                 │                     │  • LangGraph Cognitive StateGraph  │
                 │                     │  • FAISS Vector RAG Runbook Store  │
                 │                     │  • Llama 3 Surgical Patch Synthesis│
                 │                     └─────────────┬──────────────────────┘
                 │ AST Hot-Patch                     │ Returns RCA & Diff
                 │ (Verified)                        ▼
 ┌───────────────┴───────────────┐     ┌────────────────────────────────────┐
 │  PORT 8003: MODULE 3 ACTION   │◄────│   PORT 3000: REACT SRE DASHBOARD   │
 │  • Ephemeral Canary Sandbox   │     │  • 6-Stage Incident Tracker        │
 │  • Atomic AST File Patcher    │     │  • Side-by-Side Diff Viewer        │
 │  • Safety Backups & Rollback  │     │  • Load Balancer & Chaos Suites    │
 └───────────────────────────────┘     └────────────────────────────────────┘
```

---

## 🔌 Service Port Allocation Matrix

| Service | Port | Entrypoint | Responsibility |
|---|:---:|---|---|
| **Module 4 Control Gateway** | `8000` | `module_4_control_portal.api.main:app` | Central REST API gateway, active alert cache, SQLite persistent audit trail, Add-On API routes |
| **Module 2 AI Diagnostics** | `8002` | `module_2_diagnostics.service:app` | Cognitive RCA engine, LangGraph state machine, FAISS vector RAG, Llama 3 inference |
| **Module 3 Action Engine** | `8003` | `module_3_action_engine.service:app` | Pre-flight Canary Sandbox validation, secure AST file patcher, atomic mutations |
| **HealOps Load Balancer** | `8080` | `module_4_control_portal.load_balancer.lb_service:app` | Reverse-proxy load balancer with automated health heartbeats and zero-downtime failover |
| **Target App 3 Primary ("ShopStream")** | `8082` | `target_app_3.main:app` | Production-grade E-Commerce Backend (Node A) with 8 realistic embedded defects |
| **Target App 3 Replica ("ShopStream")** | `8084` | `target_app_3.replica_runner.py` | Secondary High-Availability Backend (Node B) serving failover customer traffic |
| **HealOps SRE Command Center (React)** | `3000` | `cd frontend_sre_dashboard && npm run dev` | Modern React 19 + Vite SRE Command Center with cluster topology, diffs, chaos, and FinOps |
| **ShopStream Storefront (React)** | `3001` | `cd frontend_shopstream && npm run dev` | Modern React 19 + Vite Luxury E-Commerce Storefront routed through Load Balancer (:8080) |

---

## ⚡ The 6-Stage Autonomous Remediation Lifecycle

Every incident progresses through a transparent, fully explainable 6-stage timeline:

```
🚨 1. Triggered  ──►  📡 2. Ingested  ──►  🧠 3. Diagnosis  ──►  🔍 4. Fix Synthesized  ──►  ⚡ 5. Patching  ──►  ✅ 6. Self-Healed
```

1. **🚨 1. ALERT_TRIGGERED**: Telemetry sensor detects an unhandled runtime exception or SLA threshold breach.
2. **📡 2. ALERT_SHOWN / INGESTED**: Module 4 Control Gateway registers incident and initializes asynchronous pipeline.
3. **🧠 3. DIAGNOSIS**: LangGraph agentic state machine correlates error stack traces against FAISS SRE runbooks and queries Llama 3 for root cause.
4. **🔍 4. FIX_NEEDED**: Surgical AST patch is generated and evaluated against the Autonomous Policy Gate (Confidence $\ge 0.70$ approves zero-touch).
5. **⚡ 5. FIXING**: Ephemeral Shadow Canary Sandbox verifies zero syntax regressions; Action Engine applies atomic patch to disk.
6. **✅ 6. DONE**: Target service restored with zero downtime. Verified incident signature permanently indexed into vector RAG.

---

## 🚀 Advanced Next-Gen Platform Features

### 1. 🧪 Ephemeral Shadow Canary Sandbox
* **Pre-Flight Safety Gate**: Before modifying live code, the candidate patch is copied to an isolated scratch sandbox (`data/canary_sandbox/`).
* **AST Integrity Validation**: Verifies Python compilation, node validity, and function declarations.
* **Auto-Cleanup**: Automatically purges all ephemeral sandbox files upon completion, guaranteeing zero leftover artifacts.

### 2. 🐙 Autonomous GitHub Pull Request (PR) Generator
* **CI/CD Codebase Persistence**: Converts container hot-patches into permanent, reviewable GitHub PRs.
* **Full XAI Documentation**: Formats PR title, markdown description, target line numbers, latency metrics, and 1-click `gh pr create` CLI commands.

### 3. 📝 Automated Regression Unit-Test Generator
* **CI/CD Lock-In**: Automatically synthesizes companion `pytest` test files (`tests/regression/test_regression_<id>.py`) asserting the edge-case is handled.
* **Prevention**: Ensures developers can never accidentally reintroduce the bug in future releases.

### 4. 🔮 Predictive Early-Warning Anomaly Detection
* **Slope Derivative Analysis ($dM/dt$)**: Evaluates telemetry rate-of-change (RAM growth, connection pool saturation).
* **Time-to-Exhaustion (TTE)**: Forecasts outages before SLA thresholds breach (e.g. *"Memory leak detected: breach in ~14.2 minutes"*).

### 5. 💥 Native Chaos Engineering & GameDay Suite
* **Interactive Control Center**: Built directly into the Control Portal dashboard.
* **Injectable Faults**: 1-click injection of Coupon crashes, Product crashes, Memory leaks, Schema mismatches, DB connection exhaustion, and artificial network latency.

### 6. 💰 FinOps & Cloud Resource Right-Sizer
* **Cloud Cost Reduction**: Analyzes real container $P_{50}, P_{90}, P_{99}$ memory & CPU utilization.
* **Cost Calculator**: Computes exact monthly dollar waste vs allocated limits and outputs production-ready `docker-compose.yml` resource limit overrides with 30% safety headroom.

### 7. 💬 Interactive ChatOps SRE Bot (Slack / Discord / Teams)
* **Mobile Incident Management**: Formats Slack Block Kit and Discord embed JSON cards with status pills, root-cause summaries, side-by-side diff code snippets, and 1-click execution buttons.

### 8. 🗄️ Automated Database Query & Index Optimizer
* **Index Audit**: Analyzes SQLite execution plans (`EXPLAIN QUERY PLAN`) to identify unindexed full table scans.
* **1-Click Acceleration**: Suggests and executes safe `CREATE INDEX` migrations, reducing query latency by up to **92%**.

### 9. 🔑 Automated Secret & Environment Variable Recovery
* **Startup Crash Prevention**: Audits required configuration keys (e.g. `PAYMENT_SECRET_KEY`) and hot-injects defensive fallback secrets to prevent `CrashLoopBackOff`.

---

## 🛠️ Quickstart Guide

### 1. Clone & Set Up Virtual Environment

```bash
git clone https://github.com/your-org/HealOps.git
cd HealOps

# Create and activate virtual environment (Windows PowerShell)
python -m venv venv
.\venv\Scripts\Activate.ps1

# Install core dependencies
pip install -r module_4_control_portal/requirements.txt
pip install -r module_2_diagnostics/requirements.txt
pip install -r module_3_action_engine/requirements.txt
pip install -r target_app_3/requirements.txt
```

### 2. Configure Environment (`.env`)

Copy `.env.example` to `.env`:
```ini
MODULE_1_TELEMETRY_URL=http://localhost:8001
MODULE_2_DIAGNOSTICS_URL=http://localhost:8002/api/v1/diagnose/
MODULE_3_ACTION_ENGINE_URL=http://localhost:8003/api/v1/execute
CONTROL_GATEWAY_URL=http://localhost:8000/api/v1
GROQ_API_KEY=your_groq_or_llama3_key_here
```

### 3. Launch All Services (1-Click)

#### Option A: Windows Terminal (Single Window with 5 Named Tabs)
```powershell
.\start_all_tabs.ps1
```

#### Option B: Separate Console Windows (5 Independent Desktop Consoles)
```powershell
.\start_all_windows.ps1
```

### 4. Access Dashboards & Services

* **HealOps React SRE Command Center:** [http://localhost:3000](http://localhost:3000) *(Interactive incident graph, AST diff viewer, chaos triggers)*
* **ShopStream Storefront UI:** [http://localhost:3001](http://localhost:3001) *(E-Commerce shopping portal)*
* **HealOps Streamlit Control Portal:** [http://localhost:8501](http://localhost:8501) *(Python control portal)*
* **Control Gateway Swagger Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
* **ShopStream Backend Direct:** [http://localhost:8082](http://localhost:8082)

### 5. Stop All Services (1-Click)

```powershell
.\stop_all.ps1
```

---

## 🎯 30-Second Demonstration Script for Judges / Professors

1. Open the **ShopStream Storefront** at `http://localhost:8082`.
2. Add any item to the cart, click Checkout, enter coupon **`FLASH100`**, and click Apply.
3. Open `target_app_3/main.py` at **Line 389** in VS Code:
   ```python
   # Line 389 Before:
   fee_adjustment = cart_total / discount_multiplier  # Crashes: discount_multiplier == 0
   ```
4. Watch the **HealOps Control Portal** at `http://localhost:8501`:
   - Real-time telemetry detects the 500 error spike.
   - The 6-stage lifecycle transitions smoothly through Diagnosis and Shadow Canary verification.
   - The patch is applied in **< 20 milliseconds**.
5. Switch to **Tab 3 ("🧪 Canary Sandbox & GitHub PRs")**:
   - Show the Canary verification pass: `0 syntax errors, AST intact, ephemeral sandbox purged`.
   - Show the auto-generated **GitHub Pull Request** ready to merge.
6. Re-inspect `target_app_3/main.py` at **Line 389**:
   ```python
   # Line 389 After (Patched by HealOps):
   if discount_multiplier == 0:
       return 0.0
   fee_adjustment = cart_total / discount_multiplier
   ```
   *The storefront checkout is now operating normally with zero downtime!*

---

## 📜 License

MIT License. Designed and engineered for Autonomous DevOps & Cloud Reliability.
