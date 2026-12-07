from .models import Request
from .registry import DIGEST, REPOSITORY, TAG

SCHEMA = "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#"


def deployment_parameters(request: Request) -> dict:
    if not REPOSITORY.fullmatch(request.repository) or not (
        DIGEST.fullmatch(request.reference) or TAG.fullmatch(request.reference)
    ):
        raise ValueError("Correct the image reference before generating parameters")
    registry = request.registry.split(".")[0]
    environment = request.environment.value
    tags = {
        "environment": environment,
        "owner": request.owner,
        "team": request.team,
        "classification": request.classification,
        "cost-center": request.cost_center,
    }
    values = {
        "appName": request.app_name,
        "environment": environment,
        "location": request.region,
        "registryName": registry,
        "identityName": request.identity,
        "managedEnvironmentName": f"cae-cb-{environment}",
        "repository": request.repository,
        "imageReference": request.reference,
        "cpu": f"{request.cpu:g}",
        "memory": f"{request.memory_gib:g}Gi",
        "minReplicas": request.min_replicas,
        "maxReplicas": request.max_replicas,
        "ingress": request.ingress,
        "revisionSuffix": "",
        "stableRevision": "",
        "tags": tags,
    }
    return {
        "$schema": SCHEMA,
        "contentVersion": "1.0.0.0",
        "parameters": {key: {"value": value} for key, value in values.items()},
    }
