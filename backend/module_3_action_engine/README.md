# Module 3: Action Engine & Guardrail Execution Core

## Overview
`module_3_action_engine` acts as the operational execution engine of **HealOps Orchestrator**. It ingests AI-recommended `DiagnosticResult` payloads from Module 2, validates all proposed actions against an Abstract Syntax Tree (AST) & Whitelist Guardrail Filter (`command_validator.py`), and safely executes approved remediation commands against Docker containers via `docker-py`.

## Architectural Role & Workflow
1. **Request Ingestion:** Listens for diagnostic results containing recommended remediation parameters.
2. **Guardrail Security Check (`guardrails/command_validator.py`):** Filters all action types and parameters against strict allowed lists (e.g., preventing `rm -rf`, `--privileged` flags, or volume wipes).
3. **Docker Execution (`executor/docker_sdk_client.py`):** Uses the Docker SDK (`npipe://` on Windows or `/var/run/docker.sock` on Linux) to execute `RESTART_CONTAINER`, `UPDATE_RESOURCES`, or `ROLLBACK_IMAGE`.
4. **Chaos Sandbox (`chaos_sandbox/`):** Contains an isolated target FastAPI application and `chaos_injector.py` script for deliberate fault injection (memory leaks, CPU spikes, crashes) to test automated recovery loops.
5. **Execution Reporting (`executor/remediation_runner.py`):** Generates structured `RemediationExecutionResult` audit payloads for dispatch to Module 4.

## Quick Setup & Running Locally

### 1. Install Dependencies
```bash
pip install -r module_3_action_engine/requirements.txt