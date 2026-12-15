from datetime import datetime, timedelta, timezone

import pytest

from app import stores
from app.api import deps
from app.schemas import Dish, LocalizedText, Nutrition

PASSWORD = "correct-horse-battery"
PROFILE = {
    "allergenIds": ["dairy"],
    "calorieGoal": 2000,
    "dietType": "maintenance",
    "language": "en",
}


def now():
    return datetime.now(timezone.utc)


def make_dish(dish_id="d1", ingredients=None, ingredients_ur=None, allergens=None, state="live",
              updated=None, trace_flags=None):
    ing = ingredients if ingredients is not None else ["rice"]
    if ingredients_ur is not None:
        ing_ur = ingredients_ur
    elif ingredients is None:
        ing_ur = ["چاول"]
    else:
        ing_ur = ["اجزاء"] * len(ing)
    return Dish(
        id=dish_id,
        name=LocalizedText(en="Dish", ur="x"),
        description=LocalizedText(en="Text", ur="x"),
        ingredients=ing,
        ingredients_ur=ing_ur,
        allergen_ids=allergens or [],
        trace_flags=trace_flags or [],
        nutrition=Nutrition(calories_kcal=400, protein_g=10, carbs_g=50,
                            fat_g=10, fiber_g=2, sugar_g=2),
        category="Pakistani Food",
        thumbnail_url="https://example.com/t.jpg",
        poster_url="https://example.com/p.jpg",
        glb_url="https://example.com/m.glb",
        lifecycle_state=state,
        updated_at=updated or now(),
    )


def login_headers(api, with_profile=True):
    r = api.post("/auth/register", json={"email": "a@example.com", "password": PASSWORD})
    headers = {"Authorization": f"Bearer {r.json()['token']}"}
    if with_profile:
        assert api.put("/profile", json=PROFILE, headers=headers).status_code == 200
    return headers


def check(api, headers, dish_id="d1"):
    return api.post("/allergy/check", json={"dishId": dish_id}, headers=headers)


def test_no_token_is_401(api):
    r = api.post("/allergy/check", json={"dishId": "d1"})
    assert r.status_code == 401
    assert r.json()["code"] == "unauthorized"


def test_unknown_dish_is_404(api):
    headers = login_headers(api)
    r = check(api, headers, "nope")
    assert r.status_code == 404
    assert r.json()["code"] == "dish_not_found"


def test_missing_profile_is_unavailable_never_safe(api):
    headers = login_headers(api, with_profile=False)
    stores.upsert_dish(make_dish())
    r = check(api, headers)
    assert r.status_code == 200
    assert r.json()["status"] == "UNAVAILABLE"


def test_declared_allergen_is_danger(api):
    headers = login_headers(api)
    stores.upsert_dish(make_dish(allergens=["dairy"]))
    j = check(api, headers).json()
    assert j["status"] == "DANGER"
    assert j["blocked"] is True


def test_allergen_only_in_ingredients_is_still_danger(api):
    headers = login_headers(api)
    stores.upsert_dish(make_dish(ingredients=["rice", "whey"], allergens=[]))
    assert check(api, headers).json()["status"] == "DANGER"


def test_clean_live_fresh_dish_is_safe(api):
    headers = login_headers(api)
    stores.upsert_dish(make_dish())
    r = check(api, headers)
    assert r.json()["status"] == "SAFE", r.json()


def test_draft_dish_is_unavailable(api):
    headers = login_headers(api)
    stores.upsert_dish(make_dish(state="draft"))
    assert check(api, headers).json()["status"] == "UNAVAILABLE"


def test_old_dish_is_unavailable(api):
    headers = login_headers(api)
    old = now() - timedelta(days=deps.DISH_MAX_AGE_DAYS + 5)
    stores.upsert_dish(make_dish(updated=old))
    assert check(api, headers).json()["status"] == "UNAVAILABLE"


def test_known_flat_trace_flag_is_caution_for_user_with_allergens(api):
    # SRS FR-ALG-05 and main (register #37): known flat trace flags expand conservatively
    # across the customer's declared allergens -> CAUTION with staff confirmation required.
    headers = login_headers(api)
    stores.upsert_dish(make_dish(trace_flags=["shared_fryer"]))
    j = check(api, headers).json()
    assert j["status"] == "CAUTION"
    assert j["blocked"] is False
    assert j["requiresStaffConfirmation"] is True
    assert j["traces"] == [{"allergenId": "dairy", "flag": "shared_fryer"}]


def test_flat_trace_flag_is_safe_when_user_has_no_allergens(api):
    r = api.post("/auth/register", json={"email": "none@example.com", "password": PASSWORD})
    headers = {"Authorization": f"Bearer {r.json()['token']}"}
    assert api.put(
        "/profile",
        json={**PROFILE, "allergenIds": []},
        headers=headers,
    ).status_code == 200
    stores.upsert_dish(make_dish(trace_flags=["shared_fryer"]))
    assert check(api, headers).json()["status"] == "SAFE"


def test_unknown_trace_flag_is_unavailable(api):
    headers = login_headers(api)
    stores.upsert_dish(make_dish(trace_flags=["unrecognized_flag"]))
    j = check(api, headers).json()
    assert j["status"] == "UNAVAILABLE"
    assert "invalid_dish_data" in j["reasons"]


def test_unknown_trace_flag_is_unavailable_even_when_user_has_no_allergens(api):
    r = api.post("/auth/register", json={"email": "empty@example.com", "password": PASSWORD})
    headers = {"Authorization": f"Bearer {r.json()['token']}"}
    assert api.put(
        "/profile",
        json={**PROFILE, "allergenIds": []},
        headers=headers,
    ).status_code == 200
    stores.upsert_dish(make_dish(trace_flags=["unrecognized_flag"]))
    j = check(api, headers).json()
    assert j["status"] == "UNAVAILABLE"
    assert j["requiresStaffConfirmation"] is True
    assert "invalid_dish_data" in j["reasons"]


def test_unreadable_record_is_unavailable_not_a_500(api, db):
    headers = login_headers(api)
    db.dishes.insert_one({"id": "broken"})
    r = check(api, headers, "broken")
    assert r.status_code == 200
    assert r.json()["status"] == "UNAVAILABLE"


def test_missing_rules_file_is_503_not_a_verdict(api, monkeypatch):
    headers = login_headers(api)
    stores.upsert_dish(make_dish())

    def boom():
        raise FileNotFoundError("rules")

    monkeypatch.setattr(deps, "_load_rules", boom)
    r = check(api, headers)
    assert r.status_code == 503
    assert r.json()["code"] == "rules_unavailable"
    assert r.json()["detail"] == "rules_unavailable"


@pytest.mark.parametrize(
    "mutator",
    [
        lambda r: {k: v for k, v in r.items() if k != "allergens"},
        lambda r: {k: v for k, v in r.items() if k != "traceFlags"},
        lambda r: {**r, "allergens": []},
        lambda r: {**r, "allergens": "not-a-list"},
        lambda r: {**r, "riskRules": []},
        lambda _r: ["not-a-dict"],
    ],
    ids=[
        "missing-allergens",
        "missing-traceFlags",
        "empty-allergens",
        "invalid-allergens-type",
        "empty-riskRules",
        "non-dict-rules",
    ],
)
def test_structurally_malformed_rules_return_503_rules_unavailable(api, monkeypatch, mutator):
    headers = login_headers(api)
    stores.upsert_dish(make_dish())
    broken = mutator(deps.load_default_rules())
    monkeypatch.setattr(deps, "_load_rules", lambda: broken)
    r = check(api, headers)
    assert r.status_code == 503
    assert r.json()["code"] == "rules_unavailable"
    assert r.json()["detail"] == "rules_unavailable"


def _mutate_first_allergen(rules: dict, **updates) -> dict:
    allergens = [dict(a) for a in rules["allergens"]]
    allergens[0] = {**allergens[0], **updates}
    return {**rules, "allergens": allergens}


def _drop_first_allergen_key(rules: dict, key: str) -> dict:
    allergens = [dict(a) for a in rules["allergens"]]
    allergens[0].pop(key, None)
    return {**rules, "allergens": allergens}


@pytest.mark.parametrize(
    "mutator",
    [
        lambda r: {k: v for k, v in r.items() if k != "schemaVersion"},
        lambda r: {**r, "schemaVersion": 2},
        lambda r: {**r, "schemaVersion": True},
        lambda r: {**r, "schemaVersion": "1"},
        lambda r: {**r, "rulesVersion": ""},
        lambda r: {**r, "rulesVersion": 123},
        lambda r: _mutate_first_allergen(r, directNames=[123]),
        lambda r: _mutate_first_allergen(r, directNames=[""]),
        lambda r: _mutate_first_allergen(r, hiddenNames=[123]),
        lambda r: _mutate_first_allergen(r, hiddenNames=["   "]),
        lambda r: {**r, "matching": {**r["matching"], "pluralSuffixes": [123]}},
        lambda r: {**r, "matching": {**r["matching"], "pluralSuffixes": [""]}},
        lambda r: {**r, "matching": {**r["matching"], "pluralSuffixes": ["("]}},
        lambda r: _mutate_first_allergen(r, namesUr="not-a-dict"),
        lambda r: _drop_first_allergen_key(r, "namesUr"),
        lambda r: _mutate_first_allergen(r, namesUr={"flour": 123}),
        lambda r: _mutate_first_allergen(r, nameUr=123),
    ],
    ids=[
        "missing-schemaVersion",
        "unsupported-schemaVersion",
        "boolean-schemaVersion",
        "string-schemaVersion",
        "empty-rulesVersion",
        "non-string-rulesVersion",
        "non-string-directNames-element",
        "empty-string-directNames-element",
        "non-string-hiddenNames-element",
        "empty-string-hiddenNames-element",
        "non-string-pluralSuffixes-element",
        "empty-string-pluralSuffixes-element",
        "invalid-regex-pluralSuffixes-element",
        "non-dict-namesUr",
        "missing-namesUr",
        "non-string-namesUr-value",
        "non-string-nameUr",
    ],
)
def test_strict_rules_validation_rejects_malformed_fields_with_503(api, monkeypatch, mutator):
    headers = login_headers(api)
    stores.upsert_dish(make_dish())
    broken = mutator(deps.load_default_rules())
    monkeypatch.setattr(deps, "_load_rules", lambda: broken)
    r = check(api, headers)
    assert r.status_code == 503
    assert r.json()["code"] == "rules_unavailable"
    assert r.json()["detail"] == "rules_unavailable"


def test_invalid_json_rules_file_returns_503_rules_unavailable(api, tmp_path, monkeypatch):
    from app.guardian import engine

    headers = login_headers(api)
    stores.upsert_dish(make_dish())
    bad_file = tmp_path / "safety-rules.json"
    bad_file.write_text("{not valid json", encoding="utf-8")
    monkeypatch.setattr(engine, "DEFAULT_RULES", bad_file)
    deps._load_rules.cache_clear()
    try:
        r = check(api, headers)
    finally:
        deps._load_rules.cache_clear()
    assert r.status_code == 503
    assert r.json()["code"] == "rules_unavailable"
    assert r.json()["detail"] == "rules_unavailable"


def test_valid_rules_load_and_evaluate_normally(api):
    headers = login_headers(api)
    stores.upsert_dish(make_dish())
    rules = deps.get_rules()
    assert rules["rulesVersion"] == "0.6.0"
    r = check(api, headers)
    assert r.status_code == 200
    assert r.json()["status"] == "SAFE"


def test_existing_routes_still_work(api):
    headers = login_headers(api)
    assert api.get("/health").status_code == 200
    assert api.get("/profile", headers=headers).status_code == 200
    assert api.get("/menu", headers=headers).status_code == 200


@pytest.mark.parametrize(
    ("allergen", "urdu_ing"),
    [
        ("dairy", "دودھ"),
        ("gluten", "آٹا"),
        ("nuts", "بادام"),
    ],
)
def test_urdu_only_allergen_is_danger_with_matching_ingredient_risk(api, allergen, urdu_ing):
    r = api.post("/auth/register", json={"email": f"ur-{allergen}@example.com", "password": PASSWORD})
    headers = {"Authorization": f"Bearer {r.json()['token']}"}
    prof = {**PROFILE, "allergenIds": [allergen]}
    assert api.put("/profile", json=prof, headers=headers).status_code == 200

    stores.upsert_dish(make_dish(dish_id=f"ur-{allergen}", ingredients=["rice", "spices"], ingredients_ur=["چاول", urdu_ing]))
    res = check(api, headers, f"ur-{allergen}")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "DANGER"
    assert body["blocked"] is True
    assert any(m["allergenId"] == allergen for m in body["matches"])
    risks = {i["ingredient"]: i for i in body["ingredients"]}
    assert risks[urdu_ing]["risk"] == "DANGER"
    assert allergen in risks[urdu_ing]["allergenIds"]


def test_urdu_only_allergen_on_stale_and_draft_dish_remains_danger(api):
    headers = login_headers(api)
    stores.upsert_dish(
        make_dish(
            dish_id="stale-ur",
            ingredients=["rice", "spices"],
            ingredients_ur=["چاول", "دودھ"],
            state="live",
            updated=now() - timedelta(days=45),
        )
    )
    stores.upsert_dish(
        make_dish(
            dish_id="draft-ur",
            ingredients=["rice", "spices"],
            ingredients_ur=["چاول", "دودھ"],
            state="draft",
        )
    )
    stale_body = check(api, headers, "stale-ur").json()
    assert stale_body["status"] == "DANGER"
    assert "stale_data" in stale_body["reasons"]

    draft_body = check(api, headers, "draft-ur").json()
    assert draft_body["status"] == "DANGER"
    assert "unverified_data" in draft_body["reasons"]


def test_empty_english_ingredients_with_safe_urdu_is_unavailable_not_safe(api, monkeypatch):
    from tests import conftest

    headers = login_headers(api)
    dish = {
        "id": "empty-en",
        "ingredients": [],
        "ingredientsUr": ["چاول"],
        "allergens": [],
        "traces": [],
        "updatedAt": now().isoformat(),
        "lifecycleState": "live",
    }
    monkeypatch.setitem(
        api.app.dependency_overrides,
        deps.get_dish_store,
        lambda: type("S", (), {"get": staticmethod(lambda _id: dish)})(),
    )
    body = check(api, headers, "empty-en").json()
    assert body["status"] == "UNAVAILABLE"
    assert "missing_ingredients" in body["reasons"]


def test_empty_english_ingredients_with_urdu_allergen_is_danger(api, monkeypatch):
    headers = login_headers(api)
    dish = {
        "id": "empty-en-ur-dairy",
        "ingredients": [],
        "ingredientsUr": ["دودھ"],
        "allergens": [],
        "traces": [],
        "updatedAt": now().isoformat(),
        "lifecycleState": "live",
    }
    monkeypatch.setitem(
        api.app.dependency_overrides,
        deps.get_dish_store,
        lambda: type("S", (), {"get": staticmethod(lambda _id: dish)})(),
    )
    body = check(api, headers, "empty-en-ur-dairy").json()
    assert body["status"] == "DANGER"
    assert "missing_ingredients" in body["reasons"]


def test_malformed_urdu_ingredients_is_unavailable_not_safe(api):
    headers = login_headers(api)
    stores.upsert_dish(make_dish(dish_id="bad-ur", ingredients=["rice"], ingredients_ur=[""]))
    body = check(api, headers, "bad-ur").json()
    assert body["status"] == "UNAVAILABLE"
    assert "invalid_dish_data" in body["reasons"]


def test_valid_bilingual_dish_without_matching_allergen_is_safe(api):
    headers = login_headers(api)
    stores.upsert_dish(make_dish(dish_id="safe-bi", ingredients=["rice", "chicken"], ingredients_ur=["چاول", "مرغی"]))
    body = check(api, headers, "safe-bi").json()
    assert body["status"] == "SAFE"
    assert body["blocked"] is False
    assert all(i["risk"] == "SAFE" for i in body["ingredients"])


def test_malformed_non_list_ingredients_does_not_500_or_return_safe(api, monkeypatch):
    headers = login_headers(api)
    dish = {
        "id": "non-list-ing",
        "ingredients": 123,
        "ingredientsUr": "not-a-list",
        "allergens": [],
        "traces": [],
        "updatedAt": now().isoformat(),
        "lifecycleState": "live",
    }
    monkeypatch.setitem(
        api.app.dependency_overrides,
        deps.get_dish_store,
        lambda: type("S", (), {"get": staticmethod(lambda _id: dish)})(),
    )
    res = check(api, headers, "non-list-ing")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "UNAVAILABLE"
    assert body["ingredients"] == []


def test_non_string_ingredient_item_not_emitted_as_safe(api, monkeypatch):
    headers = login_headers(api)
    dish = {
        "id": "non-str-item",
        "ingredients": ["milk", 123, ""],
        "ingredientsUr": [],
        "allergens": [],
        "traces": [],
        "updatedAt": now().isoformat(),
        "lifecycleState": "live",
    }
    monkeypatch.setitem(
        api.app.dependency_overrides,
        deps.get_dish_store,
        lambda: type("S", (), {"get": staticmethod(lambda _id: dish)})(),
    )
    res = check(api, headers, "non-str-item")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "DANGER"
    assert [i["ingredient"] for i in body["ingredients"]] == ["milk"]
    assert body["ingredients"][0]["risk"] == "DANGER"


def test_bilingual_parallel_english_ingredient_marked_danger_when_urdu_matches(api):
    headers = login_headers(api)
    stores.upsert_dish(
        make_dish(
            dish_id="bi-sync",
            ingredients=["rice", "white sauce"],
            ingredients_ur=["چاول", "دودھ"],
        )
    )
    body = check(api, headers, "bi-sync").json()
    assert body["status"] == "DANGER"
    risks = {i["ingredient"]: i for i in body["ingredients"]}
    assert risks["دودھ"]["risk"] == "DANGER"
    assert risks["white sauce"]["risk"] == "DANGER"
    assert "dairy" in risks["white sauce"]["allergenIds"]
    assert risks["rice"]["risk"] == "SAFE"


@pytest.mark.parametrize("ur_value", [None, []], ids=["null-ur", "empty-ur"])
def test_live_dish_with_empty_or_null_urdu_ingredients_returns_unavailable(api, monkeypatch, ur_value):
    headers = login_headers(api)
    dish = {
        "id": "missing-ur",
        "ingredients": ["rice"],
        "ingredientsUr": ur_value,
        "allergens": [],
        "traces": [],
        "updatedAt": now().isoformat(),
        "lifecycleState": "live",
    }
    monkeypatch.setitem(
        api.app.dependency_overrides,
        deps.get_dish_store,
        lambda: type("S", (), {"get": staticmethod(lambda _id: dish)})(),
    )
    body = check(api, headers, "missing-ur").json()
    assert body["status"] == "UNAVAILABLE"
    assert "missing_ingredients" in body["reasons"]


def test_live_dish_with_omitted_urdu_ingredients_returns_unavailable(api, monkeypatch):
    headers = login_headers(api)
    dish = {
        "id": "omitted-ur",
        "ingredients": ["rice"],
        "allergens": [],
        "traces": [],
        "updatedAt": now().isoformat(),
        "lifecycleState": "live",
    }
    monkeypatch.setitem(
        api.app.dependency_overrides,
        deps.get_dish_store,
        lambda: type("S", (), {"get": staticmethod(lambda _id: dish)})(),
    )
    body = check(api, headers, "omitted-ur").json()
    assert body["status"] == "UNAVAILABLE"
    assert "missing_ingredients" in body["reasons"]


def test_live_dish_missing_urdu_with_empty_profile_never_safe(api, monkeypatch):
    headers = login_headers(api, with_profile=False)
    api.put(
        "/profile",
        headers=headers,
        json={"allergenIds": [], "calorieGoal": 2000, "dietType": "maintenance", "language": "en"},
    )
    dish = {
        "id": "empty-ur-empty-prof",
        "ingredients": ["rice"],
        "ingredientsUr": [],
        "allergens": [],
        "traces": [],
        "updatedAt": now().isoformat(),
        "lifecycleState": "live",
    }
    monkeypatch.setitem(
        api.app.dependency_overrides,
        deps.get_dish_store,
        lambda: type("S", (), {"get": staticmethod(lambda _id: dish)})(),
    )
    body = check(api, headers, "empty-ur-empty-prof").json()
    assert body["status"] == "UNAVAILABLE"
    assert "missing_ingredients" in body["reasons"]


@pytest.mark.parametrize("ur_value", [[], None, "malformed"], ids=["empty-ur", "null-ur", "malformed-ur"])
def test_english_match_with_missing_or_malformed_urdu_stays_danger(api, monkeypatch, ur_value):
    headers = login_headers(api)
    dish = {
        "id": "en-match-bad-ur",
        "ingredients": ["milk"],
        "ingredientsUr": ur_value,
        "allergens": [],
        "traces": [],
        "updatedAt": now().isoformat(),
        "lifecycleState": "live",
    }
    monkeypatch.setitem(
        api.app.dependency_overrides,
        deps.get_dish_store,
        lambda: type("S", (), {"get": staticmethod(lambda _id: dish)})(),
    )
    body = check(api, headers, "en-match-bad-ur").json()
    assert body["status"] == "DANGER"
    assert any(m["allergenId"] == "dairy" for m in body["matches"])


@pytest.mark.parametrize("en_value", [[], None, "malformed"], ids=["empty-en", "null-en", "malformed-en"])
def test_urdu_match_with_missing_or_malformed_english_stays_danger(api, monkeypatch, en_value):
    headers = login_headers(api)
    dish = {
        "id": "ur-match-bad-en",
        "ingredients": en_value,
        "ingredientsUr": ["دودھ"],
        "allergens": [],
        "traces": [],
        "updatedAt": now().isoformat(),
        "lifecycleState": "live",
    }
    monkeypatch.setitem(
        api.app.dependency_overrides,
        deps.get_dish_store,
        lambda: type("S", (), {"get": staticmethod(lambda _id: dish)})(),
    )
    body = check(api, headers, "ur-match-bad-en").json()
    assert body["status"] == "DANGER"
    assert any(m["allergenId"] == "dairy" for m in body["matches"])


@pytest.mark.parametrize(
    "urdu_ing",
    ["گندم", "گندم\u200cروٹی", "چاول، گندم۔"],
    ids=["gandum-exact", "gandum-zwnj", "gandum-punct"],
)
def test_urdu_gandum_gluten_variants_return_danger(api, urdu_ing):
    headers = login_headers(api, with_profile=False)
    api.put(
        "/profile",
        headers=headers,
        json={"allergenIds": ["gluten"], "calorieGoal": 2000, "dietType": "maintenance", "language": "en"},
    )
    stores.upsert_dish(
        make_dish(
            dish_id="gandum-dish",
            ingredients=["roti"],
            ingredients_ur=[urdu_ing],
        )
    )
    body = check(api, headers, "gandum-dish").json()
    assert body["status"] == "DANGER"
    assert any(m["allergenId"] == "gluten" and m["term"] == "گندم" for m in body["matches"])
    risks = {i["ingredient"]: i for i in body["ingredients"]}
    assert risks[urdu_ing]["risk"] == "DANGER"
    assert risks["roti"]["risk"] == "DANGER"


def _raw_dish_doc(dish_id, **overrides):
    doc = {
        "id": dish_id,
        "name": {"en": "Raw Dish", "ur": "خام ڈش"},
        "description": {"en": "Raw synthetic dish", "ur": "ٹیسٹ"},
        "ingredients": ["rice"],
        "ingredients_ur": ["چاول"],
        "allergen_ids": [],
        "trace_flags": [],
        "nutrition": {
            "calories_kcal": 300,
            "protein_g": 10,
            "carbs_g": 40,
            "fat_g": 8,
            "fiber_g": 2,
            "sugar_g": 1,
        },
        "category": "Pakistani Food",
        "thumbnail_url": "https://example.com/t.jpg",
        "poster_url": "https://example.com/p.jpg",
        "glb_url": "https://example.com/m.glb",
        "lifecycle_state": "live",
        "updated_at": now(),
    }
    doc.update(overrides)
    return doc


@pytest.mark.parametrize(
    ("dish_id", "overrides"),
    [
        ("raw-en-milk-null-ur", {"ingredients": ["milk"], "ingredients_ur": None}),
        ("raw-en-milk-bad-ur", {"ingredients": ["milk"], "ingredients_ur": "not-a-list"}),
        ("raw-ur-dairy-empty-en", {"ingredients": [], "ingredients_ur": ["دودھ"]}),
        ("raw-ur-dairy-bad-en", {"ingredients": "not-a-list", "ingredients_ur": ["دودھ"]}),
        ("raw-mixed-nonstring-en", {"ingredients": ["milk", 123], "ingredients_ur": ["چاول"]}),
        ("raw-mixed-nonstring-ur", {"ingredients": ["rice"], "ingredients_ur": ["دودھ", 123]}),
        ("raw-mismatched-len-match", {"ingredients": ["rice", "chicken"], "ingredients_ur": ["چاول", "مرغی", "دودھ"]}),
    ],
)
def test_store_dishes_preserves_danger_on_malformed_mongo_record(api, db, dish_id, overrides):
    headers = login_headers(api)
    db.dishes.insert_one(_raw_dish_doc(dish_id, **overrides))
    res = check(api, headers, dish_id)
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "DANGER"
    assert any(m["allergenId"] == "dairy" for m in body["matches"])


@pytest.mark.parametrize(
    ("dish_id", "overrides"),
    [
        ("raw-safe-null-ur", {"ingredients": ["rice"], "ingredients_ur": None}),
        ("raw-safe-bad-ur", {"ingredients": ["rice"], "ingredients_ur": "not-a-list"}),
        ("raw-safe-nonstring", {"ingredients": ["rice", 123], "ingredients_ur": ["چاول", "پانی"]}),
        ("raw-safe-mismatch-len", {"ingredients": ["rice", "chicken"], "ingredients_ur": ["چاول"]}),
    ],
)
def test_store_dishes_malformed_record_without_match_returns_unavailable(api, db, dish_id, overrides):
    headers = login_headers(api)
    db.dishes.insert_one(_raw_dish_doc(dish_id, **overrides))
    res = check(api, headers, dish_id)
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "UNAVAILABLE"
    assert body["blocked"] is False
    assert body["requiresStaffConfirmation"] is True


@pytest.mark.parametrize(
    ("dish_id", "overrides"),
    [
        ("raw-tf-dict", {"trace_flags": [{"bad": 1}]}),
        ("raw-tf-list", {"trace_flags": [["shared_fryer"]]}),
        ("raw-tf-int", {"trace_flags": [123]}),
        ("raw-st-unhashable-aid", {"updated_at": None, "traces": [{"allergenId": {"id": "dairy"}, "flag": "shared_fryer"}]}),
        ("raw-st-unhashable-flag", {"updated_at": None, "traces": [{"allergenId": "dairy", "flag": ["shared_fryer"]}]}),
        ("raw-st-invalid-types", {"updated_at": None, "traces": [{"allergenId": "unknown", "flag": 123}, "not-a-dict"]}),
    ],
)
def test_store_dishes_malformed_traces_without_match_return_unavailable_not_500(api, db, dish_id, overrides):
    headers = login_headers(api)
    db.dishes.insert_one(_raw_dish_doc(dish_id, **overrides))
    res = check(api, headers, dish_id)
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "UNAVAILABLE"
    assert "invalid_dish_data" in body["reasons"]


@pytest.mark.parametrize(
    ("dish_id", "overrides"),
    [
        ("raw-tf-dict-danger", {"ingredients": ["milk"], "trace_flags": [{"bad": 1}]}),
        ("raw-tf-list-danger", {"ingredients": ["milk"], "trace_flags": [["shared_fryer"]]}),
        ("raw-st-unhashable-danger", {"ingredients": ["milk"], "traces": [{"allergenId": "dairy", "flag": {"bad": 1}}]}),
    ],
)
def test_store_dishes_malformed_traces_with_match_return_danger_not_500(api, db, dish_id, overrides):
    headers = login_headers(api)
    db.dishes.insert_one(_raw_dish_doc(dish_id, **overrides))
    res = check(api, headers, dish_id)
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "DANGER"
    assert any(m["allergenId"] == "dairy" for m in body["matches"])
