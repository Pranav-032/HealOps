# Module 4: Control Portal & Visual Gateway Core

## Overview
`module_4_control_portal` serves as the primary system gateway and visual control center for **HealOps Orchestrator**. It bridges backend autonomous pipelines (Telemetry, AI Diagnostics, Action Execution) with SRE human operators.

It features two core components:
1. **API Gateway (FastAPI):** Ingests incoming alerts, forwards payloads to Module 2 for diagnosis, and processes human-in-the-loop approval workflows for Module 3 execution.
2. **Operations Portal (Streamlit):** Visual frontend displaying system metrics, live container alerts, Explainable AI (XAI) diagnostic breakdowns, interactive remediation controls, and execution audit history.

## Architecture & Workflow
- **Alert Ingestion:** `POST /api/v1/alerts` accepts `AlertPayload` objects from Module 1 and triggers asynchronous AI diagnosis via Module 2.
- **Approval Gateway:** `POST /api/v1/execution/approve` receives human confirmation from SREs and dispatches the execution request to Module 3.
- **Audit Logging:** Keeps an in-memory runtime history of active alerts, diagnoses, and execution records.

## Quick Setup & Running Locally

### 1. Install Dependencies
```bash
pip install -r module_4_control_portal/requirements.txt