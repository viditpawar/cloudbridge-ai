import pytest

from scripts.revision_health import candidate_is_ready

NAME = "policy-assistant--r10-1"
IMAGE = "fixture.azurecr.io/healthcare/policy-assistant@sha256:" + "ab" * 32


@pytest.fixture
def revision():
    return {
        "name": NAME,
        "properties": {
            "active": True,
            "healthState": "Healthy",
            "runningState": "Running",
            "provisioningState": "Provisioned",
            "replicas": 1,
            "trafficWeight": 0,
            "template": {
                "containers": [
                    {
                        "name": "policy-assistant",
                        "image": IMAGE,
                        "probes": [{"type": "Readiness", "httpGet": {"path": "/readyz", "port": 8080}}],
                    }
                ]
            },
        },
    }


def test_platform_probe_gates_promotion_without_fqdn(revision):
    assert candidate_is_ready(revision, NAME, IMAGE, 0)
    assert not candidate_is_ready(revision, NAME, IMAGE, 100)
    revision["properties"]["trafficWeight"] = 100
    assert candidate_is_ready(revision, NAME, IMAGE, 100)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("active", False),
        ("healthState", "Unhealthy"),
        ("runningState", "Degraded"),
        ("provisioningState", "Provisioning"),
        ("replicas", 0),
        ("trafficWeight", None),
    ],
)
def test_unready_or_partial_candidate_is_rejected(revision, key, value):
    revision["properties"][key] = value
    assert not candidate_is_ready(revision, NAME, IMAGE, 0)


def test_wrong_digest_or_probe_cannot_pass(revision):
    assert not candidate_is_ready(revision, NAME, IMAGE + "00", 0)
    revision["properties"]["template"]["containers"][0]["probes"][0]["httpGet"]["path"] = "/healthz"
    assert not candidate_is_ready(revision, NAME, IMAGE, 0)
