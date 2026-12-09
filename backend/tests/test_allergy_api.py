import json
from pathlib import Path

import pytest

from app.api.allergy import _ingredient_risks
from app.guardian import evaluate_dish, load_default_rules
from app.guardian.engine import _norm

SHARED_CASES = json.loads(
    (Path(__file__).resolve().parents[2] / "shared/rules/test-cases/cases.json").read_text(encoding="utf-8")
)
DANGER_CASES = [c for c in SHARED_CASES["cases"] if c["expect"]["status"] == "DANGER"]
RULES = load_default_rules()

# S2-KF-10 deliverable: correct status for 5 dishes x 2 profiles. Expectations written by hand.
EXPECTED = {
    ("p1", "d1"): "DANGER",       # yogurt, ghee = dairy
    ("p1", "d2"): "SAFE",         # nut trace is not p1's allergen
    ("p1", "d3"): "DANGER",       # milk powder, flour, ghee
    ("p1", "d4"): "DANGER",       # flour = gluten
    ("p1", "d5"): "UNAVAILABLE",  # stale data, never SAFE
    ("p2", "d1"): "SAFE",
    ("p2", "d2"): "CAUTION",      # shared kitchen with nuts
    ("p2", "d3"): "SAFE",
    ("p2", "d4"): "DANGER",       # sesame bun
    ("p2", "d5"): "UNAVAILABLE",
}


@pytest.mark.parametrize("user,dish", sorted(EXPECTED))
def test_status(make_client, user, dish):
    r = make_client().post("/allergy/check", json={"dishId": dish}, headers={"x-test-user": user})
    assert r.status_code == 200
    assert r.json()["status"] == EXPECTED[(user, dish)]


def test_danger_is_blocked_with_per_ingredient_risk(make_client):
    j = make_client().post("/allergy/check", json={"dishId": "d1"}, headers={"x-test-user": "p1"}).json()
    assert j["blocked"] is True
    risks = {i["ingredient"]: i for i in j["ingredients"]}
    assert risks["yogurt"]["risk"] == "DANGER" and risks["yogurt"]["allergenIds"] == ["dairy"]
    assert risks["chicken"]["risk"] == "SAFE"


def test_stale_gives_reason_and_needs_staff(make_client):
    j = make_client().post("/allergy/check", json={"dishId": "d5"}, headers={"x-test-user": "p1"}).json()
    assert j["reasons"] == ["stale_data"] and j["requiresStaffConfirmation"] is True


def test_unknown_dish_404(make_client):
    assert make_client().post("/allergy/check", json={"dishId": "nope"}).status_code == 404


def test_missing_profile_is_unavailable_not_safe(make_client):
    j = make_client().post("/allergy/check", json={"dishId": "d1"}, headers={"x-test-user": "ghost"}).json()
    assert j["status"] == "UNAVAILABLE" and "no_profile" in j["reasons"]


def test_dish_without_updated_at_is_unverified(make_client, monkeypatch):
    from tests import conftest
    broken = dict(conftest.DISHES["d1"]); broken.pop("updatedAt")
    monkeypatch.setitem(conftest.DISHES, "d1", broken)
    j = make_client().post("/allergy/check", json={"dishId": "d1"}, headers={"x-test-user": "p2"}).json()
    assert j["status"] == "UNAVAILABLE" and "unverified_data" in j["reasons"]


def test_bad_body_422(make_client):
    assert make_client().post("/allergy/check", json={}).status_code == 422


def test_urdu_zwnj_ingredient_row_matches_danger_verdict(make_client, monkeypatch):
    from tests import conftest

    dish = {
        "id": "d-c74-zwnj",
        "nameEn": "Peanut Rice",
        "ingredients": ["مونگ\u200cپھلی", "چاول"],
        "allergens": [],
        "traces": [],
        "updatedAt": conftest.FRESH,
    }
    monkeypatch.setitem(conftest.DISHES, "d-c74-zwnj", dish)
    client = make_client(profiles={"u-nuts": {"allergens": ["nuts"]}})
    r = client.post("/allergy/check", json={"dishId": "d-c74-zwnj"}, headers={"x-test-user": "u-nuts"})
    assert r.status_code == 200
    j = r.json()
    assert j["status"] == "DANGER" and j["blocked"] is True
    risks = {i["ingredient"]: i for i in j["ingredients"]}
    assert risks["مونگ\u200cپھلی"]["risk"] == "DANGER"
    assert risks["مونگ\u200cپھلی"]["allergenIds"] == ["nuts"]
    assert risks["چاول"]["risk"] == "SAFE"
    assert risks["چاول"]["allergenIds"] == []


def test_urdu_comma_boundary_ingredient_row_matches_danger_verdict(make_client, monkeypatch):
    from tests import conftest

    dish = {
        "id": "d-c75-comma",
        "nameEn": "Flatbread",
        "ingredients": ["آٹا، مکھن", "چاول"],
        "allergens": [],
        "traces": [],
        "updatedAt": conftest.FRESH,
    }
    monkeypatch.setitem(conftest.DISHES, "d-c75-comma", dish)
    client = make_client(profiles={"u-gluten": {"allergens": ["gluten"]}})
    r = client.post("/allergy/check", json={"dishId": "d-c75-comma"}, headers={"x-test-user": "u-gluten"})
    assert r.status_code == 200
    j = r.json()
    assert j["status"] == "DANGER" and j["blocked"] is True
    risks = {i["ingredient"]: i for i in j["ingredients"]}
    assert risks["آٹا، مکھن"]["risk"] == "DANGER"
    assert risks["آٹا، مکھن"]["allergenIds"] == ["gluten"]
    assert risks["چاول"]["risk"] == "SAFE"
    assert risks["چاول"]["allergenIds"] == []


@pytest.mark.parametrize("case", DANGER_CASES, ids=lambda c: c["id"])
def test_shared_danger_cases_ingredient_row_consistency(case):
    dish = case["input"]["dish"]
    profile = case["input"]["profile"]
    result = evaluate_dish(dish, profile, RULES)
    assert result["status"] == "DANGER", case["id"]

    rows = _ingredient_risks(dish, result["matches"])
    ing_matches = [m for m in result["matches"] if m["ingredient"]]

    if ing_matches:
        assert any(row["risk"] == "DANGER" for row in rows), (
            f"{case['id']}: overall DANGER from ingredient text but no ingredient row is DANGER: {rows}"
        )
    else:
        assert all(m["term"] == "declared_tag" and m["ingredient"] == "" for m in result["matches"])

    for m in ing_matches:
        matched_rows = [
            row for row in rows
            if isinstance(row["ingredient"], str) and _norm(row["ingredient"]) == m["ingredient"]
        ]
        assert matched_rows, f"{case['id']}: engine match {m} has no corresponding ingredient row"
        for row in matched_rows:
            assert row["risk"] == "DANGER", (
                f"{case['id']}: ingredient row {row} is SAFE despite engine match {m}"
            )
            assert m["allergenId"] in row["allergenIds"], (
                f"{case['id']}: allergenId {m['allergenId']} missing from row {row}"
            )
