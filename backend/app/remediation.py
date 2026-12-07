from .models import Proposal, Request, ResourceEvidence, RoleAssignment, Source, Status
from .registry import PULL_ROLES, REPOSITORY
from .validation import registry_pull


def proposal_for(request: Request, evidence: ResourceEvidence) -> Proposal | None:
    if (
        evidence.source != Source.simulated
        or registry_pull(request, evidence).status != Status.failed
        or not REPOSITORY.fullmatch(request.repository)
    ):
        return None
    role = PULL_ROLES[evidence.registry_mode]
    repository = request.repository if evidence.registry_mode == "RBAC + ABAC" else None
    mode = "AbacRepositoryPermissions" if repository else "LegacyRegistryPermissions"
    registry_name = request.registry.split(".")[0]
    # Repository syntax is validated above. Registry and identity names are constrained by Request.
    bicep = f"""param identityPrincipalId string

module pull './modules/registry-pull.bicep' = {{
  name: 'registry-pull'
  params: {{
    registryName: '{registry_name}'
    principalId: identityPrincipalId
    mode: '{mode}'
    repository: '{repository or request.repository}'
  }}
}}"""
    return Proposal(
        role=role.name,
        principal=evidence.identity.principal_id,
        identity=request.identity,
        registry=request.registry,
        scope=evidence.registry_id,
        repository=repository,
        expected_outcome="ACR-002 should pass after the next readiness run. Other checks still apply.",
        bicep=bicep,
    )


def apply_proposal(evidence: ResourceEvidence, proposal: Proposal) -> None:
    if evidence.source != Source.simulated or evidence.assignments is None:
        raise ValueError("Remediation requires a complete simulated assignment snapshot")
    evidence.assignments.append(
        RoleAssignment(
            role=proposal.role,
            principal_id=proposal.principal,
            scope=proposal.scope,
            repository=proposal.repository,
            propagated=True,
        )
    )
