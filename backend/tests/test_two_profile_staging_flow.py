"""End-to-end two-profile Guardian + atomic calorie/intake flow (S2-FM-12 + S3-KF-13).

Exercises the real FastAPI app with real JWT registration/login, /profile, /menu,
/allergy/check, /intake/evaluate, /intake/confirm, /intake/undo, /intake/today,
MongoIntakeStore, and CORS middleware against mongomock.
"""
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app import stores
from app.api import deps
from app.main import app
from app.schemas import Dish, LocalizedText, Nutrition
from scripts.seed_dishes import load_dishes, seed

STAGING_SEED_FILE = Path(__file__).resolve().parents[1] / "seed" / "dishes.staging-test.json"
NOW = datetime(2026, 12, 10, 8, 0, tzinfo=timezone.utc)
PASSWORD = "correct-horse-battery"


def _register_and_profile(api, email: str, profile: dict | None):
    reg = api.post("/auth/register", json={"email": email, "password": PASSWORD})
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['token']}"}
    if profile is not None:
        put = api.put("/profile", json=profile, headers=headers)
        assert put.status_code == 200
    return headers


@pytest.fixture
def staging_env(api):
    seed(STAGING_SEED_FILE)
    # Also insert a dish with empty ingredients and a peanut dish to test rules + fail-closed.
    stores.upsert_dish(
        Dish(
            id="test-slice-empty-ings",
            name=LocalizedText(en="Unlisted Soup (test)", ur="سوپ (ٹیسٹ)"),
            description=LocalizedText(en="Empty ingredients test.", ur="خالی اجزاء۔"),
            ingredients=[],
            ingredients_ur=[],
            allergen_ids=[],
            trace_flags=[],
            nutrition=Nutrition(
                calories_kcal=200, protein_g=5, carbs_g=20, fat_g=8, fiber_g=1, sugar_g=2
            ),
            category="Pakistani Food",
            thumbnail_url="https://example.com/t.jpg",
            poster_url="https://example.com/p.jpg",
            glb_url="https://example.com/m.glb",
            lifecycle_state="live",
            updated_at=datetime(2026, 12, 8, 0, 0, tzinfo=timezone.utc),
        )
    )
    stores.upsert_dish(
        Dish(
            id="test-slice-peanut-sauce",
            name=LocalizedText(en="Peanut Noodles (test)", ur="مونگ پھلی نوڈلز (ٹیسٹ)"),
            description=LocalizedText(en="Peanut rules test.", ur="مونگ پھلی ٹیسٹ۔"),
            ingredients=["rice noodles", "peanut butter", "garlic"],
            ingredients_ur=["چاول نوڈلز", "مونگ پھلی مکھن", "لہسن"],
            allergen_ids=["nuts"],
            trace_flags=[],
            nutrition=Nutrition(
                calories_kcal=480, protein_g=14, carbs_g=55, fat_g=22, fiber_g=3, sugar_g=6
            ),
            category="Fast Food",
            thumbnail_url="https://example.com/t.jpg",
            poster_url="https://example.com/p.jpg",
            glb_url="https://example.com/m.glb",
            lifecycle_state="live",
            updated_at=datetime(2026, 12, 8, 0, 0, tzinfo=timezone.utc),
        )
    )

    profile_a = _register_and_profile(
        api,
        "profile_a@example.com",
        {
            "allergenIds": ["dairy", "gluten"],
            "calorieGoal": 1000,
            "dietType": "weight_loss",
            "language": "en",
        },
    )
    profile_b = _register_and_profile(
        api,
        "profile_b@example.com",
        {
            "allergenIds": ["nuts", "sesame"],
            "calorieGoal": 1500,
            "dietType": "maintenance",
            "language": "en",
        },
    )
    profile_incomplete = _register_and_profile(api, "incomplete@example.com", None)

    app.dependency_overrides[deps.get_now] = lambda: NOW
    try:
        yield {
            "api": api,
            "a": profile_a,
            "b": profile_b,
            "incomplete": profile_incomplete,
        }
    finally:
        app.dependency_overrides.clear()


def test_staging_seed_file_is_valid_test_data(db):
    dishes = load_dishes(STAGING_SEED_FILE)
    assert len(dishes) == 5
    assert all(d.id.startswith("test-slice-") for d in dishes)
    assert all(d.lifecycle_state == "live" for d in dishes)


@pytest.mark.parametrize(
    "who,dish_id,expected_status,expected_blocked,expected_staff",
    [
        ("a", "test-slice-rice-bowl", "SAFE", False, False),
        ("a", "test-slice-yogurt-curry", "DANGER", True, False),
        ("a", "test-slice-sesame-wrap", "SAFE", False, False),
        ("a", "test-slice-crispy-fries", "CAUTION", False, True),
        ("a", "test-slice-stale-salad", "UNAVAILABLE", False, True),
        ("b", "test-slice-rice-bowl", "SAFE", False, False),
        ("b", "test-slice-yogurt-curry", "SAFE", False, False),
        ("b", "test-slice-sesame-wrap", "DANGER", True, False),
        ("b", "test-slice-crispy-fries", "CAUTION", False, True),
        ("b", "test-slice-stale-salad", "UNAVAILABLE", False, True),
        ("b", "test-slice-peanut-sauce", "DANGER", True, False),
    ],
)
def test_two_profile_guardian_matrix_via_real_auth(
    staging_env, who, dish_id, expected_status, expected_blocked, expected_staff
):
    api = staging_env["api"]
    headers = staging_env[who]
    r = api.post("/allergy/check", json={"dishId": dish_id}, headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["dishId"] == dish_id
    assert body["status"] == expected_status
    assert body["blocked"] is expected_blocked
    assert body["requiresStaffConfirmation"] is expected_staff
    assert body["rulesVersion"] == deps.get_rules()["rulesVersion"]

    if expected_status == "CAUTION":
        expected_allergens = {"dairy", "gluten"} if who == "a" else {"nuts", "sesame"}
        assert {t["allergenId"] for t in body["traces"]} == expected_allergens
        assert all(t["flag"] == "shared_fryer" for t in body["traces"])
    elif expected_status == "UNAVAILABLE":
        assert body["reasons"] == ["stale_data"]


def test_missing_ingredients_and_incomplete_profile_fail_closed(staging_env):
    api = staging_env["api"]

    r_empty = api.post(
        "/allergy/check",
        json={"dishId": "test-slice-empty-ings"},
        headers=staging_env["a"],
    )
    assert r_empty.status_code == 200
    assert r_empty.json()["status"] == "UNAVAILABLE"
    assert "missing_ingredients" in r_empty.json()["reasons"]

    r_inc = api.post(
        "/allergy/check",
        json={"dishId": "test-slice-rice-bowl"},
        headers=staging_env["incomplete"],
    )
    assert r_inc.status_code == 200
    assert r_inc.json()["status"] == "UNAVAILABLE"
    assert "no_profile" in r_inc.json()["reasons"]


def test_two_profile_intake_sequence_atomic_idempotency_undo_and_isolation(staging_env):
    api = staging_env["api"]
    ha, hb, h_inc = staging_env["a"], staging_env["b"], staging_env["incomplete"]

    # Menu returns the seeded live staging test dishes
    menu = api.get("/menu", headers=ha)
    assert menu.status_code == 200
    menu_ids = {d["id"] for d in menu.json()["dishes"]}
    assert "test-slice-rice-bowl" in menu_ids

    # 1. Profile A evaluates SAFE dish (450 kcal vs 1000 goal) without mutating intake
    ev1 = api.post("/intake/evaluate", json={"dishId": "test-slice-rice-bowl"}, headers=ha)
    assert ev1.status_code == 200
    assert ev1.json()["status"] == "FITS"
    assert ev1.json()["remaining"] == 1000
    assert ev1.json()["remainingAfter"] == 550
    assert api.get("/intake/today", headers=ha).json()["consumedTotal"] == 0

    # 2. Profile A confirms & retries with same idempotencyKey
    c1 = api.post(
        "/intake/confirm",
        json={"dishId": "test-slice-rice-bowl", "idempotencyKey": "a-meal-1"},
        headers=ha,
    )
    assert c1.status_code == 200
    assert c1.json()["applied"] is True
    assert c1.json()["consumedTotal"] == 450
    assert c1.json()["remaining"] == 550

    c1_dup = api.post(
        "/intake/confirm",
        json={"dishId": "test-slice-rice-bowl", "idempotencyKey": "a-meal-1"},
        headers=ha,
    )
    assert c1_dup.status_code == 200
    assert c1_dup.json()["applied"] is False
    assert c1_dup.json()["consumedTotal"] == 450
    assert len(c1_dup.json()["entries"]) == 1

    # 3. Over-budget evaluation for weight_loss profile
    ev_over = api.post("/intake/evaluate", json={"dishId": "test-slice-sesame-wrap"}, headers=ha)
    assert ev_over.status_code == 200
    assert ev_over.json()["status"] == "OVER_BUDGET"
    assert ev_over.json()["remainingAfter"] == -150
    assert "high_calorie" in ev_over.json()["flags"]

    # 4. Second confirm then undo first only + duplicate undo idempotency
    c2 = api.post(
        "/intake/confirm",
        json={"dishId": "test-slice-crispy-fries", "idempotencyKey": "a-meal-2"},
        headers=ha,
    )
    assert c2.status_code == 200 and c2.json()["consumedTotal"] == 800

    u1 = api.post("/intake/undo", json={"idempotencyKey": "a-meal-1"}, headers=ha)
    assert u1.status_code == 200
    assert u1.json()["applied"] is True
    assert u1.json()["consumedTotal"] == 350
    assert u1.json()["remaining"] == 650
    assert [e["confirmationId"] for e in u1.json()["entries"]] == ["a-meal-2"]

    u1_dup = api.post("/intake/undo", json={"idempotencyKey": "a-meal-1"}, headers=ha)
    assert u1_dup.status_code == 200
    assert u1_dup.json()["applied"] is False
    assert u1_dup.json()["consumedTotal"] == 350

    # 5. Profile B sees zero intake from Profile A and has independent budget
    today_b = api.get("/intake/today", headers=hb).json()
    assert today_b["dailyGoal"] == 1500
    assert today_b["consumedTotal"] == 0
    assert today_b["entries"] == []

    cb1 = api.post(
        "/intake/confirm",
        json={"dishId": "test-slice-yogurt-curry", "idempotencyKey": "b-meal-1"},
        headers=hb,
    )
    assert cb1.status_code == 200
    assert cb1.json()["applied"] is True
    assert cb1.json()["consumedTotal"] == 650
    assert cb1.json()["remaining"] == 850

    # Profile A remains unaffected
    assert api.get("/intake/today", headers=ha).json()["consumedTotal"] == 350

    # 6. Incomplete profile gets 409 on all intake endpoints; unauthenticated gets 401
    for method, path, payload in [
        ("get", "/intake/today", None),
        ("post", "/intake/evaluate", {"dishId": "test-slice-rice-bowl"}),
        ("post", "/intake/confirm", {"dishId": "test-slice-rice-bowl", "idempotencyKey": "x1"}),
    ]:
        r_inc = getattr(api, method)(path, json=payload, headers=h_inc) if payload else getattr(api, method)(path, headers=h_inc)
        assert r_inc.status_code == 409
        assert r_inc.json()["code"] == "profile_incomplete"
        assert r_inc.json()["detail"] == "profile_incomplete"

        r_unauth = getattr(api, method)(path, json=payload) if payload else getattr(api, method)(path)
        assert r_unauth.status_code == 401
        assert r_unauth.json()["code"] == "unauthorized"


def test_cors_preflight_allows_configured_origin_and_rejects_other(api):
    ok = api.options(
        "/intake/confirm",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )
    assert ok.status_code == 200
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"

    bad = api.options(
        "/allergy/check",
        headers={
            "Origin": "https://unapproved.example.com",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert bad.status_code == 400
    assert "access-control-allow-origin" not in bad.headers
