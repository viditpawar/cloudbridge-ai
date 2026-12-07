import pytest
from pydantic import ValidationError

from backend.app.adapters import (
    SCENARIO_BY_ID,
    SCENARIOS,
    SimulatedAzureAdapter,
    default_request,
    scenario_request,
)
from backend.app.models import Request, RoleAssignment, Status
from backend.app.registry import ACR_PULL, REPOSITORY_READER
from backend.app.remediation import apply_proposal, proposal_for
from backend.app.validation import RULES, validate


@pytest.fixture
def healthy():
    scenario = SCENARIO_BY_ID["healthy"]
    request = scenario_request(scenario)
    evidence = SimulatedAzureAdapter().inspect(request, scenario)
    return request, evidence


def get(report, key):
    return next(finding for finding in report.findings if finding.id == key)


def test_valid_request_and_report(healthy):
    request, evidence = healthy
    assert Request.model_validate(request.model_dump()) == request
    report = validate(request, evidence)
    assert report.outcome == "ready"
    assert len(report.findings) == len(RULES) == 22
    assert len({item.id for item in report.findings}) == 22
    assert get(report, "IMAGE-001").source == "configuration-derived"
    assert get(report, "ACR-002").source == "simulated"


@pytest.mark.parametrize(
    "changes",
    [
        {"app_name": "Invalid Name"},
        {"registry": "untrusted.example.com"},
        {"max_replicas": 0},
        {"min_replicas": 4, "max_replicas": 3},
        {"owner": "   "},
        {"cpu": 0},
        {"unknown": True},
    ],
)
def test_invalid_request(changes):
    with pytest.raises(ValidationError):
        Request.model_validate(default_request().model_dump() | changes)


@pytest.mark.parametrize(
    ("scenario_id", "rule", "status", "outcome"),
    [
        ("acr-pull", "ACR-002", Status.failed, "blocked"),
        ("acr-abac", "ACR-002", Status.failed, "blocked"),
        ("identity", "IDENTITY-002", Status.failed, "blocked"),
        ("ownership", "TAGS-001", Status.failed, "blocked"),
        ("cost-center", "TAGS-002", Status.failed, "blocked"),
        ("ingress", "NET-001", Status.failed, "blocked"),
        ("probes", "HEALTH-001", Status.failed, "blocked"),
        ("monitoring", "MON-001", Status.failed, "blocked"),
        ("production", "GOV-001", Status.failed, "review"),
        ("incomplete", "ACR-002", Status.unknown, "blocked"),
        ("healthy", "ACR-002", Status.passed, "ready"),
        ("rollback", "HEALTH-001", Status.passed, "ready"),
    ],
)
def test_scenario(scenario_id, rule, status, outcome):
    scenario = SCENARIO_BY_ID[scenario_id]
    request = scenario_request(scenario)
    evidence = SimulatedAzureAdapter().inspect(request, scenario)
    report = validate(request, evidence)
    assert get(report, rule).status == status
    assert report.outcome == outcome


def test_scenarios_are_deterministic():
    adapter = SimulatedAzureAdapter()
    for scenario in SCENARIOS:
        request = scenario_request(scenario)
        assert adapter.inspect(request, scenario) == adapter.inspect(request, scenario)


@pytest.mark.parametrize(
    ("scenario_id", "role", "conditioned"),
    [
        ("acr-pull", "AcrPull", False),
        ("acr-abac", "Container Registry Repository Reader", True),
    ],
)
def test_proposal_then_revalidation(scenario_id, role, conditioned):
    scenario = SCENARIO_BY_ID[scenario_id]
    request = scenario_request(scenario)
    evidence = SimulatedAzureAdapter().inspect(request, scenario)
    proposal = proposal_for(request, evidence)
    assert proposal
    assert proposal.role == role
    assert proposal.repository == (request.repository if conditioned else None)
    assert proposal.scope == evidence.registry_id
    assert proposal.privileged_approval
    assert "modules/registry-pull.bicep" in proposal.bicep
    apply_proposal(evidence, proposal)
    assert proposal_for(request, evidence) is None
    assert get(validate(request, evidence), "ACR-002").status == Status.passed
    assert validate(request, evidence).outcome == "ready"


@pytest.mark.parametrize(
    ("field", "value", "rule", "status"),
    [
        ("identity", None, "IDENTITY-001", Status.failed),
        ("attached_identities", None, "IDENTITY-002", Status.unknown),
        ("registry_identity", "wrong", "ACR-001", Status.failed),
        ("registry_configuration_known", False, "ACR-001", Status.unknown),
        ("arm_tokens", False, "ACR-003", Status.failed),
        ("inline_secret_fields", ["env.connection"], "SEC-001", Status.failed),
        ("monitoring_known", False, "MON-001", Status.unknown),
    ],
)
def test_resource_evidence(healthy, field, value, rule, status):
    request, evidence = healthy
    setattr(evidence, field, value)
    assert get(validate(request, evidence), rule).status == status


@pytest.mark.parametrize(
    ("field", "value", "rule", "status"),
    [
        ("reference", "sha256:invalid", "IMAGE-001", Status.failed),
        ("reference", "latest", "IMAGE-001", Status.warning),
        ("repository", "Invalid Image", "IMAGE-001", Status.failed),
        ("memory_gib", 6, "CAP-001", Status.failed),
    ],
)
def test_configuration_checks(healthy, field, value, rule, status):
    request, evidence = healthy
    request = request.model_copy(update={field: value})
    assert get(validate(request, evidence), rule).status == status


@pytest.mark.parametrize(
    ("mode", "role", "repository", "condition_supported", "status"),
    [
        ("RBAC", ACR_PULL, None, True, Status.passed),
        ("RBAC", REPOSITORY_READER, None, True, Status.failed),
        ("RBAC + ABAC", ACR_PULL, None, True, Status.failed),
        ("RBAC + ABAC", REPOSITORY_READER, None, True, Status.passed),
        ("RBAC + ABAC", REPOSITORY_READER, "platform/document-indexer", True, Status.passed),
        ("RBAC + ABAC", REPOSITORY_READER, "another/repo", True, Status.failed),
        ("RBAC + ABAC", REPOSITORY_READER, None, False, Status.unknown),
    ],
)
def test_role_modes(healthy, mode, role, repository, condition_supported, status):
    request, evidence = healthy
    evidence.registry_mode = mode
    evidence.assignments = [
        RoleAssignment(
            principal_id=evidence.identity.principal_id,
            scope=evidence.registry_id,
            role=role,
            repository=repository,
            condition_supported=condition_supported,
        )
    ]
    assert get(validate(request, evidence), "ACR-002").status == status


@pytest.mark.parametrize("field", ["scope", "principal_id"])
def test_ignores_unrelated_assignments(healthy, field):
    request, evidence = healthy
    setattr(evidence.assignments[0], field, "unrelated")
    assert get(validate(request, evidence), "ACR-002").status == Status.failed


def test_private_network(healthy):
    request, evidence = healthy
    request = request.model_copy(update={"classification": "restricted"})
    evidence.private_dns = None
    assert get(validate(request, evidence), "NET-002").status == Status.unknown
    evidence.private_dns = False
    assert get(validate(request, evidence), "NET-002").status == Status.failed
