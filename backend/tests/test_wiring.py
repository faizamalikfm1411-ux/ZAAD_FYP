"""S2-KF-10 / S2-KF-12: Guardian and intake routes on the REAL stores (mongomock), auth overridden."""
from datetime import datetime, timezone

import mongomock
import pytest
from fastapi.testclient import TestClient

from app import stores
from app.auth import get_current_user_id
from app.main import app
from app.schemas import Dish, LocalizedText, Nutrition, Profile

FRESH = datetime.now(timezone.utc)
OLD = datetime(2026, 1, 1, tzinfo=timezone.utc)


def dish(id, ings, allergens=(), flags=(), cal=500, updated=None):
    return Dish(id=id, name=LocalizedText(en=id, ur=""), description=LocalizedText(en="", ur=""), ingredients=list(ings),
                allergen_ids=list(allergens), trace_flags=list(flags),
                nutrition=Nutrition(calories_kcal=cal, protein_g=20, carbs_g=50, fat_g=10, sugar_g=5),
                category="Pakistani Food", thumbnail_url="", poster_url="", glb_url="", updated_at=updated or FRESH)


def profile(uid, allergens, goal=2000, diet="maintenance", complete=True):
    return Profile(user_id=uid, allergen_ids=list(allergens), calorie_goal=goal, diet_type=diet, language="en",
                   profile_complete=complete, updated_at=FRESH)


@pytest.fixture
def client(monkeypatch):
    db = mongomock.MongoClient().zaad
    monkeypatch.setattr(stores, "get_db", lambda: db)
    for d in [dish("biryani", ["basmati rice", "chicken", "ghee"], ["dairy"], cal=650),
              dish("fries", ["potato", "oil"], flags=["shared_fryer"], cal=300),
              dish("salad", ["lettuce", "cucumber"], cal=100),
              dish("old", ["rice"], updated=OLD)]:
        stores.upsert_dish(d)
    stores.save_profile(profile("dairy_user", ["dairy"], goal=1000))
    stores.save_profile(profile("no_allergy", [], goal=1000))
    stores.save_profile(profile("half", ["dairy"], complete=False))
    stores.save_profile(profile("peanut_user", ["peanuts"]))  # id not in the shared rules
    current = {"uid": "dairy_user"}
    app.dependency_overrides[get_current_user_id] = lambda: current["uid"]
    c = TestClient(app)
    c.as_user = lambda uid: current.update(uid=uid)
    yield c
    app.dependency_overrides.clear()


def check(c, dish_id):
    r = c.post("/allergy/check", json={"dishId": dish_id})
    assert r.status_code == 200
    return r.json()


def test_dairy_dish_is_danger_for_dairy_user(client):
    j = check(client, "biryani")
    assert j["status"] == "DANGER" and j["blocked"] is True


def test_same_dish_is_safe_for_user_without_allergies(client):
    client.as_user("no_allergy")
    assert check(client, "biryani")["status"] == "SAFE"


def test_flat_trace_flag_gives_caution_for_user_with_allergens(client):
    j = check(client, "fries")
    assert j["status"] == "CAUTION" and j["traces"] == [{"allergenId": "dairy", "flag": "shared_fryer"}]


def test_flat_trace_flag_is_ignored_when_user_has_no_allergens(client):
    client.as_user("no_allergy")
    assert check(client, "fries")["status"] == "SAFE"


def test_clean_dish_safe(client):
    assert check(client, "salad")["status"] == "SAFE"


def test_stale_dish_unavailable(client):
    j = check(client, "old")
    assert j["status"] == "UNAVAILABLE" and j["reasons"] == ["stale_data"]


def test_incomplete_profile_unavailable(client):
    client.as_user("half")
    j = check(client, "salad")
    assert j["status"] == "UNAVAILABLE" and "no_profile" in j["reasons"]


def test_unknown_allergen_id_in_profile_unavailable(client):
    client.as_user("peanut_user")
    j = check(client, "salad")
    assert j["status"] == "UNAVAILABLE" and "unknown_allergen_id" in j["reasons"]


def test_unknown_dish_404_and_no_token_401(client):
    assert client.post("/allergy/check", json={"dishId": "zzz"}).status_code == 404
    app.dependency_overrides.clear()
    assert TestClient(app).post("/allergy/check", json={"dishId": "salad"}).status_code == 401


def test_intake_flow_persists_in_mongo(client):
    a = client.post("/intake/confirm", json={"dishId": "biryani", "idempotencyKey": "k1"}).json()
    b = client.post("/intake/confirm", json={"dishId": "biryani", "idempotencyKey": "k1"}).json()
    assert a["applied"] and not b["applied"] and b["consumedTotal"] == 650 and b["remaining"] == 350
    t = client.get("/intake/today").json()
    assert t["consumedTotal"] == 650 and len(t["entries"]) == 1
    e = client.post("/intake/evaluate", json={"dishId": "biryani"}).json()
    assert e["status"] == "OVER_BUDGET"      # 350 left, dish is 650
    u = client.post("/intake/undo", json={"idempotencyKey": "k1"}).json()
    assert u["applied"] and u["consumedTotal"] == 0


def test_intake_needs_a_complete_profile_never_a_default_goal(client):
    for uid in ("half", "ghost"):   # incomplete profile, no profile
        client.as_user(uid)
        r = client.get("/intake/today")
        assert r.status_code == 409 and r.json()["detail"] == "profile_incomplete"


# ---- T2: dish_to_engine preserves category for search_dishes, recommend, and taste fingerprint ----
def test_dish_to_engine_preserves_category_and_existing_fields():
    from app.api.deps import dish_to_engine
    d = Dish(
        id="kheer",
        name=LocalizedText(en="Rice Kheer", ur="چاول کی کھیر"),
        description=LocalizedText(en="Sweet pudding", ur="میٹھی کھیر"),
        ingredients=["rice", "sugar"],
        allergen_ids=[],
        trace_flags=["shared_kitchen"],
        nutrition=Nutrition(calories_kcal=300, protein_g=6, carbs_g=55, fat_g=4, sugar_g=22),
        category="Desserts",
        thumbnail_url="",
        poster_url="",
        glb_url="",
        updated_at=FRESH,
    )
    mapped = dish_to_engine(d)
    assert mapped == {
        "id": "kheer",
        "nameEn": "Rice Kheer",
        "nameUr": "چاول کی کھیر",
        "category": "Desserts",
        "ingredients": ["rice", "sugar"],
        "allergens": [],
        "traceFlags": ["shared_kitchen"],
        "calories": 300.0,
        "protein": 6.0,
        "carbs": 55.0,
        "fat": 4.0,
        "sugar": 22.0,
        "updatedAt": FRESH.isoformat(),
    }


def test_dish_to_engine_handles_missing_or_none_category_safely():
    from types import SimpleNamespace
    from app.api.deps import dish_to_engine
    base = dict(
        id="plain",
        name=LocalizedText(en="Plain Dish", ur=""),
        ingredients=["rice"],
        allergen_ids=[],
        trace_flags=[],
        nutrition=Nutrition(calories_kcal=200, protein_g=5, carbs_g=40, fat_g=2, sugar_g=1),
        updated_at=FRESH,
    )
    assert dish_to_engine(SimpleNamespace(**base))["category"] is None
    assert dish_to_engine(SimpleNamespace(**base, category=None))["category"] is None


def test_mapped_mongo_dishes_work_with_search_recommend_and_fingerprint(monkeypatch):
    from app.api import deps
    from app.api.allergy import guardian_result
    from app.aria.tools import ToolContext, run_tool
    from app.memory.fingerprint import derive_fingerprint
    from app.recommend import recommend

    db = mongomock.MongoClient().zaad
    monkeypatch.setattr(stores, "get_db", lambda: db)
    for d in [
        Dish(id="kebab", name=LocalizedText(en="Seekh Kebab", ur="سیخ کباب"), description=LocalizedText(en="", ur=""),
             ingredients=["beef", "spices"], allergen_ids=[], trace_flags=[],
             nutrition=Nutrition(calories_kcal=320, protein_g=28, carbs_g=5, fat_g=14, sugar_g=1),
             category="Pakistani Food", thumbnail_url="", poster_url="", glb_url="", updated_at=FRESH),
        Dish(id="fries", name=LocalizedText(en="French Fries", ur="فرینچ فرائز"), description=LocalizedText(en="", ur=""),
             ingredients=["potato", "oil"], allergen_ids=[], trace_flags=[],
             nutrition=Nutrition(calories_kcal=400, protein_g=5, carbs_g=50, fat_g=18, sugar_g=1),
             category="Fast Food", thumbnail_url="", poster_url="", glb_url="", updated_at=FRESH),
        Dish(id="chaat", name=LocalizedText(en="Fruit Chaat", ur="فروٹ چاٹ"), description=LocalizedText(en="", ur=""),
             ingredients=["apple", "banana"], allergen_ids=[], trace_flags=[],
             nutrition=Nutrition(calories_kcal=150, protein_g=2, carbs_g=35, fat_g=1, sugar_g=20),
             category="Desserts", thumbnail_url="", poster_url="", glb_url="", updated_at=FRESH),
    ]:
        stores.upsert_dish(d)

    dish_store = deps.StoreDishes()
    mapped_dishes = dish_store.all()
    rules = deps.get_rules()
    profile_eng = {"allergens": []}

    # 1. ARIA search_dishes category filter works on mapped MongoDB Dish objects
    ctx = ToolContext(dishes=mapped_dishes, engine_profile=profile_eng, session_src=None, rules=rules, now=FRESH, hour=13)
    res_search = run_tool("search_dishes", {"category": "Desserts"}, ctx)
    assert [x["dishId"] for x in res_search["dishes"]] == ["chaat"]
    assert res_search["dishes"][0]["category"] == "Desserts"

    # 2. Recommendation category filter works on mapped MongoDB Dish objects
    res_rec = recommend(
        mapped_dishes,
        lambda item: guardian_result(item, profile_eng, rules, FRESH)["status"],
        goal=2000,
        remaining=2000,
        fingerprint=None,
        hour=13,
        query={"category": "Fast Food"},
    )
    assert [x["dishId"] for x in res_rec["items"]] == ["fries"]

    # 3. Taste fingerprint derives topCuisine and cuisine shares from mapped MongoDB Dish objects
    fp = derive_fingerprint(
        [{"type": "consumed", "dishId": "kebab", "occurredAt": FRESH.isoformat()}],
        dish_store.get,
    )
    assert fp["topCuisine"] == "Pakistani Food"
    assert fp["cuisine"]["Pakistani Food"] == 1.0
