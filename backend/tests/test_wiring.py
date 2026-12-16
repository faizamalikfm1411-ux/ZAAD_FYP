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


def dish(id, ings, allergens=(), flags=(), cal=500, updated=None, ings_ur=None):
    ur = list(ings_ur) if ings_ur is not None else ["اجزاء"] * len(ings)
    return Dish(id=id, name=LocalizedText(en=id, ur=""), description=LocalizedText(en="", ur=""), ingredients=list(ings),
                ingredients_ur=ur, allergen_ids=list(allergens), trace_flags=list(flags),
                nutrition=Nutrition(calories_kcal=cal, protein_g=20, carbs_g=50, fat_g=10, fiber_g=2, sugar_g=5),
                category="Pakistani Food", thumbnail_url="", poster_url="", glb_url="", lifecycle_state="live",
                updated_at=updated or FRESH)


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
