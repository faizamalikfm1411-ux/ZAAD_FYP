"""Tests for GET /recommendations?hunger= (S4-FM-29, FR-REC-01 to FR-REC-09).

Covers authentication, query validation, strict Guardian exclusion of DANGER/CAUTION/UNAVAILABLE/draft/stale
dishes, calorie budget filtering, optional hunger 1-5 & time-of-day ordering, bilingual en/ur reasons,
pluggable ranker hook, and full integration with auth/profile/intake stores.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from api import deps
from app.main import app
from scripts.seed_dishes import seed

NOW = datetime(2026, 12, 8, 8, 0, tzinfo=timezone.utc)  # 13:00 Asia/Karachi (lunch)
FRESH = "2026-12-07T10:00:00Z"
STALE = "2026-10-01T08:00:00Z"
STAGING_SEED = Path(__file__).resolve().parents[1] / "seed" / "dishes.staging-test.json"


class FakeDishStore:
    def __init__(self, rows: list[dict]):
        self._rows = list(rows)
        self._by_id = {d["id"]: d for d in rows}

    def get(self, dish_id: str) -> dict | None:
        return self._by_id.get(dish_id)

    def all(self) -> list[dict]:
        return list(self._rows)


class FakeProfileStore:
    def __init__(self, profiles: dict[str, dict | None]):
        self._profiles = dict(profiles)

    def get(self, user_id: str) -> dict | None:
        return self._profiles.get(user_id)


def make_dish(
    dish_id: str,
    *,
    ingredients=None,
    allergens=None,
    trace_flags=None,
    calories=400.0,
    lifecycle_state="live",
    updated_at=FRESH,
) -> dict:
    return {
        "id": dish_id,
        "nameEn": dish_id,
        "nameUr": "ٹیسٹ",
        "category": "Pakistani Food",
        "ingredients": ["rice", "chicken"] if ingredients is None else ingredients,
        "allergens": [] if allergens is None else allergens,
        "traces": [],
        "traceFlags": [] if trace_flags is None else trace_flags,
        "calories": calories,
        "protein": 20.0,
        "carbs": 45.0,
        "fat": 10.0,
        "fiber": 2.0,
        "sugar": 3.0,
        "lifecycleState": lifecycle_state,
        "updatedAt": updated_at,
    }


def make_client(dishes: list[dict], profile: dict | None, *, intake=None, now=NOW, ranker=None):
    intake_store = intake if intake is not None else deps.InMemoryIntakeStore()
    overrides = {
        deps.get_user_id: lambda: "u-test",
        deps.get_dish_store: lambda: FakeDishStore(dishes),
        deps.get_profile_store: lambda: FakeProfileStore({"u-test": profile}),
        deps.get_intake_store: lambda: intake_store,
        deps.get_now: lambda: now,
        deps.get_recommendation_ranker: lambda: ranker,
    }
    app.dependency_overrides.update(overrides)
    return TestClient(app), overrides


def _clear(overrides):
    for key in overrides:
        app.dependency_overrides.pop(key, None)


def test_recommendations_requires_auth(api):
    r = api.get("/recommendations")
    assert r.status_code == 401


def test_recommendations_validates_hunger_range():
    profile = {"allergens": [], "dailyCalorieGoal": 2000, "dietType": "maintenance", "language": "en"}
    client, overrides = make_client([make_dish("safe-1")], profile)
    try:
        assert client.get("/recommendations?hunger=0").status_code == 422
        assert client.get("/recommendations?hunger=6").status_code == 422
        assert client.get("/recommendations?hunger=high").status_code == 422
        assert client.get("/recommendations?hunger=3").status_code == 200
    finally:
        _clear(overrides)


def test_excludes_danger_hidden_allergen_caution_stale_and_draft_dishes():
    profile = {
        "allergens": ["dairy", "sesame"],
        "dailyCalorieGoal": 2000,
        "dietType": "maintenance",
        "language": "en",
    }
    dishes = [
        make_dish("safe-rice", ingredients=["basmati rice", "chicken"], calories=450),
        make_dish("danger-direct", ingredients=["chicken", "yogurt"], allergens=["dairy"], calories=400),
        make_dish("danger-hidden-ghee", ingredients=["rice", "ghee"], allergens=[], calories=420),
        make_dish("danger-hidden-tahini", ingredients=["chicken", "tahini"], allergens=[], calories=410),
        make_dish("caution-fryer", ingredients=["potato", "oil"], trace_flags=["shared_fryer"], calories=350),
        make_dish("stale-salad", ingredients=["apple"], updated_at=STALE, calories=180),
        make_dish("draft-kebab", ingredients=["chicken"], lifecycle_state="draft", calories=320),
    ]
    client, overrides = make_client(dishes, profile)
    try:
        r = client.get("/recommendations")
        assert r.status_code == 200
        body = r.json()
        assert body["language"] == "en"
        assert [item["dishId"] for item in body["recommendations"]] == ["safe-rice"]
        assert body["recommendations"][0]["rank"] == 1
        assert body["recommendations"][0]["reason"]
    finally:
        _clear(overrides)


def test_excludes_over_budget_dishes_and_returns_empty_message_when_none_fit():
    profile = {"allergens": [], "dailyCalorieGoal": 1000, "dietType": "weight_loss", "language": "en"}
    intake = deps.InMemoryIntakeStore()
    day = NOW.astimezone(deps.DAY_TZ).date().isoformat()
    intake.add("u-test", day, {"confirmationId": "c1", "dishId": "x", "calories": 700})  # 300 kcal left
    dishes = [
        make_dish("light-soup", calories=250),
        make_dish("heavy-platter", calories=650),
    ]
    client, overrides = make_client(dishes, profile, intake=intake)
    try:
        r = client.get("/recommendations")
        assert r.status_code == 200
        assert [item["dishId"] for item in r.json()["recommendations"]] == ["light-soup"]

        intake.add("u-test", day, {"confirmationId": "c2", "dishId": "y", "calories": 350})  # -50 kcal left
        empty = client.get("/recommendations")
        assert empty.status_code == 200
        assert empty.json()["recommendations"] == []
        assert empty.json()["message"]
    finally:
        _clear(overrides)


def test_hunger_level_shifts_simple_ordering_between_light_and_hearty():
    profile = {"allergens": [], "dailyCalorieGoal": 2000, "dietType": "maintenance", "language": "en"}
    dishes = [
        make_dish("light-bowl", calories=260),
        make_dish("hearty-platter", calories=780),
    ]
    client, overrides = make_client(dishes, profile)
    try:
        low = client.get("/recommendations?hunger=1").json()["recommendations"]
        high = client.get("/recommendations?hunger=5").json()["recommendations"]
        assert low[0]["dishId"] == "light-bowl"
        assert high[0]["dishId"] == "hearty-platter"
    finally:
        _clear(overrides)


def test_urdu_profile_returns_urdu_reasons_and_empty_message():
    profile = {"allergens": ["dairy"], "dailyCalorieGoal": 2000, "dietType": "maintenance", "language": "ur"}
    dishes = [make_dish("safe-rice", calories=420)]
    client, overrides = make_client(dishes, profile)
    try:
        r = client.get("/recommendations?hunger=2")
        assert r.status_code == 200
        body = r.json()
        assert body["language"] == "ur"
        reason = body["recommendations"][0]["reason"]
        assert any("\u0600" <= ch <= "\u06ff" for ch in reason)
    finally:
        _clear(overrides)

    # Empty state in Urdu when only a DANGER dish exists
    client2, overrides2 = make_client([make_dish("danger-milk", ingredients=["milk"])], profile)
    try:
        body2 = client2.get("/recommendations").json()
        assert body2["language"] == "ur"
        assert body2["recommendations"] == []
        assert any("\u0600" <= ch <= "\u06ff" for ch in body2["message"])
    finally:
        _clear(overrides2)


def test_missing_profile_never_returns_dishes():
    client, overrides = make_client([make_dish("safe-rice")], None)
    try:
        r = client.get("/recommendations")
        assert r.status_code == 200
        body = r.json()
        assert body["recommendations"] == []
        assert "profile" in body["message"].lower()
    finally:
        _clear(overrides)


def test_pluggable_ranker_cannot_reintroduce_danger_dishes():
    profile = {"allergens": ["dairy"], "dailyCalorieGoal": 2000, "dietType": "maintenance", "language": "en"}
    dishes = [
        make_dish("safe-a", calories=300),
        make_dish("safe-b", calories=450),
        make_dish("danger-dairy", ingredients=["ghee"], allergens=["dairy"], calories=350),
    ]

    def custom_ranker(safe_dishes, **kwargs):
        # Even if a buggy ranker tries to inject a DANGER dish ID, the endpoint drops it.
        assert all(d["id"] != "danger-dairy" for d in safe_dishes)
        return [
            {"dishId": "danger-dairy", "reason": "injected"},
            {"dishId": "safe-b", "reason": "Custom ranker top pick"},
            {"dishId": "safe-a", "reason": "Custom ranker second pick"},
        ]

    client, overrides = make_client(dishes, profile, ranker=custom_ranker)
    try:
        r = client.get("/recommendations")
        assert r.status_code == 200
        recs = r.json()["recommendations"]
        assert [x["dishId"] for x in recs] == ["safe-b", "safe-a"]
        assert recs[0] == {"dishId": "safe-b", "rank": 1, "reason": "Custom ranker top pick"}
    finally:
        _clear(overrides)


def test_end_to_end_recommendations_with_real_auth_profile_and_staging_seed(api, db):
    seed(STAGING_SEED)
    app.dependency_overrides[deps.get_now] = lambda: NOW
    try:
        reg = api.post("/auth/register", json={"email": "rec.user@example.com", "password": "password123"})
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['token']}"}

        put = api.put(
            "/profile",
            headers=headers,
            json={
                "allergenIds": ["dairy", "sesame"],
                "calorieGoal": 1200,
                "dietType": "weight_loss",
                "language": "en",
            },
        )
        assert put.status_code == 200

        # In dishes.staging-test.json:
        # - test-slice-rice-bowl: SAFE (450 kcal)
        # - test-slice-yogurt-curry: DANGER (dairy)
        # - test-slice-sesame-wrap: DANGER (sesame)
        # - test-slice-crispy-fries: CAUTION (shared_fryer trace)
        # - test-slice-stale-salad: UNAVAILABLE (stale timestamp)
        r = api.get("/recommendations?hunger=3", headers=headers)
        assert r.status_code == 200
        body = r.json()
        assert body["language"] == "en"
        assert [item["dishId"] for item in body["recommendations"]] == ["test-slice-rice-bowl"]
    finally:
        app.dependency_overrides.pop(deps.get_now, None)
