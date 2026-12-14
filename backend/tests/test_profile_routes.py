import pytest

GOOD_PROFILE = {
    "allergenIds": ["dairy", "nuts"],
    "calorieGoal": 2000,
    "dietType": "maintenance",
    "language": "en",
}


def token_for(api, email):
    r = api.post("/auth/register", json={"email": email, "password": "correct-horse-battery"})
    return r.json()["token"]


@pytest.fixture
def headers(api):
    return {"Authorization": f"Bearer {token_for(api, 'sara@example.com')}"}


def field_codes(response):
    return {e["field"]: e["code"] for e in response.json()["fieldErrors"]}


def test_get_profile_without_token_is_401_in_the_shared_error_shape(api):
    r = api.get("/profile")
    assert r.status_code == 401
    assert r.json() == {
        "code": "unauthorized",
        "message": "Not authenticated",
        "fieldErrors": [],
        "detail": "Not authenticated",
    }


def test_get_profile_before_any_save_is_404(api, headers):
    r = api.get("/profile", headers=headers)
    assert r.status_code == 404
    assert r.json()["code"] == "not_found"


def test_put_then_get_roundtrip(api, headers):
    r = api.put("/profile", json=GOOD_PROFILE, headers=headers)
    assert r.status_code == 200
    saved = r.json()
    assert saved["allergenIds"] == ["dairy", "nuts"]
    assert saved["calorieGoal"] == 2000
    assert saved["dietType"] == "maintenance"
    assert saved["language"] == "en"
    assert saved["profileComplete"] is True
    assert saved["updatedAt"]
    assert api.get("/profile", headers=headers).json() == saved


def test_missing_calorie_goal_is_a_field_error_and_nothing_is_stored(api, headers):
    bad = {k: v for k, v in GOOD_PROFILE.items() if k != "calorieGoal"}
    r = api.put("/profile", json=bad, headers=headers)
    assert r.status_code == 422
    assert field_codes(r) == {"calorieGoal": "required"}
    assert api.get("/profile", headers=headers).status_code == 404


@pytest.mark.parametrize(
    "value,code",
    [
        (0, "too_small"),
        (-5, "too_small"),
        ("abc", "invalid_number"),
        (2000.5, "invalid_number"),
        (True, "invalid_number"),
    ],
)
def test_bad_calorie_goal_values_are_field_errors(api, headers, value, code):
    r = api.put("/profile", json={**GOOD_PROFILE, "calorieGoal": value}, headers=headers)
    assert r.status_code == 422
    assert field_codes(r) == {"calorieGoal": code}


def test_invalid_update_keeps_last_valid_profile(api, headers):
    api.put("/profile", json=GOOD_PROFILE, headers=headers)
    r = api.put("/profile", json={**GOOD_PROFILE, "calorieGoal": -5}, headers=headers)
    assert r.status_code == 422
    assert api.get("/profile", headers=headers).json()["calorieGoal"] == 2000


def test_bad_diet_type_and_language_are_field_errors(api, headers):
    bad = {**GOOD_PROFILE, "dietType": "halal", "language": "fr"}
    r = api.put("/profile", json=bad, headers=headers)
    assert r.status_code == 422
    assert field_codes(r) == {"dietType": "invalid_choice", "language": "invalid_choice"}


def test_bad_allergen_id_is_a_field_error(api, headers):
    bad = {**GOOD_PROFILE, "allergenIds": ["dairy", "Nuts"]}
    r = api.put("/profile", json=bad, headers=headers)
    assert r.status_code == 422
    assert field_codes(r) == {"allergenIds.1": "invalid_format"}


def test_duplicate_allergen_ids_are_removed(api, headers):
    r = api.put(
        "/profile",
        json={**GOOD_PROFILE, "allergenIds": ["dairy", "dairy", "nuts"]},
        headers=headers,
    )
    assert r.json()["allergenIds"] == ["dairy", "nuts"]


def test_empty_allergen_list_is_allowed(api, headers):
    r = api.put("/profile", json={**GOOD_PROFILE, "allergenIds": []}, headers=headers)
    assert r.status_code == 200
    assert r.json()["allergenIds"] == []


def test_validation_errors_use_the_shared_shape(api, headers):
    r = api.put("/profile", json={}, headers=headers)
    body = r.json()
    assert body["code"] == "validation_error"
    assert body["message"]
    assert {e["field"] for e in body["fieldErrors"]} == {
        "allergenIds",
        "calorieGoal",
        "dietType",
        "language",
    }
    for e in body["fieldErrors"]:
        assert set(e) == {"field", "code", "message"}


def test_each_user_only_sees_their_own_profile(api):
    first = {"Authorization": f"Bearer {token_for(api, 'first@example.com')}"}
    second = {"Authorization": f"Bearer {token_for(api, 'second@example.com')}"}
    api.put("/profile", json=GOOD_PROFILE, headers=first)
    assert api.get("/profile", headers=first).status_code == 200
    assert api.get("/profile", headers=second).status_code == 404


def test_unknown_allergen_id_is_rejected_with_invalid_choice(api, headers):
    bad = {**GOOD_PROFILE, "allergenIds": ["dairy", "halal"]}
    r = api.put("/profile", json=bad, headers=headers)
    assert r.status_code == 422
    assert field_codes(r) == {"allergenIds.1": "invalid_choice"}
    assert api.get("/profile", headers=headers).status_code == 404


def test_more_than_ten_allergen_ids_is_rejected(api, headers):
    bad = {**GOOD_PROFILE, "allergenIds": ["dairy"] * 11}
    r = api.put("/profile", json=bad, headers=headers)
    assert r.status_code == 422
    assert field_codes(r) == {"allergenIds": "too_long"}


@pytest.mark.parametrize(
    "mutator",
    [
        lambda _r: ["not-a-dict"],
        lambda r: {**r, "allergens": "not-a-list"},
        lambda r: {**r, "allergens": []},
    ],
    ids=["non-dict-rules", "non-list-allergens", "empty-allergens"],
)
@pytest.mark.parametrize(
    "allergen_ids",
    [["dairy", "nuts"], []],
    ids=["with-allergens", "empty-profile-allergens"],
)
def test_put_profile_malformed_rules_return_503_never_500_or_200(
    api, headers, monkeypatch, mutator, allergen_ids
):
    from app.api import deps

    broken = mutator(deps.load_default_rules())
    monkeypatch.setattr(deps, "_load_rules", lambda: broken)
    r = api.put("/profile", json={**GOOD_PROFILE, "allergenIds": allergen_ids}, headers=headers)
    assert r.status_code == 503
    assert r.json()["code"] == "rules_unavailable"
    assert r.json()["detail"] == "rules_unavailable"
    assert api.get("/profile", headers=headers).status_code == 404


def test_put_profile_invalid_json_rules_returns_503(api, headers, tmp_path, monkeypatch):
    from app.api import deps
    from app.guardian import engine

    bad_file = tmp_path / "safety-rules.json"
    bad_file.write_text("{broken json", encoding="utf-8")
    monkeypatch.setattr(engine, "DEFAULT_RULES", bad_file)
    deps._load_rules.cache_clear()
    try:
        r = api.put("/profile", json=GOOD_PROFILE, headers=headers)
    finally:
        deps._load_rules.cache_clear()
    assert r.status_code == 503
    assert r.json()["code"] == "rules_unavailable"
    assert r.json()["detail"] == "rules_unavailable"
    assert api.get("/profile", headers=headers).status_code == 404


def test_rule_ids_helpers_reject_malformed_rules(monkeypatch):
    from app import rule_ids
    from app.api import deps

    for broken in (["not-a-dict"], {**deps.load_default_rules(), "allergens": "bad"}, {**deps.load_default_rules(), "allergens": []}):
        monkeypatch.setattr(rule_ids, "rules", lambda b=broken: b)
        with pytest.raises(ValueError):
            rule_ids.allergen_ids()
        with pytest.raises(ValueError):
            rule_ids.trace_flags()
