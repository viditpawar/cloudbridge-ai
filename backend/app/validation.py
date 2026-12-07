from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from .comparison import compare
from .fixtures import OIDC_AUDIENCE, OIDC_ISSUER, federation_subject
from .models import Finding, Report, Request, ResourceEvidence, Source, Status
from .policy import OWNERSHIP_TAGS, POLICIES, SIZES
from .registry import (
    DIGEST,
    PULL_ROLES,
    REPOSITORY,
    TAG,
    classify_pull,
    identity_name,
    image_reference,
    registry_matches,
    relevant_assignments,
    same_id,
)


@dataclass(frozen=True)
class Check:
    status: Status
    explanation: str
    evidence: dict[str, str]
    diagnostic_code: str | None = None
    remediation: str | None = None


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
            remediation=check.remediation or self.remediation,
            diagnostic_code=check.diagnostic_code,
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
    found = identity_name(evidence) == request.identity
    present = True if found else False if evidence.identity_inventory_complete else None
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
        if attached is not None and identity_name(evidence) == request.identity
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
        if evidence.registry_configuration_known
        and identity_name(evidence) == request.identity
        and registry_matches(request, evidence) is True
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


PULL_DIAGNOSTICS = {
    "pull_grant_configured": (
        Status.passed,
        "A compatible assignment grants repository pull in the snapshot.",
        None,
    ),
    "pull_role_missing": (Status.failed, "The identity is missing a pull role at this registry.", None),
    "role_mode_mismatch": (
        Status.failed,
        "The assigned role is incompatible with the observed registry permission mode.",
        None,
    ),
    "repository_condition_mismatch": (
        Status.failed,
        "The existing grant does not cover this repository.",
        "Review the existing condition. Prepare a Reader grant limited to the requested repository, or correct the intended condition.",
    ),
    "repository_condition_unknown": (
        Status.unknown,
        "An applicable role has a condition this snapshot cannot evaluate.",
        "Review the existing ABAC condition for the requested repository before changing roles.",
    ),
    "inherited_grant_unresolved": (
        Status.unknown,
        "The snapshot contains an ancestor-scope role whose effective access is unresolved.",
        "Review inherited role eligibility, conditions, and deny assignments before changing permissions.",
    ),
    "effective_role_unresolved": (
        Status.unknown,
        "The snapshot includes a role whose effective data-plane permissions are unresolved.",
        "Inspect the role definition and effective repository access before changing permissions.",
    ),
    "permission_mode_unknown": (Status.unknown, "The registry permission mode is unavailable.", None),
    "registry_target_unconfirmed": (
        Status.unknown,
        "The evidence does not identify the requested registry.",
        None,
    ),
    "assignment_evidence_unknown": (
        Status.unknown,
        "Pull role evidence is incomplete for the requested identity.",
        None,
    ),
}


def registry_pull(request, evidence):
    access = classify_pull(request, evidence)
    status, explanation, remediation = PULL_DIAGNOSTICS[access.code]
    role = PULL_ROLES.get(evidence.registry_mode)
    assignments = relevant_assignments(evidence)
    return Check(
        status,
        explanation,
        {
            "identity": request.identity,
            "registry": request.registry,
            "repository": request.repository,
            "registry_mode": evidence.registry_mode or "Unknown",
            "required_role": role.name if role else "Unknown",
            "scope": evidence.registry_id or "Unavailable",
            "observed_assignments": ", ".join(
                f"{item.role} ({item.repository or 'registry scope'})" for item in assignments
            )
            or ("None recorded" if evidence.assignments is not None else "Unknown"),
        },
        access.code,
        remediation,
    )


def registry_authentication(request, evidence):
    tokens = evidence.arm_tokens if registry_matches(request, evidence) else None
    check = decide(
        tokens,
        "The registry accepts ARM audience tokens for managed identity image pulls.",
        "The registry rejects the ARM audience tokens used by Container Apps for managed identity image pulls.",
        arm_audience=str(tokens) if tokens is not None else "Unknown",
    )
    return Check(
        check.status, check.explanation, check.evidence, "arm_audience_disabled" if tokens is False else None
    )


def manifest_available(request, evidence):
    if not REPOSITORY.fullmatch(request.repository) or not (
        DIGEST.fullmatch(request.reference) or TAG.fullmatch(request.reference)
    ):
        return Check(Status.na, "Correct the image reference before checking availability.", {})
    inventory = evidence.registry_diagnostics.manifests
    refs = (
        inventory.get(request.repository)
        if inventory is not None and registry_matches(request, evidence)
        else None
    )
    present = request.reference in refs if refs is not None else None
    kind = "digest" if DIGEST.fullmatch(request.reference) else "tag"
    check = decide(
        present,
        f"The captured inventory contains the requested {kind}.",
        f"The requested {kind} is absent from this repository's captured manifest inventory.",
        image=image_reference(request),
        reference_kind=kind,
    )
    return Check(
        check.status,
        check.explanation,
        check.evidence,
        f"manifest_{kind}_missing" if present is False else None,
    )


def propagation(request, evidence):
    access = classify_pull(request, evidence)
    if not access.matches:
        return Check(
            Status.na, "A compatible pull assignment must be identified before checking propagation.", {}
        )
    observed = [item.propagated for item in access.matches]
    state = True if True in observed else None if None in observed else False
    check = decide(
        state,
        "At least one applicable grant is marked effective in the snapshot.",
        "The applicable role assignment has not propagated in the simulated snapshot.",
        applicable_grants=str(len(observed)),
        propagation="Effective" if state else "Unknown" if state is None else "Pending",
    )
    return Check(
        check.status,
        check.explanation,
        check.evidence,
        "role_propagation_pending" if state is False else None,
    )


def firewall(request, evidence):
    diagnostic = evidence.registry_diagnostics
    path = diagnostic.path if registry_matches(request, evidence) else None
    if path == "private":
        return Check(
            Status.na,
            "The private endpoint route is evaluated separately from the public registry firewall.",
            {},
        )
    allowed = diagnostic.firewall_allows_pull if path == "public" else None
    check = decide(
        allowed,
        "The snapshot allows the Container Apps path through the registry firewall.",
        "The registry firewall denies the observed public pull path.",
        network_path=path or "Unknown",
    )
    return Check(
        check.status, check.explanation, check.evidence, "firewall_denied" if allowed is False else None
    )


def private_endpoint(request, evidence):
    diagnostic = evidence.registry_diagnostics
    path = diagnostic.path if registry_matches(request, evidence) else None
    if path == "public":
        return Check(Status.na, "The captured registry pull path uses its public endpoint.", {})
    connected = diagnostic.private_endpoint_connected if path == "private" else None
    reachable = diagnostic.private_endpoint_reachable if path == "private" else None
    endpoint_ok = (
        False if False in (connected, reachable) else None if None in (connected, reachable) else True
    )
    check = decide(
        endpoint_ok,
        "The snapshot records both a connected endpoint and a reachable private workload path.",
        "The registry private endpoint is disconnected or unreachable in the snapshot.",
        network_path=path or "Unknown",
        endpoint_connection=str(connected) if connected is not None else "Unknown",
        workload_route=str(reachable) if reachable is not None else "Unknown",
    )
    return Check(
        check.status,
        check.explanation,
        check.evidence,
        "private_endpoint_unavailable" if endpoint_ok is False else None,
    )


def registry_dns(request, evidence):
    diagnostic = evidence.registry_diagnostics
    login = diagnostic.login_dns_resolves if registry_matches(request, evidence) else None
    data = diagnostic.data_dns_resolves if registry_matches(request, evidence) else None
    resolution = False if False in (login, data) else None if None in (login, data) else True
    check = decide(
        resolution,
        "The snapshot records DNS resolution for the login and layer-download endpoints.",
        "DNS resolution failed for the registry login or layer-download endpoint in the snapshot.",
        login_endpoint=str(login) if login is not None else "Unknown",
        layer_download_endpoint=str(data) if data is not None else "Unknown",
    )
    return Check(
        check.status,
        check.explanation,
        check.evidence,
        "registry_dns_failure" if resolution is False else None,
    )


def deployment_target(request, evidence):
    rows = [
        item
        for item in compare(request, evidence)
        if item["id"] in {"application", "environment", "region", "ingress", "registry"}
    ]
    drift = any(item["status"] == "Drift" for item in rows)
    complete = all(item["status"] != "Unknown" for item in rows)
    return decide(
        False if drift else True if complete else None,
        "The observed deployment target matches the request.",
        "The observed deployment target differs from the request.",
        **{item["label"]: item["desired"] + " → " + item["observed"] for item in rows},
    )


def federation(request, evidence):
    observed = evidence.federation
    expected = (OIDC_ISSUER, federation_subject(request.environment), OIDC_AUDIENCE)
    values = (observed.issuer, observed.subject, observed.audience) if observed else (None, None, None)
    compared = [
        actual == wanted if actual is not None else None
        for actual, wanted in zip(values, expected, strict=True)
    ]
    state = False if False in compared else None if None in compared else True
    check = decide(
        state,
        "The simulated federation settings match the protected release environment.",
        "The simulated OIDC issuer, environment subject, or audience differs from the release configuration.",
        issuer=values[0] or "Unknown",
        subject=values[1] or "Unknown",
        audience=values[2] or "Unknown",
    )
    if check.status == Status.failed:
        return Check(Status.warning, check.explanation, check.evidence, "oidc_configuration_mismatch")
    return check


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
        "Managed identity token acceptance",
        "Registry",
        "Confirm the ARM token audience policy through Cloud Engineering.",
        registry_authentication,
        True,
    ),
    Rule(
        "ACR-004",
        "Registry image availability",
        "Registry",
        "Publish or select the exact tag or digest in the authorized repository.",
        manifest_available,
    ),
    Rule(
        "ACR-005",
        "Pull role propagation",
        "Registry",
        "Allow the existing grant to propagate and recheck effective access before granting another role.",
        propagation,
    ),
    Rule(
        "ACR-006",
        "Registry firewall",
        "Networking",
        "Review the approved workload egress or a private endpoint. Preserve the registry network boundary.",
        firewall,
        True,
    ),
    Rule(
        "ACR-007",
        "Registry private endpoint",
        "Networking",
        "Confirm endpoint approval and workload subnet routing to the private endpoint.",
        private_endpoint,
        True,
    ),
    Rule(
        "ACR-008",
        "Registry endpoint DNS",
        "Networking",
        "Check login and regional data endpoint DNS from the workload network, including Private DNS zone links.",
        registry_dns,
        True,
    ),
    Rule(
        "DRIFT-001",
        "Deployment target drift",
        "Governance",
        "Reconcile the approved target or replace the snapshot with evidence for the intended workload.",
        deployment_target,
    ),
    Rule(
        "OIDC-001",
        "GitHub environment federation",
        "Identity",
        "Review the protected environment's issuer, exact environment-bound subject and audience before cloud use.",
        federation,
        True,
        severity="advisory",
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
