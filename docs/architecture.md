# Architecture

```mermaid
flowchart LR
    Engineer --> UI["React workspace"]
    UI --> API["FastAPI request and action endpoints"]
    API --> Store["In-memory workspace and activity"]
    Store --> Adapter["EvidenceAdapter protocol"]
    Adapter --> Fixture["Deterministic simulated Azure evidence"]
    Store --> Engine["Python readiness rules"]
    Engine --> Report["Findings, evidence and topology status"]
    Store --> Proposal["Local RBAC proposal and parameter export"]
    Proposal --> IaC["Bicep compiled locally"]
    IaC -. "Separate authorized release" .-> Release["Manual Azure deployment workflow"]
```

## Components

- **Frontend** renders server-returned state, opens scenario fixtures, validates form fields, and drives request, remediation, approval, and rollout actions.
- **FastAPI** validates request shape and delegates state transitions to the workspace service. The workspace serializes synchronous operations with a lock and returns a coherent snapshot.
- **Evidence adapter** selects an independent fixture using the scenario or initial environment. Edits change the desired request, while the captured identity, tags, configuration, and runtime indicators remain as observed until a snapshot is imported or an explicit simulation action changes it.
- **Validation engine** evaluates 22 rules using the request, evidence, and example policies. Failed and unknown blocking checks prevent progress. A production approval finding alone produces the review state. The topology maps nodes and connections to rule IDs and applies their returned status.
- **IaC** separates the foundation from the application revision. This allows the registry and pull assignment to converge before a release depends on them.

## Identity and evidence

A user-assigned managed identity has an ARM resource ID and an Entra principal ID. Container Apps attachment and its registry authentication configuration reference the ARM ID. Azure role assignments bind the Entra principal ID to an ACR-scoped role. In ABAC mode, the example role assignment narrows repository access using a condition over repository names. [Microsoft Learn managed image pulls](https://learn.microsoft.com/azure/container-apps/managed-identity-image-pull) · [Microsoft Learn ACR conditions](https://learn.microsoft.com/azure/container-registry/container-registry-rbac-abac-repository-permissions)

The in-memory design keeps the demonstration repeatable with minimal local setup. It requires one application process and loses state on restart. A future inspection adapter can normalize read-only Azure evidence behind the same protocol. It would need explicit handling for inherited grants, unsupported conditions, partial inventory, tenancy, and evidence timestamps. A live adapter would require separate authorization and a distinct mutation boundary.
