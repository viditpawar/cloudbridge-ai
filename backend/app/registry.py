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
