from datetime import datetime, timezone

from app import stores
from app.schemas import Dish, LocalizedText, Nutrition


def make_dish(dish_id, updated, state="live", ur=None):
    return Dish(
        id=dish_id,
        name=LocalizedText(en=f"Dish {dish_id}", ur="ur-name"),
        description=LocalizedText(en="Description", ur="ur-text"),
        ingredients=["rice", "chicken"],
        ingredients_ur=ur or [],
        allergen_ids=["dairy"],
        trace_flags=[],
        nutrition=Nutrition(
            calories_kcal=500, protein_g=25, carbs_g=60, fat_g=15, fiber_g=3.5, sugar_g=3
        ),
        category="Pakistani Food",
        thumbnail_url="https://example.com/t.jpg",
        poster_url="https://example.com/p.jpg",
        glb_url="https://example.com/m.glb",
        lifecycle_state=state,
        updated_at=updated,
    )


EARLY = datetime(2026, 11, 24, 9, 0, tzinfo=timezone.utc)
LATE = datetime(2026, 11, 25, 10, 30, tzinfo=timezone.utc)


def auth(api):
    r = api.post(
        "/auth/register",
        json={"email": "sara@example.com", "password": "correct-horse-battery"},
    )
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_menu_requires_a_token_in_the_shared_error_shape(api):
    r = api.get("/menu")
    assert r.status_code == 401
    assert r.json() == {
        "code": "unauthorized",
        "message": "Not authenticated",
        "fieldErrors": [],
        "detail": "Not authenticated",
    }


def test_guardian_checks_urdu_only_match():
    from app.api.allergy import guardian_result, _ingredient_risks
    from app.api.deps import dish_to_engine
    from app.guardian import load_default_rules
    now = datetime.now(timezone.utc)
    dish = make_dish("ur-only", now, ur=["\u062f\u0648\u062f\u06be", "chicken"])
    dish.allergen_ids = []
    row = dish_to_engine(dish)
    result = guardian_result(row, {"allergens": ["dairy"]}, load_default_rules(), now)
    assert result["status"] == "DANGER"
    risks = _ingredient_risks(row, result["matches"])
    assert len(risks) == 2
    assert risks[0]["allergenIds"] == ["dairy"]


def test_dish_requires_a_token(api):
    assert api.get("/dishes/anything").status_code == 401


def test_empty_menu_is_stale_not_an_error(api):
    r = api.get("/menu", headers=auth(api))
    assert r.status_code == 200
    assert r.json()["dishes"] == []
    assert r.json()["updatedAt"].startswith("1970-01-01T00:00:00")


def test_menu_lists_dishes_with_english_urdu_allergens_and_glb(api):
    stores.upsert_dish(make_dish("d1", EARLY))
    dish = api.get("/menu", headers=auth(api)).json()["dishes"][0]
    assert dish["id"] == "d1"
    assert dish["name"] == {"en": "Dish d1", "ur": "ur-name"}
    assert dish["description"]["ur"] == "ur-text"
    assert dish["allergenIds"] == ["dairy"]
    assert dish["glbUrl"] == "https://example.com/m.glb"
    assert dish["thumbnailUrl"] and dish["posterUrl"]
    assert dish["category"] == "Pakistani Food"
    assert dish["nutrition"]["caloriesKcal"] == 500


def test_nutrition_has_the_six_srs_values(api):
    stores.upsert_dish(make_dish("d1", EARLY))
    nutrition = api.get("/dishes/d1", headers=auth(api)).json()["nutrition"]
    assert set(nutrition) == {"caloriesKcal", "proteinG", "carbsG", "fatG", "fiberG", "sugarG"}
    assert nutrition["fiberG"] == 3.5


def test_urdu_ingredients_are_returned(api):
    stores.upsert_dish(make_dish("d1", EARLY, ur=["urdu-1", "urdu-2"]))
    dish = api.get("/dishes/d1", headers=auth(api)).json()
    assert dish["ingredientsUr"] == ["urdu-1", "urdu-2"]


def test_menu_is_sorted_by_id(api):
    for dish_id in ["b", "c", "a"]:
        stores.upsert_dish(make_dish(dish_id, EARLY))
    ids = [d["id"] for d in api.get("/menu", headers=auth(api)).json()["dishes"]]
    assert ids == ["a", "b", "c"]


def test_menu_updated_at_is_the_latest_dish_time(api):
    stores.upsert_dish(make_dish("d1", EARLY))
    stores.upsert_dish(make_dish("d2", LATE))
    body = api.get("/menu", headers=auth(api)).json()
    assert body["updatedAt"].startswith("2026-11-25T10:30:00")


def test_draft_dishes_are_not_on_the_menu(api):
    stores.upsert_dish(make_dish("live-1", EARLY))
    stores.upsert_dish(make_dish("draft-1", EARLY, state="draft"))
    ids = [d["id"] for d in api.get("/menu", headers=auth(api)).json()["dishes"]]
    assert ids == ["live-1"]


def test_dish_by_id_returns_the_full_dish(api):
    stores.upsert_dish(make_dish("d1", EARLY))
    r = api.get("/dishes/d1", headers=auth(api))
    assert r.status_code == 200
    assert r.json()["id"] == "d1"
    assert r.json()["updatedAt"].startswith("2026-11-24T09:00:00")


def test_draft_dish_by_id_is_404(api):
    stores.upsert_dish(make_dish("draft-1", EARLY, state="draft"))
    assert api.get("/dishes/draft-1", headers=auth(api)).status_code == 404


def test_unknown_dish_is_404_with_dish_not_found(api):
    r = api.get("/dishes/nope", headers=auth(api))
    assert r.status_code == 404
    assert r.json() == {"code": "dish_not_found", "message": "Dish not found", "fieldErrors": []}


def test_malformed_dish_by_id_is_404_not_500(api, db):
    db.dishes.insert_one({"id": "broken", "lifecycle_state": "live"})
    r = api.get("/dishes/broken", headers=auth(api))
    assert r.status_code == 404
    assert r.json() == {"code": "dish_not_found", "message": "Dish not found", "fieldErrors": []}


def test_dish_by_id_db_outage_is_not_disguised_as_404(api, monkeypatch):
    from fastapi.testclient import TestClient
    from pymongo.errors import PyMongoError
    from app.main import app

    headers = auth(api)

    def db_down(dish_id):
        raise PyMongoError("database unavailable")

    monkeypatch.setattr(stores, "get_dish", db_down)
    with TestClient(app, raise_server_exceptions=False) as raw_client:
        r = raw_client.get("/dishes/d1", headers=headers)
    assert r.status_code == 500
    assert r.status_code != 404
