from dataclasses import dataclass
from typing import Protocol

from .models import Environment, Identity, Request, ResourceEvidence, Revision, RoleAssignment, Source
from .policy import OWNERSHIP_TAGS
from .registry import PULL_ROLES

SUBSCRIPTION = "00000000-0000-4000-8000-000000000001"


def resource_prefix(request: Request) -> str:
    return f"/subscriptions/{SUBSCRIPTION}/resourceGroups/rg-cb-{request.environment}/providers"


def default_request(environment: Environment = Environment.development, **updates) -> Request:
    suffix = environment.value[:3]
    values = dict(
        app_name="policy-assistant",
        display_name="Healthcare Policy Assistant",
        team="Applied AI",
        environment=environment,
        region="eastus2",
        registry=f"crcloudbridge{suffix}.azurecr.io",
        repository="healthcare/policy-assistant",
        reference="git-6f12b8a" if environment == Environment.development else "sha256:" + "06" * 32,
        identity=f"id-policy-{suffix}",
        cpu=0.5,
        memory_gib=1.0,
        min_replicas=2 if environment == Environment.production else 1,
        max_replicas=3,
        ingress="internal",
        classification="internal",
        owner="Clinical Platforms",
        cost_center="CC-1042",
        monitoring_required=True,
        ai_dependency="none",
    )
    return Request(**(values | updates))


@dataclass(frozen=True)
class Scenario:
    id: str
    name: str
    explanation: str
    issue: str
    environment: Environment = Environment.development


SCENARIOS = (
    Scenario(
        "acr-pull",
        "Missing ACR pull authorization",
        "The app has a managed identity, but ACR denies the image pull.",
        "pull",
    ),
    Scenario(
        "acr-abac",
        "ABAC repository authorization",
        "A legacy AcrPull assignment cannot authorize the targeted repository.",
        "abac",
        Environment.staging,
    ),
    Scenario(
        "healthy",
        "Healthy development",
        "A complete development configuration with a scoped ACR pull role.",
        "healthy",
    ),
    Scenario(
        "identity",
        "Incorrect identity assignment",
        "The Container App attaches a different identity.",
        "identity",
    ),
    Scenario("ownership", "Missing ownership tags", "The resource has no business owner tag.", "ownership"),
    Scenario("cost-center", "Missing cost-center tag", "The cost allocation tag was omitted.", "cost"),
    Scenario(
        "ingress",
        "Unsafe ingress",
        "A workload handling restricted data requests external ingress.",
        "ingress",
    ),
    Scenario(
        "probes",
        "Missing health probes",
        "The application has a liveness probe and lacks startup and readiness probes.",
        "probes",
    ),
    Scenario(
        "monitoring", "Missing monitoring", "The required Log Analytics destination is missing.", "monitoring"
    ),
    Scenario(
        "production",
        "Production approval pending",
        "The infrastructure checks pass while simulated production review is pending.",
        "approval",
        Environment.production,
    ),
    Scenario(
        "rollback",
        "Failed application revision",
        "Health verification failed. Restore traffic to the previous healthy revision.",
        "rollback",
        Environment.staging,
    ),
    Scenario(
        "incomplete",
        "Incomplete registry evidence",
        "Assignment evidence is unavailable and readiness remains unknown.",
        "unknown",
    ),
)
SCENARIO_BY_ID = {scenario.id: scenario for scenario in SCENARIOS}


class EvidenceAdapter(Protocol):
    def inspect(self, request: Request, scenario: Scenario | None) -> ResourceEvidence: ...


class SimulatedAzureAdapter:
    def inspect(self, request: Request, scenario: Scenario | None) -> ResourceEvidence:
        issue = scenario.issue if scenario else "custom"
        prefix = resource_prefix(request)
        known_identity = request.identity == default_request(request.environment).identity
        identity_id = f"{prefix}/Microsoft.ManagedIdentity/userAssignedIdentities/{request.identity}"
        principal = f"00000000-0000-4000-8000-00000000000{list(Environment).index(request.environment) + 2}"
        known_registry = request.registry == default_request(request.environment).registry
        registry_id = f"{prefix}/Microsoft.ContainerRegistry/registries/{request.registry.split('.')[0]}"
        mode = "RBAC + ABAC" if issue == "abac" else "RBAC"
        assigned_role = "AcrPull" if issue == "abac" else PULL_ROLES[mode].name
        assignments = [RoleAssignment(principal_id=principal, scope=registry_id, role=assigned_role)]
        if issue in ("pull", "custom") or not known_identity:
            assignments = []
        tags = dict(
            zip(
                OWNERSHIP_TAGS,
                (request.environment, request.owner, request.team, request.classification),
                strict=True,
            )
        )
        if issue != "ownership":
            tags["owner"] = request.owner
        else:
            tags.pop("owner")
        if issue != "cost" and request.cost_center:
            tags["cost-center"] = request.cost_center
        other_identity = f"{prefix}/Microsoft.ManagedIdentity/userAssignedIdentities/id-shared-tools"
        return ResourceEvidence(
            source=Source.simulated,
            description="Local Azure resource snapshot",
            registry_id=registry_id if known_registry else None,
            registry_mode=mode if known_registry else None,
            arm_tokens=True if known_registry else None,
            identity=Identity(resource_id=identity_id, principal_id=principal) if known_identity else None,
            attached_identities=[other_identity]
            if issue == "identity"
            else [identity_id]
            if known_identity
            else [],
            registry_identity=identity_id if known_identity and known_registry else None,
            assignments=assignments if known_registry and issue != "unknown" else None,
            tags=tags,
            probes=["Liveness"] if issue == "probes" else ["Startup", "Readiness", "Liveness"],
            workspace=None if issue == "monitoring" else f"law-cb-{request.environment}",
            inline_secret_fields=[],
            approved=False,
            private_network=True,
            private_dns=True,
        )


def scenario_request(scenario: Scenario) -> Request:
    if scenario.issue == "healthy":
        return default_request(
            scenario.environment,
            app_name="document-indexer",
            display_name="Document Indexer",
            identity="id-policy-dev",
            repository="platform/document-indexer",
        )
    if scenario.issue == "ingress":
        return default_request(scenario.environment, ingress="external", classification="restricted")
    return default_request(scenario.environment)


def failed_revisions() -> list[Revision]:
    return [
        Revision(name="policy-assistant--6f12b8a", health="Healthy", traffic=90),
        Revision(name="policy-assistant--9c723ea", health="Unhealthy", traffic=10),
    ]
