# Technical walkthrough

## Trace a request

1. `frontend/src/app.tsx` calls the typed API wrapper in `api.ts`. The workspace snapshot supplies dashboard metrics, request state, report findings, and audit events.
2. `backend/app/models.py` applies request constraints with Pydantic. Business invariants such as classification-specific ingress and digest pinning are evaluated separately so the form can save a configuration with actionable readiness problems.
3. `backend/app/adapters.py` resolves an evidence snapshot from the selected fixture and request. Resource IDs and test principals use synthetic values. Missing inventory or assignments are represented explicitly.
4. `backend/app/validation.py` declares a reusable Rule interface. Each evaluator emits a status, reason, and evidence. The engine adds metadata and calculates readiness. Configuration-only findings take their provenance from the saved request and policy.
5. `backend/app/remediation.py` checks the current evidence for an actionable ACR failure and prepares a Bicep module call. Applying it updates the local snapshot and invalidates the report. Validation recomputes every rule.
6. `backend/app/service.py` owns transitions. Validated configurations can start a simulation, approval is limited to the production review state, and rollback restores previous healthy revision traffic.

## Follow an image pull

The Container App must attach the expected identity and select it for the exact registry. Use the identity resource ID for those two links. Use the principal ID for the registry assignment. In a conventional registry, the grant is AcrPull. In an ABAC registry, CloudBridge proposes Container Registry Repository Reader limited to the image repository. The registry must accept ARM-audience tokens. A complete snapshot showing a missing grant fails ACR-002. Incomplete assignment evidence or an unsupported condition produces Unknown. The normalized example evaluates direct registry-scope evidence and exact repository conditions. [Managed image pulls](https://learn.microsoft.com/azure/container-apps/managed-identity-image-pull) · [Registry role behavior](https://learn.microsoft.com/azure/container-registry/container-registry-rbac-built-in-roles-overview)

## Read the infrastructure and CI

`foundation.bicep` composes ACR, the pull identity and role, Container Apps, Log Analytics, and optional private Key Vault. `application.bicep` uses existing foundation resources and attaches an immutable image reference for staging or production. Container Apps probes independently check startup, liveness, and readiness. `scripts/validate_iac.py` compiles both Bicep entry points and all six parameter files. It also evaluates tags, exposure, network prerequisites, compute capacity, image policy, and optional vault references in ARM parameter JSON.

The local CI workflow covers lint, unit/API tests, a production frontend build, browser tests, dependency audits, Bicep compilation, workflow linting, and container scans. The Azure workflow adds protected environment approval, OIDC, what-if, container publication, candidate health checks, traffic promotion, and traffic restoration on failure after a stable revision exists.

## Tests and trade-offs

Python tests cover rule isolation, fixture determinism, authorization edge cases, invalid API input, simulated changes and rollback. Browser tests cover the user actions in the demo on desktop and mobile. FastAPI serves the compiled frontend over the same origin. The single-process state and fixed environment policies keep the demo easy to run. A shared installation would need durable audit events, request ownership, endpoint authentication, and protected approvals.
