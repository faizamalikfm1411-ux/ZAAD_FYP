import json

import pytest
from fastapi.testclient import TestClient

from app.api import deps
from app.guardian import engine
from app.main import app


def _request_with_rules_file(monkeypatch, path):
    monkeypatch.setattr(engine, "DEFAULT_RULES", path)
    deps._load_rules.cache_clear()
    try:
        return TestClient(app).get("/rules")
    finally:
        deps._load_rules.cache_clear()


def test_rules_endpoint_serves_canonical_shared_document():
    deps._load_rules.cache_clear()
    try:
        response = TestClient(app).get("/rules")
    finally:
        deps._load_rules.cache_clear()
    assert response.status_code == 200
    body = response.json()
    assert body["schemaVersion"] == 1
    assert body["riskLevels"] == ["SAFE", "CAUTION", "DANGER"]
    assert body["rulesVersion"]


def test_rules_endpoint_returns_503_when_rules_file_missing(tmp_path, monkeypatch):
    missing = tmp_path / "does-not-exist.json"
    response = _request_with_rules_file(monkeypatch, missing)
    assert response.status_code == 503
    assert response.json()["code"] == "rules_unavailable"
    assert response.json()["detail"] == "rules_unavailable"


def test_rules_endpoint_returns_503_for_invalid_json(tmp_path, monkeypatch):
    bad_file = tmp_path / "safety-rules.json"
    bad_file.write_text("{not valid json", encoding="utf-8")
    response = _request_with_rules_file(monkeypatch, bad_file)
    assert response.status_code == 503
    assert response.json()["code"] == "rules_unavailable"
    assert response.json()["detail"] == "rules_unavailable"


def _mutate_first_allergen(rules: dict, **overrides) -> dict:
    allergens = [dict(a) for a in rules["allergens"]]
    allergens[0].update(overrides)
    return {**rules, "allergens": allergens}


@pytest.mark.parametrize(
    "mutator",
    [
        lambda _r: ["not-a-dict"],
        lambda r: {**r, "schemaVersion": True},
        lambda r: {**r, "schemaVersion": 2},
        lambda r: {**r, "allergens": []},
        lambda r: {k: v for k, v in r.items() if k != "traceFlags"},
        lambda r: _mutate_first_allergen(r, directNames=[123]),
    ],
    ids=[
        "non-dict-json",
        "boolean-schemaVersion",
        "unsupported-schemaVersion",
        "empty-allergens",
        "missing-traceFlags",
        "invalid-directNames",
    ],
)
def test_rules_endpoint_returns_503_for_malformed_rules(tmp_path, monkeypatch, mutator):
    broken = mutator(engine.load_default_rules())
    bad_file = tmp_path / "safety-rules.json"
    bad_file.write_text(json.dumps(broken), encoding="utf-8")
    response = _request_with_rules_file(monkeypatch, bad_file)
    assert response.status_code == 503
    assert response.json()["code"] == "rules_unavailable"
    assert response.json()["detail"] == "rules_unavailable"
