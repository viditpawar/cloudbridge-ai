from dataclasses import dataclass
from typing import Protocol

from .fixtures import fixture_snapshot
from .models import Environment, Request, ResourceEvidence, Revision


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
    Scenario(
        "drift",
        "Configuration drift",
        "The snapshot has a different region, no owner tag, and incomplete DNS evidence.",
        "drift",
    ),
    Scenario(
        "acr-conditions",
        "ABAC condition excludes repository",
        "The existing reader covers a different repository.",
        "condition",
    ),
    Scenario(
        "acr-authentication",
        "ARM audience tokens disabled",
        "The registry configuration blocks the managed identity token audience.",
        "auth",
    ),
    Scenario(
        "acr-manifest",
        "Image manifest missing",
        "The captured image inventory does not contain the requested digest.",
        "manifest",
        Environment.staging,
    ),
    Scenario(
        "acr-propagation",
        "ACR role propagation pending",
        "The assignment is present, but its grant has not propagated in the simulation.",
        "propagation",
    ),
    Scenario(
        "acr-firewall",
        "Registry firewall denies pull",
        "The public registry path denies traffic from the Container Apps workload.",
        "firewall",
    ),
    Scenario(
        "acr-private-endpoint",
        "Private endpoint disconnected",
        "The registry is configured for Private Link, but the endpoint is disconnected.",
        "private-endpoint",
        Environment.staging,
    ),
    Scenario(
        "acr-dns",
        "Private data endpoint DNS fails",
        "The registry login address resolves, but layer download DNS fails.",
        "dns",
        Environment.staging,
    ),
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
        if scenario:
            return fixture_snapshot(scenario.environment, scenario.issue)
        return fixture_snapshot(request.environment, "custom")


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
