from dataclasses import dataclass

from .models import Environment


@dataclass(frozen=True)
class EnvironmentPolicy:
    min_replicas: int
    max_replicas: int
    max_cpu: float
    requires_review: bool
    immutable_image: bool


POLICIES = {
    Environment.development: EnvironmentPolicy(0, 3, 1, False, False),
    Environment.staging: EnvironmentPolicy(1, 5, 2, False, True),
    Environment.production: EnvironmentPolicy(2, 10, 4, True, True),
}

# ACA Consumption CPU and memory combinations, in vCPU and GiB.
SIZES = {cpu / 4: cpu / 2 for cpu in range(1, 17)}
OWNERSHIP_TAGS = ("environment", "owner", "team", "classification")
RESPONSIBILITIES = {
    "AI engineering": "Application code, workload requirements, and health endpoints.",
    "Cloud engineer": "Infrastructure configuration, readiness checks, and rollout support.",
    "Central Cloud Engineering": "Environment standards, privileged changes, and production review.",
    "Security": "Security policy, exceptions, and incident escalation.",
    "MLOps": "Model operations, telemetry, and runtime ownership.",
}
