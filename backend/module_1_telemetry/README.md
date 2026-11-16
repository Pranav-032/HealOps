# Module 1: Telemetry, Scrapers & Event Ingestion

## Overview
`module_1_telemetry` serves as the real-time observability engine for **HealOps Orchestrator**. It continuously tracks Docker container metrics, detects operational anomalies via Prometheus alert rules, dynamically extracts container stdout/stderr log traces upon incident firing, and dispatches structured `AlertPayload` objects to downstream diagnostic (`Module 2`) and control portal (`Module 4`) services.

## Technical Architecture & Workflow
1. **Prometheus Scraping:** Prometheus scrapes container targets defined in `prometheus/prometheus.yml`.
2. **Rule Evaluation:** Metrics are evaluated against PromQL rules in `prometheus/alert.rules.yml`.
3. **Webhook Processing:** When a threshold breaches, Prometheus sends a JSON payload to `POST /alerts` in `app.py`.
4. **Log Extraction:** `scrapers/log_parser.py` connects to the local Docker daemon socket (`/var/run/docker.sock`), identifies the container, and extracts the last 100 log lines filtering for critical keywords (`ERROR`, `CRITICAL`, `Exception`, `OOMKilled`).
5. **Payload Formatting & Dispatch:** The parsed telemetry and log traces are packaged into a validated `AlertPayload` and dispatched to Module 2 (`http://localhost:8002/diagnose`) and Module 4 (`http://localhost:8000/api/alerts`).

## Setup & Running Locally

### 1. Install Dependencies
```bash
pip install -r module_1_telemetry/requirements.txt