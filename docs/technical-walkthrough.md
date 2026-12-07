# Technical walkthrough

## Trace a request

1. `frontend/src/app.tsx` calls the typed API wrapper in `api.ts`. The workspace snapshot supplies dashboard metrics, request state, report findings, and audit events.
2. `backend/app/models.py` applies request constraints with Pydantic. Business invariants such as classification-specific ingress and digest pinning are evaluated separately so the form can save a configuration with actionable readiness problems.
3. `backend/app/adapters.py` selects an independent fixture from `fixtures.py`. Request edits preserve captured resource state. `comparison.py` compares the desired and observed values, and `snapshots.py` defines the version 1 synthetic JSON format. Snapshot import is limited to 128 KiB, rejects malformed data and attempted approval imports, and invalidates the saved report.
4. `backend/app/validation.py` declares a reusable Rule interface. Each evaluator emits status, evidence, and a reason. ACR failures carry diagnostic codes where useful. `topology.py` derives graph status and associated evidence IDs from that report. Revalidation computes new graph status after remediation.
5. `backend/app/remediation.py` checks the current evidence for an actionable ACR failure and prepares a Bicep module call. Applying it updates the local snapshot and invalidates the report. Validation recomputes every rule.
6. `backend/app/service.py` owns transitions. Validated configurations can start a simulation, approval is limited to the production review state, and rollback restores previous healthy revision traffic.

## Follow an image pull

The Container App must attach the expected identity and select it for the exact registry. Those links use its ARM resource ID. The ACR role assignment uses its Entra principal ID. CloudBridge recognizes pull-capable built-in grants already present and proposes AcrPull in conventional mode or Container Registry Repository Reader restricted to the requested repository in ABAC mode. Missing grants, incompatible role modes, and nonmatching repository conditions have separate diagnostic codes. Possible inherited grants, custom roles, and unsupported conditions produce Unknown and require review before proposing another permission. [Managed image pulls](https://learn.microsoft.com/azure/container-apps/managed-identity-image-pull) · [Registry role behavior](https://learn.microsoft.com/azure/container-registry/container-registry-rbac-built-in-roles-overview)

Separate rules evaluate ARM-audience token support, the observed tag or digest inventory, assignment propagation, the registry firewall, and Private Link and DNS evidence. Manifest evidence is evaluated only for a captured repository. DNS considers both registry login and layer download. A configured grant can pass while propagation, networking, or image availability still blocks readiness. [ACR authentication diagnostics](https://learn.microsoft.com/azure/container-registry/authentication-required) · [ACR Private Link](https://learn.microsoft.com/azure/container-registry/container-registry-private-link)

## Read the infrastructure and CI

`foundation.bicep` composes ACR, the pull identity and role, Container Apps, Log Analytics, and optional private Key Vault. `application.bicep` uses existing foundation resources and attaches an immutable image reference for staging or production. Container Apps probes independently check startup, liveness, and readiness. `scripts/validate_iac.py` compiles both Bicep entry points and all six parameter files. It also evaluates tags, exposure, network prerequisites, compute capacity, image policy, and optional vault references in ARM parameter JSON.

The local CI workflow covers lint, unit/API tests, a production frontend build, browser tests, dependency audits, Bicep compilation, workflow linting, and container scans. The Azure workflow adds protected environment approval, OIDC, what-if, container publication, platform-probe-based candidate health, traffic promotion, and traffic restoration on failure after a stable revision exists.

## Tests and trade-offs

Python tests cover rule isolation, fixture determinism, authorization edge cases, invalid API input, simulated changes and rollback. Browser tests cover the user actions in the demo on desktop and mobile. FastAPI serves the compiled frontend over the same origin. The single-process state and fixed environment policies keep the demo easy to run. A shared installation would need durable audit events, request ownership, endpoint authentication, and protected approvals.
