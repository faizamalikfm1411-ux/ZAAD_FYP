from fastapi.testclient import TestClient

from app.main import app


def test_rules_endpoint_serves_canonical_shared_document():
    response = TestClient(app).get("/rules")
    assert response.status_code == 200
    body = response.json()
    assert body["schemaVersion"] == 1
    assert body["riskLevels"] == ["SAFE", "CAUTION", "DANGER"]
    assert body["rulesVersion"]
