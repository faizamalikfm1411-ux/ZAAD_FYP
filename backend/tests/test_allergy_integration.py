from datetime import datetime, timedelta, timezone

from api import deps
from app import stores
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


def make_dish(dish_id="d1", ingredients=None, allergens=None, state="live",
              updated=None, trace_flags=None):
    return Dish(
        id=dish_id,
        name=LocalizedText(en="Dish", ur="x"),
        description=LocalizedText(en="Text", ur="x"),
        ingredients=ingredients if ingredients is not None else ["rice"],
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


def test_old_style_trace_flags_are_unavailable(api):
    headers = login_headers(api)
    stores.upsert_dish(make_dish(trace_flags=["shared_fryer"]))
    assert check(api, headers).json()["status"] == "UNAVAILABLE"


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


def test_existing_routes_still_work(api):
    headers = login_headers(api)
    assert api.get("/health").status_code == 200
    assert api.get("/profile", headers=headers).status_code == 200
    assert api.get("/menu", headers=headers).status_code == 200