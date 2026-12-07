import re
from dataclasses import dataclass

from .models import Request, ResourceEvidence, RoleAssignment

ACR_PULL = "7f951dda-4ed3-4680-a7ca-43fe172d538d"
REPOSITORY_READER = "b93aa761-3e63-49ed-ac28-beffa264f7ac"
CONTENT_READ = "Microsoft.ContainerRegistry/registries/repositories/content/read"
METADATA_READ = "Microsoft.ContainerRegistry/registries/repositories/metadata/read"

REPOSITORY = re.compile(r"[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*(?:/[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*)*")
TAG = re.compile(r"[\w][\w.-]{0,127}", re.ASCII)
DIGEST = re.compile(r"sha256:[a-f0-9]{64}")


def image_reference(request: Request) -> str:
    separator = "@" if DIGEST.fullmatch(request.reference) else ":"
    return f"{request.registry}/{request.repository}{separator}{request.reference}"


def same_id(left: str | None, right: str | None) -> bool:
    return bool(left and right and left.rstrip("/").casefold() == right.rstrip("/").casefold())


@dataclass(frozen=True)
class PullRole:
    name: str
    id: str


PULL_ROLES = {
    "RBAC": PullRole("AcrPull", ACR_PULL),
    "RBAC + ABAC": PullRole("Container Registry Repository Reader", REPOSITORY_READER),
}

PULL_CAPABLE = {
    "RBAC": {"acrpull", ACR_PULL, "acrpush", "8311e382-0749-4cb8-b61a-304f252e45ec"},
    "RBAC + ABAC": {
        "container registry repository reader",
        REPOSITORY_READER,
        "container registry repository writer",
        "2a1e307c-b015-4ebd-883e-5b7698a07328",
        "container registry repository contributor",
        "2efddaa5-3f1f-4df3-97df-af3f13818f4c",
    },
}


def identity_name(evidence: ResourceEvidence) -> str | None:
    return evidence.identity.resource_id.rstrip("/").rsplit("/", 1)[-1] if evidence.identity else None


def registry_matches(request: Request, evidence: ResourceEvidence) -> bool | None:
    if evidence.registry_login is None:
        return None
    return request.registry == evidence.registry_login


@dataclass(frozen=True)
class PullAccess:
    matches: tuple[RoleAssignment, ...] = ()
    code: str = "assignment_evidence_unknown"


def classify_pull(request: Request, evidence: ResourceEvidence) -> PullAccess:
    mode = evidence.registry_mode
    if not mode:
        return PullAccess(code="permission_mode_unknown")
    if registry_matches(request, evidence) is not True or not evidence.registry_id:
        return PullAccess(code="registry_target_unconfirmed")
    if identity_name(evidence) != request.identity or evidence.assignments is None:
        return PullAccess()

    def role_name(assignment: RoleAssignment) -> str:
        return assignment.role.rstrip("/").rsplit("/", 1)[-1].casefold()

    direct = relevant_assignments(evidence)
    compatible = [assignment for assignment in direct if role_name(assignment) in PULL_CAPABLE[mode]]
    matches = tuple(
        assignment
        for assignment in compatible
        if assignment.condition_supported
        and (
            assignment.repository is None
            or mode == "RBAC + ABAC"
            and assignment.repository.casefold() == request.repository.casefold()
        )
    )
    if matches:
        return PullAccess(matches, "pull_grant_configured")
    if any(not assignment.condition_supported for assignment in compatible):
        return PullAccess(code="repository_condition_unknown")

    registry_scope = evidence.registry_id.rstrip("/").casefold()
    if any(
        same_id(assignment.principal_id, evidence.identity.principal_id)
        and (
            registry_scope.startswith(assignment.scope.rstrip("/").casefold() + "/")
            or assignment.scope.casefold().startswith("/providers/microsoft.management/managementgroups/")
        )
        for assignment in evidence.assignments
    ):
        return PullAccess(code="inherited_grant_unresolved")
    if not evidence.assignments_complete:
        return PullAccess()
    if any(
        role_name(assignment) not in PULL_CAPABLE["RBAC"] | PULL_CAPABLE["RBAC + ABAC"]
        for assignment in direct
    ):
        return PullAccess(code="effective_role_unresolved")
    if compatible:
        return PullAccess(code="repository_condition_mismatch")
    alternate = "RBAC" if mode == "RBAC + ABAC" else "RBAC + ABAC"
    if any(role_name(assignment) in PULL_CAPABLE[alternate] for assignment in direct):
        return PullAccess(code="role_mode_mismatch")
    return PullAccess(code="pull_role_missing")


def relevant_assignments(evidence: ResourceEvidence) -> list[RoleAssignment]:
    if not evidence.identity:
        return []
    return [
        assignment
        for assignment in evidence.assignments or []
        if same_id(assignment.principal_id, evidence.identity.principal_id)
        and same_id(assignment.scope, evidence.registry_id)
    ]


def repository_condition(repository: str) -> str:
    if not REPOSITORY.fullmatch(repository):
        raise ValueError("Invalid OCI repository")
    return (
        f"((!(ActionMatches{{'{CONTENT_READ}'}}) AND !(ActionMatches{{'{METADATA_READ}'}})) OR "
        f"(@Request[Microsoft.ContainerRegistry/registries/repositories:name] "
        f"StringEqualsIgnoreCase '{repository}'))"
    )
