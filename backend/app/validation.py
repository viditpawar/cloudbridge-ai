from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from .models import Finding, Report, Request, ResourceEvidence, Source, Status
from .policy import OWNERSHIP_TAGS, POLICIES, SIZES
from .registry import DIGEST, PULL_ROLES, REPOSITORY, TAG, image_reference, relevant_assignments, same_id


@dataclass(frozen=True)
class Check:
    status: Status
    explanation: str
    evidence: dict[str, str]


Evaluator = Callable[[Request, ResourceEvidence], Check]


@dataclass(frozen=True)
class Rule:
    id: str
    name: str
    category: str
    remediation: str
    evaluate: Evaluator
    privileged: bool = False
    config_only: bool = False
    severity: Literal["blocking", "advisory"] = "blocking"

    def run(self, request: Request, resources: ResourceEvidence) -> Finding:
        check = self.evaluate(request, resources)
        return Finding(
            id=self.id,
            name=self.name,
            category=self.category,
            status=check.status,
            severity=self.severity,
            explanation=check.explanation,
            evidence=check.evidence,
            remediation=self.remediation,
            privileged_approval=self.privileged,
            source=Source.configuration if self.config_only else resources.source,
            evidence_source="Deployment request and example environment policy"
            if self.config_only
            else resources.description,
        )


def decide(condition: bool | None, success: str, failure: str, **evidence: str) -> Check:
    if condition is None:
        return Check(
            Status.unknown,
            "Required evidence is incomplete. Confirm the configuration before proceeding.",
            evidence,
        )
    return Check(Status.passed if condition else Status.failed, success if condition else failure, evidence)


def identity_exists(request, evidence):
    present = bool(evidence.identity) if evidence.identity_inventory_complete else None
    return decide(
        present,
        "The requested user-assigned identity exists.",
        "The requested user-assigned identity is absent from the inventory.",
        identity=request.identity,
        resource=evidence.identity.resource_id if evidence.identity else "Unavailable",
    )


def identity_attached(request, evidence):
    attached = evidence.attached_identities
    match = (
        any(same_id(item, evidence.identity.resource_id) for item in attached)
        if attached is not None and evidence.identity
        else None
    )
    return decide(
        match,
        "The Container App has the requested identity attached.",
        "The Container App does not attach the requested identity.",
        expected=request.identity,
        attached=", ".join(attached or []) or "None recorded",
    )


def registry_auth(request, evidence):
    match = (
        same_id(evidence.identity.resource_id, evidence.registry_identity)
        if evidence.registry_configuration_known and evidence.identity
        else None
    )
    return decide(
        match,
        "ACR authentication references the requested identity.",
        "The registry configuration uses a different identity or has no identity set.",
        registry=request.registry,
        expected=request.identity,
        configured=evidence.registry_identity or "None recorded",
    )


def registry_pull(request, evidence):
    role = PULL_ROLES.get(evidence.registry_mode)
    assignments = relevant_assignments(evidence)
    known = role and evidence.identity and evidence.registry_id and evidence.assignments is not None
    result = None
    if known:
        matching = [item for item in assignments if item.role in (role.name, role.id)]
        if any(
            item.condition_supported
            and (
                item.repository is None
                or evidence.registry_mode == "RBAC + ABAC"
                and item.repository.casefold() == request.repository.casefold()
            )
            for item in matching
        ):
            result = True
        elif not any(not item.condition_supported for item in matching):
            result = False
    return decide(
        result,
        "The managed identity has pull access for this image.",
        "The managed identity is missing a compatible pull assignment for this repository. "
        "Azure Container Apps would be unable to authenticate and pull this private image.",
        identity=request.identity,
        registry=request.registry,
        repository=request.repository,
        role=role.name if role else "Unknown",
        scope=evidence.registry_id or "Unavailable",
        assignments=", ".join(item.role for item in assignments) or "None recorded",
    )


def registry_mode(request, evidence):
    return decide(
        evidence.arm_tokens if evidence.registry_mode else None,
        "The registry mode is known and allows ARM audience tokens required for managed identity pulls.",
        "The registry blocks ARM audience tokens required by Azure Container Apps.",
        mode=evidence.registry_mode or "Unavailable",
        arm_audience=str(evidence.arm_tokens),
        expected_role=PULL_ROLES[evidence.registry_mode].name if evidence.registry_mode else "Unknown",
    )


def oci_image(request, _):
    immutable = bool(DIGEST.fullmatch(request.reference))
    valid = bool(REPOSITORY.fullmatch(request.repository)) and (
        immutable
        or (not POLICIES[request.environment].immutable_image and bool(TAG.fullmatch(request.reference)))
    )
    if valid and request.reference == "latest":
        return Check(
            Status.warning,
            "The latest tag is mutable and may resolve to different image content.",
            {"image": image_reference(request)},
        )
    return decide(
        valid,
        "The image reference matches the environment policy.",
        "Use a valid lowercase OCI repository and an image tag or SHA-256 digest. Staging and production require a digest.",
        image=image_reference(request),
    )


def ownership(request, evidence):
    expected = dict(
        zip(
            OWNERSHIP_TAGS,
            (request.environment, request.owner, request.team, request.classification),
            strict=True,
        )
    )
    return decide(
        None
        if evidence.tags is None
        else all(evidence.tags.get(key) == value for key, value in expected.items()),
        "Ownership, classification, and environment tags match the request.",
        "One or more required tags are absent or conflict with the deployment request.",
        required=", ".join(OWNERSHIP_TAGS),
        present=", ".join(evidence.tags or {}) or "None recorded",
    )


def cost_center(request, evidence):
    valid = (
        bool(evidence.tags.get("cost-center") == request.cost_center and request.cost_center)
        if evidence.tags is not None
        else None
    )
    return decide(
        valid,
        "The cost-center tag matches the request.",
        "The cost-center tag is missing or mismatched.",
        configured=(evidence.tags or {}).get("cost-center", "None recorded"),
    )


def ingress(request, _):
    return decide(
        request.ingress != "external" or request.classification == "public",
        "Ingress exposure matches the declared data classification.",
        "External ingress is limited to public data under this policy.",
        ingress=request.ingress,
        classification=request.classification,
    )


def probes(_, evidence):
    return decide(
        None if evidence.probes is None else {"Startup", "Readiness", "Liveness"}.issubset(evidence.probes),
        "Startup, readiness, and liveness probes are configured.",
        "The probe configuration is missing required health checks.",
        configured=", ".join(evidence.probes or []) or "None recorded",
    )


def monitoring(request, evidence):
    required = request.monitoring_required or request.environment != "development"
    if not required:
        return Check(
            Status.na,
            "Monitoring was waived for this development request.",
            {"environment": request.environment},
        )
    return decide(
        bool(evidence.workspace) if evidence.monitoring_known else None,
        "The deployment includes a Log Analytics destination.",
        "No Log Analytics destination is configured.",
        workspace=evidence.workspace or "None recorded",
    )


def secrets(_, evidence):
    return decide(
        None if evidence.inline_secret_fields is None else not evidence.inline_secret_fields,
        "The inspected configuration contains no inline secret fields.",
        "Inline credentials were detected. Use managed identity or managed secret references.",
        field_count=str(len(evidence.inline_secret_fields))
        if evidence.inline_secret_fields is not None
        else "Unknown",
    )


def approval(request, evidence):
    if not POLICIES[request.environment].requires_review:
        return Check(
            Status.na,
            "This environment does not require production review.",
            {"environment": request.environment},
        )
    return decide(
        evidence.approved,
        "The simulated approval record is present.",
        "Production is awaiting central Cloud Engineering approval.",
        environment=request.environment,
    )


def network(request, evidence):
    if request.classification != "restricted" and request.environment != "production":
        return Check(
            Status.na, "This request does not require private network evidence.", {"ingress": request.ingress}
        )
    settings = (evidence.private_network, evidence.private_dns)
    valid = False if False in settings else None if None in settings else True
    return decide(
        valid,
        "Private networking and DNS are documented in the supplied evidence.",
        "Private routing or private DNS configuration is missing.",
        private_network=str(evidence.private_network),
        private_dns=str(evidence.private_dns),
    )


def capacity(request, _):
    policy = POLICIES[request.environment]
    return decide(
        SIZES.get(request.cpu) == request.memory_gib
        and request.cpu <= policy.max_cpu
        and policy.min_replicas <= request.min_replicas <= request.max_replicas <= policy.max_replicas,
        "Compute and scaling fit the environment capacity limits.",
        "Select an ACA Consumption CPU/memory pair and replicas within the environment limits.",
        requested=f"{request.cpu:g} vCPU / {request.memory_gib:g} GiB; {request.min_replicas}–{request.max_replicas} replicas",
        allowed=f"Up to {policy.max_cpu:g} vCPU; {policy.min_replicas}–{policy.max_replicas} replicas",
    )


RULES = (
    Rule(
        "IDENTITY-001",
        "Managed identity exists",
        "Identity",
        "Create or select an approved user-assigned identity.",
        identity_exists,
        True,
    ),
    Rule(
        "IDENTITY-002",
        "Managed identity attachment",
        "Identity",
        "Attach the intended identity to the Container App.",
        identity_attached,
        True,
    ),
    Rule(
        "ACR-001",
        "Registry authentication identity",
        "Registry",
        "Set configuration.registries[].identity to the attached identity resource ID.",
        registry_auth,
        True,
    ),
    Rule(
        "ACR-002",
        "Registry pull authorization",
        "Registry",
        "Request the mode-appropriate pull role at registry scope. For ABAC, constrain it to this repository.",
        registry_pull,
        True,
    ),
    Rule(
        "ACR-003",
        "Registry permission mode and tokens",
        "Registry",
        "Confirm the registry permission mode and enable ARM audience tokens through Cloud Engineering.",
        registry_mode,
        True,
    ),
    Rule(
        "IMAGE-001",
        "Container image reference",
        "Container",
        "Use a valid tag in development or pin the image digest. Confirm publication separately.",
        oci_image,
        config_only=True,
    ),
    Rule(
        "TAGS-001",
        "Environment and ownership tags",
        "Governance",
        "Set environment, owner, team, and classification tags.",
        ownership,
    ),
    Rule(
        "TAGS-002",
        "Cost-center tag",
        "Governance",
        "Set the approved cost-center value on the resource and request.",
        cost_center,
    ),
    Rule(
        "NET-001",
        "Ingress and data classification",
        "Networking",
        "Use internal or disabled ingress for non-public data.",
        ingress,
        True,
        True,
    ),
    Rule(
        "HEALTH-001",
        "Required health probes",
        "Reliability",
        "Configure Startup, Liveness, and Readiness probes.",
        probes,
    ),
    Rule(
        "MON-001",
        "Monitoring and logging",
        "Reliability",
        "Configure an approved Log Analytics destination.",
        monitoring,
    ),
    Rule(
        "SEC-001",
        "Secretless configuration",
        "Security",
        "Replace inline credentials with managed identity or Key Vault references.",
        secrets,
        True,
    ),
    Rule(
        "GOV-001",
        "Production approval",
        "Governance",
        "Submit the release for central Cloud Engineering review.",
        approval,
        True,
    ),
    Rule(
        "NET-002",
        "Private networking and DNS",
        "Networking",
        "Confirm approved VNet integration, routing, private endpoints and DNS.",
        network,
        True,
    ),
    Rule(
        "CAP-001",
        "Compute and replicas",
        "Capacity",
        "Choose a supported Consumption size and policy-compliant replica counts.",
        capacity,
        config_only=True,
    ),
)


def validate(request: Request, evidence: ResourceEvidence) -> Report:
    findings = [rule.run(request, evidence) for rule in RULES]
    blockers = [
        finding
        for finding in findings
        if finding.severity == "blocking" and finding.status in (Status.failed, Status.unknown)
    ]
    if not blockers:
        outcome = "ready"
    elif all(finding.id == "GOV-001" for finding in blockers):
        outcome = "review"
    else:
        outcome = "blocked"
    return Report(
        outcome=outcome,
        findings=findings,
        blocking=len(blockers),
        passed=sum(item.status == Status.passed for item in findings),
        warnings=sum(item.status == Status.warning for item in findings),
    )
