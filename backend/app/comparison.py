from .models import Request, ResourceEvidence
from .registry import identity_name


def compare(request: Request, evidence: ResourceEvidence) -> list[dict[str, str]]:
    target = evidence.target
    tags = evidence.tags
    diagnostics = evidence.registry_diagnostics
    fields = (
        ("application", "Container App", request.app_name, target.app_name if target else None),
        ("environment", "Environment", request.environment, target.environment if target else None),
        ("region", "Azure region", request.region, target.region if target else None),
        ("ingress", "Application ingress", request.ingress, target.ingress if target else None),
        ("registry", "Registry login server", request.registry, evidence.registry_login),
        ("identity", "Managed identity", request.identity, identity_name(evidence)),
        ("repository", "Deployed repository", request.repository, target.repository if target else None),
        ("reference", "Deployed image reference", request.reference, target.reference if target else None),
        ("owner", "Owner tag", request.owner, tags.get("owner", "") if tags is not None else None),
        ("team", "Team tag", request.team, tags.get("team", "") if tags is not None else None),
        (
            "cost_center",
            "Cost center tag",
            request.cost_center,
            tags.get("cost-center", "") if tags is not None else None,
        ),
        (
            "classification",
            "Classification tag",
            request.classification,
            tags.get("classification", "") if tags is not None else None,
        ),
        ("login_dns", "Registry login DNS", "Resolves", dns_observation(diagnostics.login_dns_resolves)),
        ("data_dns", "Registry data DNS", "Resolves", dns_observation(diagnostics.data_dns_resolves)),
    )
    return [
        {
            "id": key,
            "label": label,
            "desired": desired or "Missing",
            "observed": "Unknown" if observed is None else observed or "Missing",
            "status": "Unknown" if observed is None else "Matches" if desired == observed else "Drift",
        }
        for key, label, desired, observed in fields
    ]


def dns_observation(resolves: bool | None) -> str | None:
    if resolves is None:
        return None
    return "Resolves" if resolves else "Unresolved"
