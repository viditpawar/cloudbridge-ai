# Implementation status

| Capability | State |
| --- | --- |
| Dashboard, seven workspace views, request forms and parameter export | Implemented locally with React, TypeScript and FastAPI. |
| Deterministic readiness evaluation | Fifteen Python checks execute against saved request inputs or structured resource evidence. Individual findings carry status, severity, provenance, remediation, and privilege requirements. |
| ACR remediation, deployment, production approval and rollback | Simulated. Local evidence, traffic, revision health, events, and approvals reset on restart. |
| Azure Bicep | Real Azure resource and role definitions. The local compiler and parameter checks validate templates without an Azure session. |
| GitHub Actions | Manual CI and Azure deployment definitions. Repository switches default to off. The Azure workflow and all privileged commands remain unexecuted. |
| Sample workload | Local health and readiness endpoints plus deterministic keyword retrieval over fictional operational policies. |
| Azure and AI Foundry | Future integration. Local validation never produces a live Azure verification claim. |

## Local verification

- 58 Python tests and 6 Playwright tests passed. Browser coverage includes the ACR remediation flow, request editing and export, production review, revision rollback, mobile navigation, and automated accessibility checks for the overview and scenario dialog.
- Ruff, ESLint, TypeScript, the production frontend build, Python and npm dependency audits, actionlint, and Compose configuration validation passed.
- The standalone Bicep CLI compiled both entry points and all six example parameter files. The exported parameters from a saved request passed the same local contract check.
- The Docker daemon was unavailable during verification. Container builds and image vulnerability scans are configured in local CI and remain unverified on this machine.

## Boundaries

The role evaluator checks the normalized registry-scope grant evidence it receives. An adapter with inherited roles or arbitrary Azure conditions must resolve and represent those cases explicitly. Private networking findings are evidence-driven configuration checks. They do not perform live DNS, image pulls, or runtime health checks. The app serves one local workspace with an in-memory audit history. Central private networking, Entra federation, protected GitHub environment controls, and real rollout health must be verified in a separately authorized environment.
