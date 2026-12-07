import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app()) as instance:
        yield instance


def record(client, request_id):
    data = client.get("/api/workspace").json()
    return next(item for item in data["requests"] if item["id"] == request_id)


def act(client, request_id, action):
    return client.post(f"/api/requests/{request_id}/{action}")


def test_startup_and_schema_validation(client):
    assert client.get("/api/health").json() == {"status": "ok", "mode": "simulation"}
    invalid = client.post("/api/requests", json={"app_name": "TEST"})
    assert invalid.status_code == 422
    assert client.post("/api/scenarios/absent").status_code == 404
    assert act(client, "absent", "validate").status_code == 404


def test_acr_request_lifecycle(client):
    request_id = client.post("/api/scenarios/acr-pull").json()
    assert record(client, request_id)["report"] is None
    assert act(client, request_id, "remediate").status_code == 409
    assert act(client, request_id, "validate").is_success
    item = record(client, request_id)
    assert item["report"]["outcome"] == "blocked"
    assert item["proposal"]["role"] == "AcrPull"
    assert act(client, request_id, "deploy").status_code == 409
    assert act(client, request_id, "remediate").is_success
    assert record(client, request_id)["state"] == "Needs revalidation"
    assert act(client, request_id, "remediate").status_code == 409
    assert act(client, request_id, "validate").is_success
    assert record(client, request_id)["report"]["outcome"] == "ready"
    assert act(client, request_id, "deploy").is_success
    assert record(client, request_id)["revisions"][0]["traffic"] == 100
    assert record(client, "acr-pull")["report"]["outcome"] == "blocked"


def test_edit_invalidates_report_and_preserves_observed_evidence(client):
    draft = client.get("/api/workspace").json()["defaults"]
    created = client.post("/api/requests", json=draft)
    assert created.status_code == 201
    assert act(client, created.json(), "validate").is_success
    original = record(client, created.json())["evidence"]
    draft["identity"] = "id-unavailable"
    draft["owner"] = "New desired owner"
    draft["region"] = "westus3"
    assert client.put(f"/api/requests/{created.json()}", json=draft).is_success
    updated = record(client, created.json())
    assert updated["report"] is None
    assert updated["evidence"] == original
    comparisons = {item["id"]: item for item in updated["comparison"]}
    assert comparisons["owner"]["observed"] == "Clinical Platforms"
    assert comparisons["region"]["status"] == "Drift"
    assert act(client, created.json(), "validate").is_success
    findings = {item["id"]: item["status"] for item in record(client, created.json())["report"]["findings"]}
    assert findings["IDENTITY-001"] == "Failed"
    assert findings["ACR-002"] == "Unknown"


def test_production_review_and_export(client):
    request_id = client.post("/api/scenarios/production").json()
    assert act(client, request_id, "approve").status_code == 409
    assert act(client, request_id, "validate").is_success
    assert record(client, request_id)["state"] == "Awaiting approval"
    parameters = client.get(f"/api/requests/{request_id}/parameters").json()["parameters"]
    assert parameters["environment"]["value"] == "production"
    assert parameters["imageReference"]["value"].startswith("sha256:")
    assert act(client, request_id, "approve").is_success
    assert record(client, request_id)["report"]["outcome"] == "ready"


def test_rollback_audit(client):
    request_id = client.post("/api/scenarios/rollback").json()
    assert record(client, request_id)["state"] == "Deployment failed"
    assert act(client, request_id, "rollback").is_success
    assert act(client, request_id, "rollback").status_code == 409
    item = record(client, request_id)
    assert item["state"] == "Rolled back"
    assert {revision["health"]: revision["traffic"] for revision in item["revisions"]} == {
        "Healthy": 100,
        "Unhealthy": 0,
    }
    event = client.get("/api/workspace").json()["activity"][0]
    assert event["action"] == "Simulated rollback completed" and event["simulated"]


def test_snapshot_roundtrip_preserves_local_comparison(client):
    request_id = client.post("/api/scenarios/drift").json()
    path = f"/api/requests/{request_id}/snapshot"
    snapshot = client.get(path).json()
    assert snapshot["kind"] == "cloudbridge.synthetic-snapshot"
    assert snapshot["version"] == 1
    assert "approved" not in snapshot["evidence"]
    assert snapshot["evidence"]["target"]["region"] == "centralus"
    assert act(client, request_id, "validate").is_success

    snapshot["evidence"]["tags"]["owner"] = "Clinical Platforms"
    snapshot["evidence"]["target"]["region"] = "eastus2"
    snapshot["evidence"]["registry_diagnostics"]["data_dns_resolves"] = True
    assert client.put(path, json=snapshot).is_success
    refreshed = record(client, request_id)
    assert refreshed["report"] is None
    assert all(row["status"] == "Matches" for row in refreshed["comparison"])
    assert act(client, request_id, "validate").is_success
    assert record(client, request_id)["report"]["outcome"] == "ready"


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("source", "azure-verified", "Only simulated"),
        ("approved", True, "cannot be imported"),
        ("registry_login", "cranother.azurecr.io", "must identify the same registry"),
        ("tags", {"credential": "synthetic-invalid-example"}, "governance tags"),
        ("extra", "synthetic-invalid-example", "unsupported field"),
    ],
)
def test_snapshot_rejects_unsafe_or_invalid_fields(client, field, value, message):
    path = "/api/requests/acr-pull/snapshot"
    snapshot = client.get(path).json()
    snapshot["evidence"][field] = value
    response = client.put(path, json=snapshot)
    assert response.status_code == 422
    assert message in response.json()["detail"]
    assert "synthetic-invalid-example" not in response.json()["detail"]


def test_snapshot_bounds_and_unknown_fields(client):
    path = "/api/requests/acr-pull/snapshot"
    assert client.put(path, content=b"{").status_code == 422
    assert client.put(path, content=b" " * (128 * 1024 + 1)).status_code == 413
    empty = {
        "kind": "cloudbridge.synthetic-snapshot",
        "version": 1,
        "evidence": {
            "source": "simulated",
            "description": "Missing evidence",
        },
    }
    assert client.put(path, json=empty).is_success
    assert act(client, "acr-pull", "validate").is_success
    report = record(client, "acr-pull")["report"]
    assert report["outcome"] == "blocked"
    assert {
        item["status"] for item in report["findings"] if item["id"] in {"ACR-002", "MON-001", "IDENTITY-001"}
    } == {"Unknown"}


def test_guided_demo_graph_and_reset_are_scoped(client):
    request_id = client.post("/api/demo").json()

    def pull_status(key):
        return next(
            link["status"] for link in record(client, key)["topology"]["links"] if link["id"] == "pull"
        )

    assert record(client, request_id)["guided"]
    assert pull_status(request_id) == "Unknown"
    assert act(client, request_id, "validate").is_success
    assert pull_status(request_id) == "Failed"
    assert act(client, request_id, "remediate").is_success
    assert pull_status(request_id) == "Unknown"
    assert act(client, request_id, "validate").is_success
    assert pull_status(request_id) == "Passed"
    assert act(client, request_id, "deploy").is_success
    fresh_id = client.post(f"/api/demo/{request_id}/reset").json()
    assert fresh_id != request_id and record(client, fresh_id)["guided"]
    assert pull_status(fresh_id) == "Unknown"
    assert record(client, request_id)["state"] == "Deployed"
    assert client.post("/api/demo/healthy/reset").status_code == 409
    assert record(client, "healthy")["report"]["outcome"] == "ready"
