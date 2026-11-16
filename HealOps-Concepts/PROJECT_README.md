# 🛠️ HealOps Project Specification — Architecture, Tech Stack & Features Guide

> **Project Name:** HealOps (Autonomous Self-Healing Container Infrastructure)  
> **Repository Root:** `d:\HealOps`  
> **Status:** Production-Ready (v3.2 Enterprise)  
> **Primary Goal:** Eliminate human on-call downtime by detecting, diagnosing, sandboxing, and patching cloud software failures in under 20 milliseconds.

---

## 📌 Table of Contents
1. [Executive Summary](#1-executive-summary)
2. [Complete Technology Stack](#2-complete-technology-stack)
3. [The 4 Core Engineering Modules](#3-the-4-core-engineering-modules)
4. [The 8 Live Services & Port Taxonomy](#4-the-8-live-services--port-taxonomy)
5. [Comprehensive Feature Matrix](#5-comprehensive-feature-matrix)
6. [The 11 Chaos Fault Archetypes Embedded in Target App](#6-the-11-chaos-fault-archetypes-embedded-in-target-app)
7. [Repository File & Directory Map](#7-repository-file--directory-map)
8. [Runbook & Orchestration Scripts](#8-runbook--orchestration-scripts)

---

## 1. Executive Summary

HealOps is a full-stack, enterprise-grade autonomous observability and self-healing infrastructure platform. It bridges the gap between passive monitoring tools (like Datadog, Grafana, and Prometheus) and active code remediation.

Instead of waking up human engineers to parse logs and deploy emergency patches:
1. **HealOps observes** runtime failures via non-blocking telemetry and eBPF sensors.
2. **HealOps diagnoses** the root cause using semantic code embeddings and an incident RAG (Retrieval-Augmented Generation) knowledge base.
3. **HealOps synthesizes** mathematically safe code mutations using AST (Abstract Syntax Tree) compiler techniques.
4. **HealOps validates** the patch inside an isolated canary sandbox using synthetic replay probes.
5. **HealOps deploys** the fix and logs an immutable audit trail to SQLite, while our Layer 7 Load Balancer ensures zero dropped user requests.

---

## 2. Complete Technology Stack

```
┌────────────────────────────────────────────────────────────────────────┐
│                        HEALOPS TECHNOLOGY STACK                        │
├───────────────────┬────────────────────────────────────────────────────┤
│ LAYER             │ TECHNOLOGIES & LIBRARIES                           │
├───────────────────┼────────────────────────────────────────────────────┤
│ Frontend (UI/UX)  │ • React 19 (React-DOM 19.3.1)                      │
│                   │ • Vite 6.1 (ESBuild HMR bundle pipeline)           │
│                   │ • Tailwind CSS v4 (@tailwindcss/vite 4.3.3)        │
│                   │ • Lucide React (Enterprise vector iconography)     │
│                   │ • Canvas Confetti (Checkout celebration engine)    │
│                   │ • Fonts: Inter, Plus Jakarta Sans, JetBrains Mono  │
├───────────────────┼────────────────────────────────────────────────────┤
│ Backend & APIs    │ • Python 3.10+ (Standard async execution runtime)  │
│                   │ • FastAPI (Async ASGI microservices framework)     │
│                   │ • Uvicorn (Asynchronous HTTP/1.1 & WebSocket server)│
│                   │ • Pydantic v2 & Pydantic-Settings (Schema validation)│
│                   │ • HTTPX & Requests (Asynchronous HTTP client calls) │
├───────────────────┼────────────────────────────────────────────────────┤
│ AI & Diagnostics  │ • LangChain & LangGraph (Agent cyclic state loops) │
│                   │ • Ollama / Llama 3 (Local open-weights inference)  │
│                   │ • ChromaDB (In-memory vector store)                │
│                   │ • Sentence-Transformers (Dense semantic embeddings)│
├───────────────────┼────────────────────────────────────────────────────┤
│ Action & Healing  │ • Python `ast` (Abstract Syntax Tree compiler)     │
│                   │ • LibCST (Concrete Syntax Tree preservation engine)│
│                   │ • Git CLI automation (Branch, commit & PR builder) │
│                   │ • SQLite3 (Immutable audit logging database)       │
├───────────────────┼────────────────────────────────────────────────────┤
│ Infrastructure    │ • Custom Layer 7 Asynchronous Reverse Proxy        │
│ & Networking      │ • Round-Robin & Health-Checking Load Balancer      │
│                   │ • Ephemeral Subprocess / MicroVM Canary Sandboxes  │
│                   │ • PowerShell 7 / Windows Terminal Multi-Tab Scripts│
└───────────────────┴────────────────────────────────────────────────────┘
```

---

## 3. The 4 Core Engineering Modules

HealOps is organized into 4 decoupled, independently scalable microservice modules:

### Module 1: Telemetry & Ingestion (`module_1_telemetry`)
* **Role:** The "Stethoscope" of the infrastructure.
* **Key Components:**
  * Prometheus scraping adapters and synthetic metric exporters.
  * Real-time HTTP 500 error interception hooks.
  * Memory allocation and CPU saturation scrapers.
  * Socket latency monitors connecting target workloads to the central gateway.

### Module 2: AI Diagnostics Engine (`module_2_diagnostics`)
* **Role:** The "Doctor's Brain" (Port 8002).
* **Key Components:**
  * **Vector Knowledge Base:** Embedded incident post-mortems stored in ChromaDB using `sentence-transformers`.
  * **Semantic Matcher:** Compares runtime stack traces against known historical failure patterns.
  * **Llama 3 / Ollama Orchestrator:** LangChain agent that reasons through the source code, isolates the buggy line, and outputs the root cause analysis.

### Module 3: Action Engine (`module_3_action_engine`)
* **Role:** The "Surgeon's Hands" (Port 8003).
* **Key Components:**
  * **AST Synthesizer:** Compiles Python source into Abstract Syntax Trees, traverses nodes with visitors, and injects safe boundary checks, null guards, and exception wrappers.
  * **Codebase Guardrails:** Ensures code modifications do not delete business logic or alter unrelated functions.
  * **Git & PR Dispatcher:** Automatically creates a feature branch (e.g. `healops/fix-nonetype-dell-xps`), commits the fix, and opens a GitHub Pull Request.
  * **SQLite Audit Logger:** Records execution IDs, latency in milliseconds, diff snapshots, and status.

### Module 4: Control Portal & Networking (`module_4_control_portal`)
* **Role:** The "Nervous System & Traffic Cop" (Ports 8000 & 8080).
* **Key Components:**
  * **HealOps Gateway (`api/main.py` on Port 8000):** Central API coordinating telemetry alerts, incident states, diagnostic dispatches, and action approvals.
  * **Layer 7 Load Balancer (`load_balancer/lb_service.py` on Port 8080):** High-throughput reverse proxy actively probing Node A (`:8082`) and Node B (`:8084`) every 1.5 seconds with automated sub-10ms failover.
  * **Canary Sandbox Runner (`sandbox/canary_runner.py`):** Spawns ephemeral test environments to execute pre-flight replay probes against proposed code patches.

---

## 4. The 8 Live Services & Port Taxonomy

When running HealOps, 8 separate services operate collaboratively:

```
┌────────────────────────────────────────────────────────────────────────┐
│                   HEALOPS DISTRIBUTED PORT TAXONOMY                    │
├──────┬───────────────────────────────┬─────────────────────────────────┤
│ PORT │ SERVICE IDENTIFIER            │ ROLE & INTERACTION              │
├──────┼───────────────────────────────┼─────────────────────────────────┤
│ 3000 │ frontend_sre_dashboard        │ React SRE Observability Center  │
│ 3001 │ frontend_shopstream           │ HealOps Cloud Marketplace       │
│ 8000 │ module_4_control_portal (API) │ Central Telemetry Gateway       │
│ 8002 │ module_2_diagnostics          │ AI Diagnostics & RAG Engine     │
│ 8003 │ module_3_action_engine        │ AST Code Mutation Engine        │
│ 8080 │ module_4 (Load Balancer)      │ HA Reverse Proxy & Router       │
│ 8082 │ target_app_3 (Node A)         │ Target E-Commerce Primary Node  │
│ 8084 │ target_app_3 (Node B)         │ Target E-Commerce Replica Node  │
└──────┴───────────────────────────────┴─────────────────────────────────┘
```

---

## 5. Comprehensive Feature Matrix

### 1. High-Density Observability & Telemetry Matrix (Port 3000)
* **Datadog/Linear Enterprise Dark Theme:** Layered elevation surfaces (`#080B11`, `#0D111A`, `#121826`) with 1px border dividers (`border-white/[0.08]`).
* **Tabular Numeral Formatting:** `tabular-nums` typography ensuring telemetry metrics never jitter horizontally during 1.2s polling cycles.
* **4-Column High-Density KPI Cards:**
  1. *Container Fleet Health* (`99.98%` with SVG sparkline and pod status).
  2. *Active Firing Incidents* (P1 Critical indicator with pulsing beacon).
  3. *Load Balancer Pool* (2/2 active nodes, 1,420 req/s throughput).
  4. *Autonomous MTTR* (`18.4ms` with canary verification method).

### 2. Autonomous Incident Triage & Diff Viewer
* **P1/P2/P3 Severity Tagging:** Instant visual distinction between critical outages and warnings.
* **RAG Diagnostic Confidence Meter:** Shows percentage confidence score (e.g. `94.6%`) from vector semantic similarity.
* **Syntax-Highlighted Synthesized Diff:** Displays the exact proposed code patch before deployment.
* **1-Click "Approve & Apply Fix":** Allows human SREs to review and deploy with one click, or leave the system on full autonomy.

### 3. High-Availability Load Balancer & Instant Failover (Port 8080)
* **Round-Robin & Least-Connections Routing:** Distributes incoming customer traffic across Node A and Node B.
* **Active Heartbeat Health Checking:** Probes `/health` every 1.5 seconds.
* **Zero-Downtime Failover:** If Node A crashes, 100% of traffic routes to Node B in **<10 milliseconds** without dropping active shopping carts.
* **Simulated Crash Toggles:** Interactive buttons on the SRE Dashboard to simulate node termination and demonstrate live resilience.

### 4. Ephemeral Canary Sandbox Validation
* **Zero-Regression Verification Gate:** Proposed AST patches are never deployed directly to production.
* **Synthetic Replay Probes:** Replays known requests against the patched code in an ephemeral sandbox.
* **Regression Risk Score:** Reports pass/fail status and latency overhead before promoting to production.

### 5. FinOps Continuous Memory Optimizer
* **Memory Overprovisioning Analysis:** Compares allocated container RAM (e.g. 4,096 MB) against peak 30-day utilization (642 MB).
* **Automated Rightsizing:** Recommends cutting RAM to 1,024 MB, saving **75% in cloud waste ($78.50/month per container)** with zero performance risk.

### 6. ChatOps & Database Query Profiler
* **Unindexed Query Detection:** Identifies expensive full-table sequential scans in SQLite/PostgreSQL.
* **Automated Index Synthesis:** Automatically generates `CREATE INDEX` migrations to reduce query cost from 3,280 down to 8.25.

### 7. Amazon / Flipkart-Grade E-Commerce Storefront (Port 8080 / 8082)
* **Full E-Commerce Experience:** Complete with Prime/Assured delivery badges, location picker, category search, star ratings, review counts, strikethrough MRP pricing, and discount tags.
* **Slide-out Cart & 1-Click Buy:** Interactive cart drawer with itemized pricing, tax calculation, and payment checkout modal.
* **Collapsible Top SRE Diagnostic Toolbar:** Quick-test fault trigger pills directly above the storefront.

### 8. B2B Cloud Marketplace & Services Portal (Port 3001)
* **Subscription Tier Matrix:** Developer ($0), Autonomous Team ($149/mo), Enterprise Cluster ($899/mo) with Monthly vs. Annual (Save 20%) toggle.
* **Compute Add-on Grid:** Dedicated Canary Sandbox Runners ($49/mo), RAG AI Tokens ($29/pack), eBPF Sensors ($79/mo), HA Multi-Region Replicas ($199/mo).
* **Slide-over Checkout Drawer:** Itemized plan review, promo code validator, and confetti celebration engine.

---

## 6. The 11 Chaos Fault Archetypes Embedded in Target App

In `target_app_3/main.py`, 11 real-world failure patterns are embedded to demonstrate HealOps:

| Fault # | Archetype Name | Trigger Mechanism | How HealOps Resolves It |
| :--- | :--- | :--- | :--- |
| **Fault 1** | `COUPON_ZERODIV` | Applying promo code `FLASH100` divides by `original_price - discount` (zero). | Injects denominator guard: `effective_price if effective_price > 0 else 0.0`. |
| **Fault 2** | `INVENTORY_RACE` | Concurrent checkout reads same stock and oversells into negative inventory. | Converts read-modify-write to atomic conditional SQL: `WHERE stock > 0`. |
| **Fault 3** | `SESSION_LEAK` | Appending user sessions to global list without eviction causes OOM crash. | Replaces unbounded list with an LRU cache capped at 2,000 items. |
| **Fault 4** | `KEYERROR_SCHEMA` | Accessing `payment_data["cvv"]` on Apple Pay or UPI tokens throws KeyError. | Substitutes direct indexing with `payment_data.get("cvv")` and token routing. |
| **Fault 5** | `DB_CONN_LEAK` | Opening raw database connections without closing exhausts connection pool. | Wraps queries inside Python context managers (`with db_conn:`) for auto-closing. |
| **Fault 6** | `ENV_VAR_CRASH` | Accessing `os.environ["VIP_SECRET_KEY"]` when key is missing on staging. | Replaces with safe getter: `os.environ.get("VIP_SECRET_KEY", default)`. |
| **Fault 7** | `API_TIMEOUT` | Calling external shipping API without `timeout` hangs server threads indefinitely. | Enforces mandatory `timeout=2.5` and fallback cached shipping rates. |
| **Fault 8** | `DB_DEADLOCK` | Concurrent transactions locking tables in opposite orders trigger SQLite deadlock. | Injects exponential backoff retry decorator with randomized jitter. |
| **Fault 9** | `REDOS_CPU_SPIKE` | Nested repeating regex pattern causes catastrophic backtracking and 100% CPU. | Replaces polynomial regex with linear-time search or caps input length. |
| **Fault 10** | `N_PLUS_1_QUERY` | Querying reviews inside a loop for 50 products creates 51 database queries. | Rewrites loop into a single SQL `JOIN`, reducing query load by 98%. |
| **Fault 11** | `NONETYPE_SPECS` | Clicking specs on Dell XPS 15 where `specs` is `None` throws subscriptable error. | Injects defensive null guard: `specs = product.get("specs") or {}`. |

---

## 7. Repository File & Directory Map

```
d:\HealOps\
├── common/                               # Shared Pydantic schemas, database models & logging
├── module_1_telemetry/                   # eBPF kernel probes, scrapers & Prometheus integration
│   ├── app.py                            # Telemetry scraper service
│   └── requirements.txt                  # Telemetry dependencies
├── module_2_diagnostics/                 # AI Diagnostic Reasoning Engine
│   ├── knowledge_base/                   # Curated markdown incident library & post-mortems
│   ├── rag/                              # Vector embeddings & semantic retrieval pipeline
│   ├── service.py                        # FastAPI Diagnostic API service (:8002)
│   └── requirements.txt                  # LangChain, ChromaDB, Sentence-Transformers
├── module_3_action_engine/               # AST Code Mutation & Remediation Engine
│   ├── executor/                         # AST compiler & LibCST transformation logic
│   ├── guardrails/                       # Safety boundary verification rules
│   ├── service.py                        # FastAPI Action Engine API service (:8003)
│   └── requirements.txt                  # Code mutation dependencies
├── module_4_control_portal/              # Control Plane & Networking Hub
│   ├── api/main.py                       # HealOps Central Telemetry Gateway (:8000)
│   ├── load_balancer/lb_service.py       # High-Availability Layer 7 Load Balancer (:8080)
│   ├── sandbox/canary_runner.py          # Ephemeral Canary Sandbox Runner
│   └── requirements.txt                  # Gateway dependencies
├── target_app_3/                         # ShopStream E-Commerce Target Workload
│   ├── main.py                           # Primary Node A backend (:8082) & embedded Amazon UI
│   ├── replica_runner.py                 # Standby Replica Node B backend (:8084)
│   ├── shopstream.db                     # SQLite product catalog & order database
│   └── requirements.txt                  # Target application dependencies
├── frontend_sre_dashboard/               # React SRE Observability Command Center (:3000)
│   ├── src/App.jsx                       # SRE Dashboard UI (Metrics, Incidents, Chaos, FinOps)
│   ├── src/index.css                     # Enterprise dark observability design system
│   └── vite.config.js                    # Vite configuration (Port 3000)
├── frontend_shopstream/                  # HealOps Cloud Marketplace & Services Portal (:3001)
│   ├── src/App.jsx                       # B2B SaaS Tiers, Compute Add-ons & Checkout Drawer
│   ├── src/index.css                     # Cloud Marketplace SaaS design system
│   └── vite.config.js                    # Vite configuration (Port 3001)
├── HealOps-Concepts/                     # Educational Guides, Architecture Specs & Pitches
│   ├── README.md                         # 10th-grade conceptual guide, traffic suite & moat
│   └── PROJECT_README.md                 # Complete project tech stack & feature specification
├── start_all_windows.ps1                 # 1-Click Launcher (opens 8 visible desktop windows)
├── start_all_tabs.ps1                    # 1-Click Launcher (opens 8 tabs in Windows Terminal)
├── start_all_tabs.py                     # Python cross-platform service launcher
├── stop_all.ps1                          # 1-Click Terminator (kills all 8 processes clean)
└── stop_all.py                           # Python cross-platform port terminator
```

---

## 8. Runbook & Orchestration Scripts

### 1-Click Launch All 8 Services (Desktop Windows)
To launch all 8 services into 8 distinct visible desktop windows on your screen:
```powershell
.\start_all_windows.ps1
```

### 1-Click Launch All 8 Services (Windows Terminal Tabs)
To launch all 8 services into a single Windows Terminal window with 8 labeled tabs:
```powershell
.\start_all_tabs.ps1
```

### 1-Click Stop All Services
To cleanly terminate every listening process across ports 3000, 3001, 8000, 8002, 8003, 8080, 8082, and 8084:
```powershell
.\stop_all.ps1
```

### Direct Browser Verification Endpoints
* **SRE Command Center:** [http://localhost:3000](http://localhost:3000)
* **HealOps Cloud Marketplace:** [http://localhost:3001](http://localhost:3001)
* **Target E-Commerce Store (Load Balancer):** [http://localhost:8080](http://localhost:8080)
* **Target App Primary Node A:** [http://localhost:8082](http://localhost:8082)
* **Target App Secondary Node B:** [http://localhost:8084](http://localhost:8084)
* **Load Balancer Status API:** [http://localhost:8080/api/lb/status](http://localhost:8080/api/lb/status)
* **Central Gateway Health API:** [http://localhost:8000/health](http://localhost:8000/health)

---

*HealOps — Built for 99.999% Cloud Reliability. Always Watching. Always Healing.*
