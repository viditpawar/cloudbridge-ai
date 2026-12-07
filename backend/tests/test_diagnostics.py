import pytest

from backend.app.adapters import SCENARIO_BY_ID, SimulatedAzureAdapter, scenario_request
from backend.app.models import RoleAssignment, Status
from backend.app.remediation import proposal_for
from backend.app.topology import topology
from backend.app.validation import validate


def fixture(scenario_id):
    scenario = SCENARIO_BY_ID[scenario_id]
    request = scenario_request(scenario)
    return request, SimulatedAzureAdapter().inspect(request, scenario)


@pytest.mark.parametrize(
    ("scenario_id", "rule", "code", "status", "proposal"),
    [
        ("acr-pull", "ACR-002", "pull_role_missing", Status.failed, True),
        ("acr-abac", "ACR-002", "role_mode_mismatch", Status.failed, True),
        ("acr-conditions", "ACR-002", "repository_condition_mismatch", Status.failed, True),
        ("acr-authentication", "ACR-003", "arm_audience_disabled", Status.failed, False),
        ("acr-manifest", "ACR-004", "manifest_digest_missing", Status.failed, False),
        ("acr-propagation", "ACR-005", "role_propagation_pending", Status.failed, False),
        ("acr-firewall", "ACR-006", "firewall_denied", Status.failed, False),
        ("acr-private-endpoint", "ACR-007", "private_endpoint_unavailable", Status.failed, False),
        ("acr-dns", "ACR-008", "registry_dns_failure", Status.failed, False),
        ("drift", "ACR-008", None, Status.unknown, False),
        ("incomplete", "ACR-002", "assignment_evidence_unknown", Status.unknown, False),
    ],
)
def test_fixture_diagnostics(scenario_id, rule, code, status, proposal):
    request, observed = fixture(scenario_id)
    report = validate(request, observed)
    finding = next(item for item in report.findings if item.id == rule)
    assert report.outcome == "blocked"
    assert finding.status == status
    assert finding.diagnostic_code == code
    assert bool(proposal_for(request, observed)) is proposal


def test_independently_observed_manifest_decides_tag_availability():
    request, evidence = fixture("healthy")
    edited = request.model_copy(update={"reference": "git-missing"})
    finding = next(item for item in validate(edited, evidence).findings if item.id == "ACR-004")
    assert finding.diagnostic_code == "manifest_tag_missing"
    edited = request.model_copy(update={"repository": "unknown/collection"})
    finding = next(item for item in validate(edited, evidence).findings if item.id == "ACR-004")
    assert finding.status == Status.unknown


def test_inherited_permission_requires_scope_review_without_requesting_a_grant():
    request, evidence = fixture("acr-pull")
    evidence.assignments = [
        RoleAssignment(
            principal_id=evidence.identity.principal_id,
            scope=evidence.registry_id.split("/providers")[0],
            role="AcrPull",
        )
    ]
    finding = next(item for item in validate(request, evidence).findings if item.id == "ACR-002")
    assert finding.status == Status.unknown
    assert finding.diagnostic_code == "inherited_grant_unresolved"
    assert proposal_for(request, evidence) is None


def test_existing_push_role_with_pull_does_not_offer_a_second_grant():
    request, evidence = fixture("acr-pull")
    evidence.assignments = [
        RoleAssignment(
            principal_id=evidence.identity.principal_id,
            scope=evidence.registry_id,
            role="AcrPush",
            propagated=True,
        )
    ]
    assert validate(request, evidence).outcome == "ready"
    assert proposal_for(request, evidence) is None


def test_graph_keeps_registry_access_separate_from_authorization():
    request, evidence = fixture("acr-dns")
    graph = topology(validate(request, evidence))
    relationships = {link["id"]: link for link in graph["links"]}
    assert relationships["pull"]["status"] == Status.passed
    assert relationships["access"]["status"] == Status.failed
    assert relationships["attachment"]["status"] == Status.passed
    assert all(link["status"] is Status.unknown for link in topology(None)["links"])


def test_oidc_evidence_drives_topology_and_stays_advisory_for_simulation():
    request, evidence = fixture("healthy")
    evidence.federation.subject = "repo:example/another-repository:environment:development"
    report = validate(request, evidence)
    assert report.outcome == "ready"
    assert (
        next(link for link in topology(report)["links"] if link["id"] == "federation")["status"]
        == Status.warning
    )
