import pytest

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
    from backend.api import conftest
    broken = dict(conftest.DISHES["d1"]); broken.pop("updatedAt")
    monkeypatch.setitem(conftest.DISHES, "d1", broken)
    j = make_client().post("/allergy/check", json={"dishId": "d1"}, headers={"x-test-user": "p2"}).json()
    assert j["status"] == "UNAVAILABLE" and "unverified_data" in j["reasons"]


def test_bad_body_422(make_client):
    assert make_client().post("/allergy/check", json={}).status_code == 422
