"""S3-KF-13: Combined two-profile Allergy Guardian + Calorie/Intake slice demo integration tests.

Exercises the real FastAPI `app` (`POST /allergy/check`, `POST /intake/evaluate`, `POST /intake/confirm`,
`POST /intake/undo`, `GET /intake/today`) wired to the production MongoDB store adapters (`StoreDishes`,
`StoreProfiles`, `MongoIntakeStore`) backed by `mongomock`.

Note: Uses synthetic menu fixtures with explicit expectations (never assumes K1-K5 are the final AR menu).
"""
from __future__ import annotations

from datetime import datetime, timezone

import mongomock
import pytest
from fastapi.testclient import TestClient

from app import stores
from app.api import deps
from app.auth import get_current_user_id
from app.main import app
from app.schemas import Dish, LocalizedText, Nutrition, Profile

NOW = datetime(2026, 12, 10, 8, 0, tzinfo=timezone.utc)
FRESH = datetime(2026, 12, 8, 8, 0, tzinfo=timezone.utc)
STALE = datetime(2026, 10, 1, 8, 0, tzinfo=timezone.utc)


def _dish(
    dish_id: str,
    name_en: str,
    name_ur: str,
    ingredients: list[str],
    allergen_ids: list[str],
    trace_flags: list[str],
    calories: float,
    updated_at: datetime = FRESH,
) -> Dish:
    return Dish(
        id=dish_id,
        name=LocalizedText(en=name_en, ur=name_ur),
        description=LocalizedText(en=f"Synthetic slice fixture: {name_en}.", ur=f"مصنوعی ڈش: {name_ur}۔"),
        ingredients=ingredients,
        allergen_ids=allergen_ids,
        trace_flags=trace_flags,
        nutrition=Nutrition(calories_kcal=calories, protein_g=22.0, carbs_g=48.0, fat_g=12.0, sugar_g=4.0),
        category="Pakistani Food",
        thumbnail_url="",
        poster_url="",
        glb_url="",
        updated_at=updated_at,
    )


def _profile(
    user_id: str,
    allergen_ids: list[str],
    calorie_goal: int,
    diet_type: str,
    profile_complete: bool = True,
) -> Profile:
    return Profile(
        user_id=user_id,
        allergen_ids=allergen_ids,
        calorie_goal=calorie_goal,
        diet_type=diet_type,
        language="en",
        profile_complete=profile_complete,
        updated_at=FRESH,
    )


@pytest.fixture
def slice_client(monkeypatch):
    """Real FastAPI app + real MongoDB store adapters on mongomock, deterministic clock & switchable auth."""
    db = mongomock.MongoClient().zaad
    monkeypatch.setattr(stores, "get_db", lambda: db)
    stores.ensure_indexes()

    menu = [
        _dish("slice-rice-bowl", "Spiced Rice Bowl", "مصالحہ چاول", ["basmati rice", "chicken", "cumin", "salt"], [], [], 450.0),
        _dish("slice-yogurt-curry", "Yogurt Chicken Curry", "دہی چکن سالن", ["chicken", "yogurt", "ghee", "tomato"], ["dairy"], [], 650.0),
        _dish("slice-sesame-wrap", "Sesame Chicken Wrap", "تل چکن ریپ", ["chicken", "tahini", "lettuce"], ["sesame"], [], 700.0),
        _dish("slice-crispy-fries", "Crispy Potato Fries", "کرسپی فرائز", ["potato", "oil", "salt"], [], ["shared_fryer"], 350.0),
        _dish("slice-stale-salad", "Garden Fruit Salad", "فروٹ سلاد", ["apple", "cucumber", "mint"], [], [], 180.0, updated_at=STALE),
        _dish("slice-empty-ings", "Unlisted Soup", "سوپ", [], [], [], 200.0),
    ]
    for d in menu:
        stores.upsert_dish(d)

    stores.save_profile(_profile("profile_a", ["dairy", "gluten"], calorie_goal=1000, diet_type="weight_loss"))
    stores.save_profile(_profile("profile_b", ["nuts", "sesame"], calorie_goal=1500, diet_type="maintenance"))
    stores.save_profile(_profile("profile_incomplete", ["dairy"], calorie_goal=0, diet_type="maintenance", profile_complete=False))

    current = {"uid": "profile_a"}
    app.dependency_overrides[get_current_user_id] = lambda: current["uid"]
    app.dependency_overrides[deps.get_now] = lambda: NOW

    client = TestClient(app)
    client.as_user = lambda uid: current.update(uid=uid)
    yield client
    app.dependency_overrides.clear()


# ---- A. Two-profile Guardian scenarios via real /allergy/check ----
@pytest.mark.parametrize(
    "user_id,dish_id,expected_status,expected_blocked,expected_staff",
    [
        # Profile A (dairy, gluten)
        ("profile_a", "slice-rice-bowl", "SAFE", False, False),
        ("profile_a", "slice-yogurt-curry", "DANGER", True, False),
        ("profile_a", "slice-sesame-wrap", "SAFE", False, False),
        ("profile_a", "slice-crispy-fries", "CAUTION", False, True),
        ("profile_a", "slice-stale-salad", "UNAVAILABLE", False, True),
        # Profile B (nuts, sesame)
        ("profile_b", "slice-rice-bowl", "SAFE", False, False),
        ("profile_b", "slice-yogurt-curry", "SAFE", False, False),
        ("profile_b", "slice-sesame-wrap", "DANGER", True, False),
        ("profile_b", "slice-crispy-fries", "CAUTION", False, True),
        ("profile_b", "slice-stale-salad", "UNAVAILABLE", False, True),
    ],
)
def test_two_profile_guardian_matrix_all_four_states_and_flags(
    slice_client, user_id, dish_id, expected_status, expected_blocked, expected_staff
):
    slice_client.as_user(user_id)
    resp = slice_client.post("/allergy/check", json={"dishId": dish_id})
    assert resp.status_code == 200
    body = resp.json()

    assert body["dishId"] == dish_id
    assert body["status"] == expected_status
    assert body["blocked"] is expected_blocked
    assert body["requiresStaffConfirmation"] is expected_staff

    if expected_status == "SAFE":
        assert body["matches"] == []
        assert body["traces"] == []
        assert body["reasons"] == []
    elif expected_status == "CAUTION":
        assert body["matches"] == []
        expected_allergens = {"dairy", "gluten"} if user_id == "profile_a" else {"nuts", "sesame"}
        assert {t["allergenId"] for t in body["traces"]} == expected_allergens
        assert all(t["flag"] == "shared_fryer" for t in body["traces"])
    elif expected_status == "DANGER":
        matched_ids = {m["allergenId"] for m in body["matches"]}
        assert matched_ids == ({"dairy"} if user_id == "profile_a" else {"sesame"})
    elif expected_status == "UNAVAILABLE":
        assert body["matches"] == []
        assert body["reasons"] == ["stale_data"]


def test_guardian_missing_ingredients_and_incomplete_profile_fail_closed(slice_client):
    # Missing ingredients -> UNAVAILABLE
    slice_client.as_user("profile_a")
    r_empty = slice_client.post("/allergy/check", json={"dishId": "slice-empty-ings"})
    assert r_empty.status_code == 200
    b_empty = r_empty.json()
    assert b_empty["status"] == "UNAVAILABLE"
    assert b_empty["blocked"] is False
    assert b_empty["requiresStaffConfirmation"] is True
    assert "missing_ingredients" in b_empty["reasons"]

    # Incomplete profile -> UNAVAILABLE (never SAFE) even on a clean dish
    slice_client.as_user("profile_incomplete")
    r_inc = slice_client.post("/allergy/check", json={"dishId": "slice-rice-bowl"})
    assert r_inc.status_code == 200
    b_inc = r_inc.json()
    assert b_inc["status"] == "UNAVAILABLE"
    assert b_inc["blocked"] is False
    assert b_inc["requiresStaffConfirmation"] is True
    assert "no_profile" in b_inc["reasons"]


# ---- B. Two-profile calorie/intake full sequence & isolation ----
def test_two_profile_calorie_intake_sequence_idempotency_undo_and_isolation(slice_client):
    # 1. Profile A evaluates a SAFE dish (450 kcal against 1000 kcal goal) — must not mutate intake
    slice_client.as_user("profile_a")
    ev1 = slice_client.post("/intake/evaluate", json={"dishId": "slice-rice-bowl"})
    assert ev1.status_code == 200
    ev1_j = ev1.json()
    assert ev1_j["status"] == "FITS"
    assert ev1_j["remaining"] == 1000
    assert ev1_j["remainingAfter"] == 550
    assert ev1_j["consumedTotal"] == 0

    today0 = slice_client.get("/intake/today")
    assert today0.status_code == 200
    assert today0.json()["consumedTotal"] == 0 and today0.json()["remaining"] == 1000

    # 2. Profile A confirms slice-rice-bowl (450 kcal)
    c1 = slice_client.post("/intake/confirm", json={"dishId": "slice-rice-bowl", "idempotencyKey": "a-meal-1"})
    assert c1.status_code == 200
    c1_j = c1.json()
    assert c1_j["applied"] is True
    assert c1_j["consumedTotal"] == 450
    assert c1_j["remaining"] == 550
    assert len(c1_j["entries"]) == 1

    # 3. Duplicate confirm with same idempotencyKey must not double-count
    c1_dup = slice_client.post("/intake/confirm", json={"dishId": "slice-rice-bowl", "idempotencyKey": "a-meal-1"})
    assert c1_dup.status_code == 200
    c1_dup_j = c1_dup.json()
    assert c1_dup_j["applied"] is False
    assert c1_dup_j["consumedTotal"] == 450
    assert c1_dup_j["remaining"] == 550
    assert len(c1_dup_j["entries"]) == 1

    # 4. Evaluate an over-budget dish (700 kcal > 550 remaining; weight_loss triggers high_calorie flag)
    ev_over = slice_client.post("/intake/evaluate", json={"dishId": "slice-sesame-wrap"})
    assert ev_over.status_code == 200
    ev_over_j = ev_over.json()
    assert ev_over_j["status"] == "OVER_BUDGET"
    assert ev_over_j["remaining"] == 550
    assert ev_over_j["remainingAfter"] == -150
    assert "high_calorie" in ev_over_j["flags"]

    # Confirm a second dish (350 kcal -> 800 total, 200 left), then undo ONLY the first event
    c2 = slice_client.post("/intake/confirm", json={"dishId": "slice-crispy-fries", "idempotencyKey": "a-meal-2"})
    assert c2.status_code == 200 and c2.json()["consumedTotal"] == 800

    # 5. Undo a-meal-1 only; verify a-meal-2 remains intact and duplicate undo is idempotent
    u1 = slice_client.post("/intake/undo", json={"idempotencyKey": "a-meal-1"})
    assert u1.status_code == 200
    u1_j = u1.json()
    assert u1_j["applied"] is True
    assert u1_j["consumedTotal"] == 350
    assert u1_j["remaining"] == 650
    assert [e["confirmationId"] for e in u1_j["entries"]] == ["a-meal-2"]

    u1_dup = slice_client.post("/intake/undo", json={"idempotencyKey": "a-meal-1"})
    assert u1_dup.status_code == 200
    assert u1_dup.json()["applied"] is False
    assert u1_dup.json()["consumedTotal"] == 350

    # 6. Verify /intake/today for Profile A matches final state
    today_a = slice_client.get("/intake/today")
    assert today_a.status_code == 200
    today_a_j = today_a.json()
    assert today_a_j["dailyGoal"] == 1000
    assert today_a_j["consumedTotal"] == 350
    assert today_a_j["remaining"] == 650
    assert [e["confirmationId"] for e in today_a_j["entries"]] == ["a-meal-2"]

    # Profile B must see zero intake from Profile A and maintain its own independent budget
    slice_client.as_user("profile_b")
    today_b0 = slice_client.get("/intake/today")
    assert today_b0.status_code == 200
    assert today_b0.json()["dailyGoal"] == 1500
    assert today_b0.json()["consumedTotal"] == 0
    assert today_b0.json()["remaining"] == 1500
    assert today_b0.json()["entries"] == []

    # Profile B confirms slice-yogurt-curry (SAFE for B, 650 kcal)
    assert slice_client.post("/allergy/check", json={"dishId": "slice-yogurt-curry"}).json()["status"] == "SAFE"
    cb1 = slice_client.post("/intake/confirm", json={"dishId": "slice-yogurt-curry", "idempotencyKey": "b-meal-1"})
    assert cb1.status_code == 200
    assert cb1.json()["applied"] is True
    assert cb1.json()["consumedTotal"] == 650
    assert cb1.json()["remaining"] == 850

    # Profile A's intake remains completely unaffected by Profile B's confirmation
    slice_client.as_user("profile_a")
    assert slice_client.get("/intake/today").json()["consumedTotal"] == 350


def test_incomplete_profile_intake_returns_409_never_defaulted(slice_client):
    slice_client.as_user("profile_incomplete")
    assert slice_client.get("/intake/today").status_code == 409
    assert slice_client.post("/intake/evaluate", json={"dishId": "slice-rice-bowl"}).status_code == 409
    assert slice_client.post("/intake/confirm", json={"dishId": "slice-rice-bowl", "idempotencyKey": "x1"}).status_code == 409
