"""Real-app HTTP integration tests for proposed GET /aria/proactive endpoint.

Exercises the production FastAPI application (`app.main.app`), real JWT
authentication (`app.auth.get_current_user_id`), and real `mongomock`-backed
stores (`StoreDishes`, `StoreProfiles`, `MongoIntakeStore`).

Runs completely offline with zero live Gemini, Atlas, or external network calls.
"""
from __future__ import annotations

import re
import time
from datetime import datetime, timedelta, timezone

import jwt
import mongomock
import pytest
from fastapi.testclient import TestClient

from app import auth, db as db_mod, llm, stores
from app.api import deps
from app.api.allergy import guardian_result
from app.aria import service
from app.config import settings
from app.main import app
from app.schemas import Dish, LocalizedText, Nutrition, Profile

# Controlled UTC timestamps corresponding to Asia/Karachi (UTC+5) dayparts:
# 08:00Z = 13:00 PKT (lunch, target 0.35 * 2000 = 700 kcal)
# 11:00Z = 16:00 PKT (snack, target 0.15 * 2000 = 300 kcal)
LUNCH_UTC = datetime(2026, 12, 11, 8, 0, tzinfo=timezone.utc)
SNACK_UTC = datetime(2026, 12, 11, 11, 0, tzinfo=timezone.utc)
FRESH = LUNCH_UTC - timedelta(days=1)
STALE = LUNCH_UTC - timedelta(days=90)

TEST_JWT_SECRET = "test-aria-proactive-endpoint-secret-at-least-32-bytes"
URDU_RE = re.compile(r"[\u0600-\u06FF]")


def _make_dish(
    dish_id: str,
    name_en: str,
    name_ur: str,
    category: str,
    calories: float,
    ingredients: list[str],
    allergen_ids: list[str] | None = None,
    trace_flags: list[str] | None = None,
    updated_at: datetime = FRESH,
) -> Dish:
    return Dish(
        id=dish_id,
        name=LocalizedText(en=name_en, ur=name_ur),
        description=LocalizedText(en=f"{name_en} description", ur=f"{name_ur} تفصیل"),
        ingredients=ingredients,
        allergen_ids=list(allergen_ids or []),
        trace_flags=list(trace_flags or []),
        nutrition=Nutrition(
            calories_kcal=calories,
            protein_g=20.0,
            carbs_g=35.0,
            fat_g=10.0,
            fiber_g=3.0,
            sugar_g=4.0,
        ),
        category=category,
        thumbnail_url=f"/img/{dish_id}.png",
        poster_url=f"/img/{dish_id}-poster.png",
        glb_url=f"/models/{dish_id}.glb",
        lifecycle_state="live",
        updated_at=updated_at,
    )


def _seed_dishes() -> None:
    for dish in (
        # SAFE dishes across calorie spectrum
        _make_dish("light_chaat", "Light Fruit Chaat", "ہلکی فروٹ چاٹ", "Desserts", 280,
                   ["apple", "banana", "lemon"]),
        _make_dish("mod_tikka", "Moderate Chicken Tikka", "چکن تکہ", "Pakistani Food", 420,
                   ["chicken", "lemon", "cumin", "salt"]),
        _make_dish("meal_karahi", "Grilled Chicken Karahi", "چکن کڑاہی", "Pakistani Food", 700,
                   ["chicken", "tomato", "ginger", "salt"]),
        _make_dish("hearty_platter", "Hearty BBQ Platter", "باربی کیو پلیٹر", "Pakistani Food", 950,
                   ["chicken", "rice", "lemon", "salt"]),
        # Large SAFE dish to exhaust 2000 kcal budget via POST /intake/confirm
        _make_dish("mega_feast", "Family Grill Feast", "فیملی گرل فیسٹ", "Pakistani Food", 2000,
                   ["chicken", "rice", "lemon", "salt"]),
        # DANGER for dairy
        _make_dish("danger_biryani", "Dairy Biryani", "چکن بریانی", "Pakistani Food", 650,
                   ["basmati rice", "chicken", "yogurt", "ghee"], allergen_ids=["dairy"]),
        # CAUTION (shared_kitchen trace)
        _make_dish("caution_kebab", "Shared Kitchen Kebab", "شیئرڈ کچن کباب", "Pakistani Food", 350,
                   ["beef mince", "onion", "spices"], trace_flags=["shared_kitchen"]),
        # UNAVAILABLE (stale)
        _make_dish("stale_salad", "Stale Salad", "پرانا سلاد", "Pakistani Food", 200,
                   ["lettuce", "cucumber"], updated_at=STALE),
        # UNAVAILABLE (empty ingredients)
        _make_dish("empty_soup", "Incomplete Soup", "نامکمل سوپ", "Pakistani Food", 250,
                   ingredients=[]),
    ):
        stores.upsert_dish(dish)


def _seed_profile(
    user_id: str,
    allergen_ids: list[str],
    *,
    profile_complete: bool = True,
    calorie_goal: int = 2000,
    diet_type: str = "maintenance",
    language: str = "en",
) -> None:
    stores.save_profile(
        Profile(
            user_id=user_id,
            allergen_ids=allergen_ids,
            calorie_goal=calorie_goal,
            diet_type=diet_type,
            language=language,
            profile_complete=profile_complete,
            updated_at=FRESH,
        )
    )


def _auth_hdr(user_id: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {auth.create_access_token(user_id)}"}


def _assert_all_cards_safe(card_ids: list[str], allergens: list[str], now: datetime) -> None:
    rules = deps.get_rules()
    engine_profile = {"allergens": allergens}
    dish_store = deps.StoreDishes()
    for cid in card_ids:
        dish = dish_store.get(cid)
        assert dish is not None
        assert guardian_result(dish, engine_profile, rules, now)["status"] == "SAFE"


@pytest.fixture
def env(monkeypatch):
    """Real `app.main.app` wired to isolated per-test mongomock DB and mutable clock.

    Does NOT override `deps.get_user_id`, `deps.get_dish_store`,
    `deps.get_profile_store`, `deps.get_intake_store`, or `deps.get_rules`.
    """
    db = mongomock.MongoClient().zaad
    monkeypatch.setattr(stores, "get_db", lambda: db)
    monkeypatch.setattr(db_mod, "get_db", lambda: db)
    stores.ensure_indexes()

    monkeypatch.setattr(settings, "jwt_secret", TEST_JWT_SECRET)
    monkeypatch.setattr(settings, "llm_provider", "none")
    monkeypatch.setattr(settings, "gemini_api_key", "")

    _seed_dishes()
    clock = {"now": LUNCH_UTC}

    prev = dict(app.dependency_overrides)
    app.dependency_overrides.clear()
    app.dependency_overrides[deps.get_now] = lambda: clock["now"]
    try:
        with TestClient(app) as client:
            yield client, clock
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(prev)


# ---- 1. Valid authenticated request, limit & hungerLevel ----

def test_proactive_endpoint_returns_valid_safe_recommendations_and_honors_limit_and_hunger(env):
    client, clock = env
    _seed_profile("u-valid", ["dairy"])
    hdr = _auth_hdr("u-valid")

    r = client.get("/aria/proactive", headers=hdr)
    assert r.status_code == 200
    payload = r.json()
    assert set(payload.keys()) == {"status", "daypart", "hunger", "greeting", "greetingMode", "message", "dishCards"}
    assert payload["status"] == "OK"
    assert payload["daypart"] == "lunch"
    assert payload["hunger"] is None
    assert 1 <= len(payload["dishCards"]) <= 3
    assert all(set(c.keys()) == {"dishId", "reason"} for c in payload["dishCards"])
    assert not service.has_safety_claim(payload["message"])

    ids = [c["dishId"] for c in payload["dishCards"]]
    assert ids[0] == "meal_karahi"  # 700 kcal exact lunch target
    assert not ({"danger_biryani", "caution_kebab", "stale_salad", "empty_soup"} & set(ids))
    _assert_all_cards_safe(ids, ["dairy"], clock["now"])

    # Limit=2 returns exactly 2 SAFE cards when >= 2 eligible recommendations exist
    r_lim2 = client.get("/aria/proactive?limit=2", headers=hdr)
    assert r_lim2.status_code == 200
    lim2_ids = [c["dishId"] for c in r_lim2.json()["dishCards"]]
    assert len(lim2_ids) == 2
    _assert_all_cards_safe(lim2_ids, ["dairy"], clock["now"])

    # Limit=1 and hungerLevel=5 (hearty_platter 950)
    r_lim = client.get("/aria/proactive?hungerLevel=5&limit=1", headers=hdr)
    assert r_lim.status_code == 200
    lim_payload = r_lim.json()
    assert lim_payload["hunger"] == 5
    assert len(lim_payload["dishCards"]) == 1
    assert lim_payload["dishCards"][0]["dishId"] == "hearty_platter"


# ---- 2. Authentication: missing, invalid, and expired JWT ----

def test_proactive_endpoint_rejects_missing_bearer_token(env):
    client, _ = env
    r = client.get("/aria/proactive")
    assert r.status_code == 401
    assert r.json()["detail"] == "Not authenticated"


@pytest.mark.parametrize(
    "bad_token",
    [
        "not-a-valid-jwt",
        jwt.encode(
            {"sub": "u-valid", "iat": int(time.time()), "exp": int(time.time()) + 3600},
            "wrong-signing-secret-that-is-32-bytes-long",
            algorithm=auth.ALGORITHM,
        ),
        jwt.encode(
            {"iat": int(time.time()), "exp": int(time.time()) + 3600},
            TEST_JWT_SECRET,
            algorithm=auth.ALGORITHM,
        ),
        jwt.encode(
            {"sub": "u-valid", "iat": int(time.time()) - 7200, "exp": int(time.time()) - 3600},
            TEST_JWT_SECRET,
            algorithm=auth.ALGORITHM,
        ),
    ],
)
def test_proactive_endpoint_rejects_invalid_and_expired_tokens(env, bad_token):
    client, _ = env
    r = client.get("/aria/proactive", headers={"Authorization": f"Bearer {bad_token}"})
    assert r.status_code == 401


# ---- 3. Query parameter validation ----

@pytest.mark.parametrize(
    "query_string",
    [
        "language=fr",
        "hungerLevel=0",
        "hungerLevel=6",
        "hungerLevel=high",
        "hungerLevel=3.5",
        "limit=0",
        "limit=4",
        "limit=abc",
    ],
)
def test_proactive_endpoint_rejects_invalid_query_params(env, query_string):
    client, _ = env
    _seed_profile("u-val", ["dairy"])
    r = client.get(f"/aria/proactive?{query_string}", headers=_auth_hdr("u-val"))
    assert r.status_code == 422


# ---- 4. Incomplete and missing profiles fail closed ----

@pytest.mark.parametrize("language", ["en", "ur"])
def test_proactive_endpoint_incomplete_profile_fails_closed(env, language):
    client, _ = env
    _seed_profile("u-inc", ["dairy"], profile_complete=False, language=language)
    r = client.get(f"/aria/proactive?language={language}", headers=_auth_hdr("u-inc"))
    assert r.status_code == 200
    payload = r.json()
    assert payload["status"] == "NO_MATCH"
    assert payload["dishCards"] == []
    assert payload["message"].strip()
    if language == "ur":
        assert URDU_RE.search(payload["message"])


def test_proactive_endpoint_missing_profile_fails_closed(env):
    client, _ = env
    r = client.get("/aria/proactive", headers=_auth_hdr("u-ghost"))
    assert r.status_code == 200
    payload = r.json()
    assert payload["status"] == "NO_MATCH"
    assert payload["dishCards"] == []


# ---- 5. Exhausted calorie budget via real POST /intake/confirm ----

def test_proactive_endpoint_returns_no_match_when_calorie_budget_exhausted(env):
    client, _ = env
    _seed_profile("u-budget", ["dairy"], calorie_goal=2000)
    hdr = _auth_hdr("u-budget")

    # Exhaust full 2000 kcal budget via real POST /intake/confirm
    r_conf = client.post(
        "/intake/confirm",
        json={"dishId": "mega_feast", "idempotencyKey": "exhaust-1"},
        headers=hdr,
    )
    assert r_conf.status_code == 200 and r_conf.json()["remaining"] == 0

    r = client.get("/aria/proactive", headers=hdr)
    assert r.status_code == 200
    payload = r.json()
    assert payload["status"] == "NO_MATCH"
    assert payload["dishCards"] == []
    assert payload["message"].strip()


# ---- 6. Rules unavailable fails closed (503) without leaking blocked dish names ----

def test_proactive_endpoint_fails_closed_when_rules_invalid_or_unavailable(env):
    client, _ = env
    _seed_profile("u-rules", ["dairy"])
    app.dependency_overrides[deps.get_rules] = lambda: {}
    try:
        r = client.get("/aria/proactive", headers=_auth_hdr("u-rules"))
    finally:
        app.dependency_overrides.pop(deps.get_rules, None)

    assert r.status_code == 503
    assert r.json()["detail"] == "rules_unavailable"
    assert "Biryani" not in r.text


# ---- 7. Pakistan-local daypart with controlled UTC timestamps ----

def test_proactive_endpoint_uses_pkt_daypart_from_utc_clock(env):
    client, clock = env
    _seed_profile("u-pkt", ["dairy"])
    hdr = _auth_hdr("u-pkt")

    # 11:00Z == 16:00 PKT -> snack (300 kcal target -> light_chaat 280)
    clock["now"] = SNACK_UTC
    r_snack = client.get("/aria/proactive", headers=hdr)
    assert r_snack.status_code == 200
    assert r_snack.json()["daypart"] == "snack"
    assert r_snack.json()["dishCards"][0]["dishId"] == "light_chaat"

    # 08:00Z == 13:00 PKT -> lunch (700 kcal target -> meal_karahi 700)
    clock["now"] = LUNCH_UTC
    r_lunch = client.get("/aria/proactive", headers=hdr)
    assert r_lunch.status_code == 200
    assert r_lunch.json()["daypart"] == "lunch"
    assert r_lunch.json()["dishCards"][0]["dishId"] == "meal_karahi"


# ---- 8. Bilingual English and Urdu responses ----

@pytest.mark.parametrize("language", ["en", "ur"])
def test_proactive_endpoint_bilingual_en_and_ur_responses(env, language):
    client, clock = env
    _seed_profile("u-lang", ["dairy"], language=language)
    r = client.get(f"/aria/proactive?language={language}&hungerLevel=3", headers=_auth_hdr("u-lang"))
    assert r.status_code == 200
    payload = r.json()
    assert payload["status"] == "OK"
    assert not service.has_safety_claim(payload["message"])
    _assert_all_cards_safe([c["dishId"] for c in payload["dishCards"]], ["dairy"], clock["now"])
    if language == "ur":
        assert URDU_RE.search(payload["message"])
        assert all(URDU_RE.search(c["reason"]) for c in payload["dishCards"])
    else:
        assert not URDU_RE.search(payload["message"])


# ---- 9. Optional fingerprint-store absence, failure, and boost ----

def test_proactive_endpoint_handles_broken_and_present_fingerprint_store(env):
    client, clock = env
    _seed_profile("u-mem", ["dairy"])
    hdr = _auth_hdr("u-mem")

    # Broken fingerprint store must never crash the endpoint
    class BrokenMemory:
        def get(self, user_id):
            raise RuntimeError("memory store down")

    app.dependency_overrides[deps.get_fingerprint_store] = lambda: BrokenMemory()
    try:
        r_broken = client.get("/aria/proactive", headers=hdr)
    finally:
        app.dependency_overrides.pop(deps.get_fingerprint_store, None)

    assert r_broken.status_code == 200
    assert r_broken.json()["status"] == "OK"
    _assert_all_cards_safe([c["dishId"] for c in r_broken.json()["dishCards"]], ["dairy"], clock["now"])

    # Working optional fingerprint boosts Desserts and excludes rejectedDishIds
    fp = {
        "eventCount": 4,
        "cuisine": {"Desserts": 1.0},
        "topCuisine": "Desserts",
        "spice": {},
        "portion": "small",
        "rejectedDishIds": ["meal_karahi"],
    }
    app.dependency_overrides[deps.get_fingerprint_store] = lambda: type("Mem", (), {"get": lambda self, u: fp})()
    try:
        r_fp = client.get("/aria/proactive", headers=hdr)
    finally:
        app.dependency_overrides.pop(deps.get_fingerprint_store, None)

    assert r_fp.status_code == 200
    fp_ids = [c["dishId"] for c in r_fp.json()["dishCards"]]
    assert fp_ids[0] == "light_chaat"
    assert "meal_karahi" not in fp_ids
    _assert_all_cards_safe(fp_ids, ["dairy"], clock["now"])


# ---- 10. Zero LLM / Gemini calls ----

def test_proactive_endpoint_never_invokes_llm_or_gemini(env, monkeypatch):
    client, _ = env
    _seed_profile("u-nollm", ["dairy"])

    def _boom(*args, **kwargs):
        raise AssertionError("LLM layer must never be called by GET /aria/proactive")

    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(llm, "get_provider", _boom)
    monkeypatch.setattr(llm, "generate", _boom)
    app.dependency_overrides[deps.get_llm_provider] = _boom
    try:
        r = client.get("/aria/proactive", headers=_auth_hdr("u-nollm"))
    finally:
        app.dependency_overrides.pop(deps.get_llm_provider, None)

    assert r.status_code == 200
    assert r.json()["status"] == "OK"


# ---- 11. Two-user isolation (profile, intake budget, and taste fingerprint) ----

def test_proactive_endpoint_isolates_two_users_profiles_intake_and_fingerprints(env):
    client, clock = env
    # User A: dairy allergy, 2000 kcal goal, Desserts taste fingerprint, rejects mod_tikka
    _seed_profile("user-iso-a", ["dairy"], calorie_goal=2000, diet_type="weight_loss")
    # User B: nuts allergy (dairy is SAFE), 2000 kcal goal, Pakistani Food fingerprint, rejects light_chaat
    _seed_profile("user-iso-b", ["nuts"], calorie_goal=2000, diet_type="maintenance")
    hdr_a = _auth_hdr("user-iso-a")
    hdr_b = _auth_hdr("user-iso-b")

    # Confirm 1650 kcal for User A only (950 + 700 -> 350 remaining); User B consumes 0 kcal (2000 remaining)
    r1 = client.post("/intake/confirm", json={"dishId": "hearty_platter", "idempotencyKey": "iso-a-1"}, headers=hdr_a)
    r2 = client.post("/intake/confirm", json={"dishId": "meal_karahi", "idempotencyKey": "iso-a-2"}, headers=hdr_a)
    assert r1.status_code == 200 and r2.status_code == 200 and r2.json()["remaining"] == 350

    fingerprints = {
        "user-iso-a": {
            "eventCount": 5,
            "cuisine": {"Desserts": 1.0},
            "topCuisine": "Desserts",
            "spice": {},
            "portion": "small",
            "rejectedDishIds": ["mod_tikka"],
        },
        "user-iso-b": {
            "eventCount": 5,
            "cuisine": {"Pakistani Food": 1.0},
            "topCuisine": "Pakistani Food",
            "spice": {},
            "portion": "medium",
            "rejectedDishIds": ["light_chaat"],
        },
    }

    class PerUserMemory:
        def get(self, user_id):
            return fingerprints.get(user_id)

    app.dependency_overrides[deps.get_fingerprint_store] = lambda: PerUserMemory()
    try:
        # Sequential calls: User A -> User B -> User A on the same app & DB
        r_a1 = client.get("/aria/proactive", headers=hdr_a)
        r_b = client.get("/aria/proactive", headers=hdr_b)
        r_a2 = client.get("/aria/proactive", headers=hdr_a)
    finally:
        app.dependency_overrides.pop(deps.get_fingerprint_store, None)

    assert r_a1.status_code == 200 and r_b.status_code == 200 and r_a2.status_code == 200

    a1_ids = [c["dishId"] for c in r_a1.json()["dishCards"]]
    b_ids = [c["dishId"] for c in r_b.json()["dishCards"]]
    a2_ids = [c["dishId"] for c in r_a2.json()["dishCards"]]

    # User A: only light_chaat (280 <= 350) fits remaining budget and dairy allergy
    assert a1_ids == ["light_chaat"]
    assert a2_ids == ["light_chaat"]
    assert "danger_biryani" not in a1_ids
    _assert_all_cards_safe(a1_ids, ["dairy"], clock["now"])

    # User B: unaffected by User A's 1650 kcal intake or Desserts fingerprint; light_chaat excluded by B's own reject list
    assert "light_chaat" not in b_ids
    assert len(b_ids) == 3
    assert b_ids[0] in {"meal_karahi", "danger_biryani"}  # Pakistani Food medium-portion dishes (> 350 kcal)
    assert "caution_kebab" not in b_ids
    _assert_all_cards_safe(b_ids, ["nuts"], clock["now"])
