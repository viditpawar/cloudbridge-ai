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


def test_edit_invalidates_evidence_and_report(client):
    draft = client.get("/api/workspace").json()["defaults"]
    created = client.post("/api/requests", json=draft)
    assert created.status_code == 201
    assert act(client, created.json(), "validate").is_success
    draft["identity"] = "id-unavailable"
    assert client.put(f"/api/requests/{created.json()}", json=draft).is_success
    updated = record(client, created.json())
    assert updated["report"] is None
    assert updated["evidence"]["identity"] is None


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
