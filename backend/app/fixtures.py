"""Independent synthetic Azure observations keyed by environment and fixture."""

from .models import (
    Environment,
    FederationEvidence,
    Identity,
    ObservedTarget,
    RegistryDiagnostics,
    ResourceEvidence,
    RoleAssignment,
    Source,
)

SUBSCRIPTION = "00000000-0000-4000-8000-000000000001"
REGISTRIES = {
    Environment.development: ("dev", "00000000-0000-4000-8000-000000000002", "RBAC"),
    Environment.staging: ("sta", "00000000-0000-4000-8000-000000000003", "RBAC + ABAC"),
    Environment.production: ("pro", "00000000-0000-4000-8000-000000000004", "RBAC + ABAC"),
}
POLICY_REPOSITORY = "healthcare/policy-assistant"
INDEXER_REPOSITORY = "platform/document-indexer"
FIXTURE_TAG = "git-6f12b8a"
FIXTURE_DIGEST = "sha256:" + "06" * 32
OIDC_ISSUER = "https://token.actions.githubusercontent.com"
OIDC_AUDIENCE = "api://AzureADTokenExchange"
OIDC_REPOSITORY = "viditpawar/cloudbridge-ai"


def federation_subject(environment: Environment) -> str:
    return f"repo:{OIDC_REPOSITORY}:environment:{environment}"


def fixture_snapshot(environment: Environment, issue: str) -> ResourceEvidence:
    suffix, principal, mode = REGISTRIES[environment]
    if issue == "condition":
        mode = "RBAC + ABAC"
    prefix = f"/subscriptions/{SUBSCRIPTION}/resourceGroups/rg-cb-{environment}/providers"
    identity = f"{prefix}/Microsoft.ManagedIdentity/userAssignedIdentities/id-policy-{suffix}"
    other_identity = f"{prefix}/Microsoft.ManagedIdentity/userAssignedIdentities/id-shared-tools"
    registry = f"crcloudbridge{suffix}"
    registry_id = f"{prefix}/Microsoft.ContainerRegistry/registries/{registry}"
    app, repository = (
        ("document-indexer", INDEXER_REPOSITORY)
        if issue == "healthy"
        else ("policy-assistant", POLICY_REPOSITORY)
    )
    role = "Container Registry Repository Reader" if mode == "RBAC + ABAC" and issue != "abac" else "AcrPull"
    scope = (
        "healthcare/another-workload" if issue == "condition" else repository if role != "AcrPull" else None
    )
    assignments = [
        RoleAssignment(
            principal_id=principal,
            scope=registry_id,
            role=role,
            repository=scope,
            propagated=issue != "propagation",
        )
    ]
    if issue in {"custom", "pull"}:
        assignments = []
    if issue == "unknown":
        assignments = None

    tags = {
        "environment": environment.value,
        "team": "Applied AI",
        "owner": "Clinical Platforms",
        "classification": "restricted" if issue == "ingress" else "internal",
        "cost-center": "CC-1042",
    }
    if issue in {"drift", "ownership"}:
        tags.pop("owner")
    if issue == "cost":
        tags.pop("cost-center")

    ref = FIXTURE_TAG if environment == Environment.development else FIXTURE_DIGEST
    private_path = environment != Environment.development or issue in {"private-endpoint", "dns", "drift"}
    return ResourceEvidence(
        source=Source.simulated,
        description="Local Azure resource snapshot",
        registry_login=f"{registry}.azurecr.io",
        registry_id=registry_id,
        registry_mode=mode,
        arm_tokens=issue != "auth",
        identity=Identity(resource_id=identity, principal_id=principal),
        identity_inventory_complete=True,
        attached_identities=[other_identity] if issue == "identity" else [identity],
        registry_identity=identity,
        registry_configuration_known=True,
        assignments=assignments,
        assignments_complete=issue != "unknown",
        tags=tags,
        probes=["Liveness"] if issue == "probes" else ["Startup", "Readiness", "Liveness"],
        workspace=None if issue == "monitoring" else f"law-cb-{environment}",
        monitoring_known=True,
        inline_secret_fields=[],
        approved=False,
        private_network=True,
        private_dns=None if issue == "drift" else True,
        target=ObservedTarget(
            app_name=app,
            environment=environment,
            region="centralus" if issue == "drift" else "eastus2",
            ingress="external" if issue == "ingress" else "internal",
            repository=repository,
            reference=ref,
        ),
        registry_diagnostics=RegistryDiagnostics(
            manifests={repository: [] if issue == "manifest" else [FIXTURE_TAG, FIXTURE_DIGEST]},
            path="private" if private_path else "public",
            firewall_allows_pull=None if private_path else issue != "firewall",
            private_endpoint_connected=(issue != "private-endpoint") if private_path else None,
            private_endpoint_reachable=True if private_path and issue != "private-endpoint" else None,
            login_dns_resolves=True,
            data_dns_resolves=None if issue == "drift" else issue != "dns",
        ),
        federation=FederationEvidence(
            issuer=OIDC_ISSUER,
            subject=federation_subject(environment),
            audience=OIDC_AUDIENCE,
        ),
    )
