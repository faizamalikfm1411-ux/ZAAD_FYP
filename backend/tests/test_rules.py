import json

import pytest

from app.rules import RulesValidationError, load_rules


def write(tmp_path, data):
    p = tmp_path / "rules.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


def test_committed_rules_file_is_valid():
    data = load_rules()
    assert "allergens" in data and "diet_rules" in data


def test_empty_rules_are_valid(tmp_path):
    p = write(tmp_path, {"schema_version": "0.1.0", "allergens": [], "diet_rules": []})
    assert load_rules(p)["allergens"] == []


def test_missing_key_is_rejected(tmp_path):
    p = write(tmp_path, {"schema_version": "0.1.0", "allergens": []})
    with pytest.raises(RulesValidationError):
        load_rules(p)


def test_uppercase_allergen_id_is_rejected(tmp_path):
    bad = {
        "schema_version": "0.1.0",
        "allergens": [{"id": "Milk", "name": {"en": "Milk", "ur": ""}, "hidden_names": []}],
        "diet_rules": [],
    }
    with pytest.raises(RulesValidationError):
        load_rules(write(tmp_path, bad))