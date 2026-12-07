# CloudBridge AI

CloudBridge AI is a local Azure Container Apps deployment readiness workspace. It helps an engineering team diagnose infrastructure blockers, prepare reviewable changes, and rehearse rollouts and rollback using deterministic Azure resource snapshots.

![CloudBridge AI deployment overview](docs/images/overview.png)

## Run locally

Use Python 3.11+ and Node.js 24. The first install downloads open-source dependencies from PyPI and npm. The application uses loopback only and has no account, Azure subscription, model API, database, or billing requirement.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade "pip>=26.2,<27"
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

**macOS or Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade 'pip>=26.2,<27'
.venv/bin/python -m pip install -r backend/requirements-dev.txt
npm --prefix frontend ci
npm --prefix frontend run build
.venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Open [CloudBridge AI](http://127.0.0.1:8000). FastAPI publishes [interactive API documentation](http://127.0.0.1:8000/docs). During frontend development, run `npm --prefix frontend run dev` alongside the API and open [the Vite server](http://127.0.0.1:5173). In-memory demo requests, approvals and audit events reset on server restart.

If a local Docker Engine or compatible Compose setup is already available, `docker compose up --build` serves the workspace on port 8000 and the sample workload on port 8080. The sample also runs with `python sample-workload/server.py` and provides `/healthz`, `/readyz`, and `/search?q=access` using fictional operational documents and deterministic keyword retrieval.

## Demo

Open **Demo scenarios → Missing ACR pull authorization**. Run the readiness checks and inspect **ACR-002**. Review the proposed Bicep, apply the simulated assignment, and run the checks again. The corrected configuration can now progress to deployment simulation. The ABAC scenario proposes a repository-scoped reader instead of legacy registry permissions. The workspace also includes identity, tagging, exposure, health, monitoring, incomplete evidence, production review, and failed-revision scenarios.

[Three-minute walkthrough](docs/demo-script.md)

## Architecture

React and TypeScript render the workspace. FastAPI and Pydantic validate requests and expose lifecycle actions. Fifteen deterministic Python rules consume normalized evidence from a simulated Azure adapter. A separate Bicep foundation provisions the registry, identity, Azure Container Apps environment and Log Analytics in a separately authorized cloud context. A second template consumes that foundation and deploys an application revision by image reference.

[Architecture](docs/architecture.md) · [Technical walkthrough](docs/technical-walkthrough.md) · [Security and governance](docs/security.md)

## Verification

From the root with the virtual environment activated:

```text
python -m ruff check backend scripts sample-workload
python -m pytest -q
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend run build
python -m scripts.validate_iac --bicep /path/to/bicep
actionlint
```

For the browser suite, run `npm --prefix frontend exec -- playwright install chromium` once, then `npm --prefix frontend test` after the build. Set `PLAYWRIGHT_CHANNEL=chrome` to use an already installed Chrome. Set `CLOUDBRIDGE_PYTHON` to the virtual environment interpreter if it is not on PATH. The test runner starts its own FastAPI process on port 8010. Set `CLOUDBRIDGE_TEST_PORT` for a different test port.

Local advisory checks use `python -m pip_audit` and `npm --prefix frontend audit --audit-level=high`. With a local container engine and Trivy, the CI file also documents the image build and scan commands.

## Azure boundary

CloudBridge runs locally at $0.00. Workflow files and Bicep are deployable configurations for future review. Azure deployment requires separate cost and change authorization, an approved subscription and resource group, protected GitHub environments, OIDC and scoped permissions, a network-capable self-hosted runner, and a reviewed foundation. Both workflows are manual and their execution gates default to off. The demo uses no live Azure inspection.

[Future Azure deployment prerequisites](docs/azure-deployment.md) · [Implementation and verification status](docs/implementation-status.md)
