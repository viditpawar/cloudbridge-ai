# Implementation status

| Capability | State |
| --- | --- |
| Dashboard, seven workspace views, request forms and parameter export | Implemented locally with React, TypeScript and FastAPI. |
| Deterministic readiness evaluation | Twenty-two Python checks distinguish identity configuration, token acceptance, role mode and repository scope, manifest availability, propagation, firewall, private endpoint reachability and DNS. Individual findings keep provenance and diagnostic status. |
| Infrastructure topology and guided demo | Backend findings drive each node and connection. The walkthrough includes evidence, Bicep preview, simulated remediation, rerun, deployment and filtered audit history. Reset starts a fresh run and retains earlier activity. |
| Desired state and snapshots | Request edits preserve observed evidence. The Infrastructure comparison and bounded versioned JSON import/export accept synthetic snapshots and keep approvals in the workspace. |
| ACR remediation, deployment, production approval and rollback | Simulated. Local evidence, traffic, revision health, events, and approvals reset on restart. |
| Azure Bicep | Real Azure resource and role definitions. The local compiler and parameter checks validate templates without an Azure session. |
| GitHub Actions | Manual CI and Azure deployment definitions. Repository switches default to off. The Azure workflow and all privileged commands remain unexecuted. |
| Sample workload | Local health and readiness endpoints plus deterministic keyword retrieval over fictional operational policies. |
| Azure and AI Foundry | Future integration. Local validation never produces a live Azure verification claim. |

## Local verification

- 90 Python tests and 9 Playwright tests passed. Browser coverage includes the guided red-to-green flow, demo reset and audit, snapshot round-trip, existing release flows, and automated accessibility checks on desktop and mobile.
- Ruff, ESLint, TypeScript, the frontend production build, dependency audits, actionlint, Bash syntax, the local release authorization guard, and Compose configuration validation passed.
- The standalone Bicep CLI compiled both entry points and all six example parameter files. The exported parameters from a saved request passed the same local contract check.
- The Docker daemon was unavailable during verification. Container builds and image vulnerability scans are configured in local CI and remain unverified on this machine.

## Boundaries

The role evaluator handles direct known built-in grants and exact repository conditions in normalized snapshots. Inherited scopes, custom roles, and unsupported conditions require separate review. The simulation evaluates recorded connectivity and propagation signals and has no network probe or live Azure adapter. The app serves one local workspace with an in-memory audit history. The future release reads Azure platform probe state instead of calling an app-internal endpoint from CI. Azure runner connectivity, the revision API’s zero-traffic response, effective registry access and rollout remain unverified.
