"""Focused tests for SRS Smart Recommendation backend support (FR-REC-01..07, 13).

Covers:
- FR-REC-01: Deterministic proactive recommendation (`service.proactive_recommend`)
  without an explicit chat message or LLM call.
- FR-REC-05: Time-of-day (daypart) influence on ranking using controlled timestamps.
- FR-REC-06: Optional customer-provided hunger level (1-5) and missing hunger (`None`)
  wired through `service.proactive_recommend`, `service.prepare`, `ToolContext`,
  `tools._recommend`, and `POST /aria/message` (`AriaRequest.hungerLevel`).
- Preservation of FR-REC-02 (calorie budget), FR-REC-03 (SAFE-only / no DANGER),
  FR-REC-04 (taste fingerprint), FR-REC-07 (complete dishes only), and FR-REC-13
  (localized English and Urdu reasons).
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import mongomock
import pytest
from fastapi.testclient import TestClient

from app import auth, db as db_mod, stores
from app.api import deps
from app.api.allergy import guardian_result
from app.aria import service
from app.config import settings
from app.llm.base import ModelTurn, ToolCall
from app.llm.fake import FakeChatProvider
from app.main import app
from app.schemas import Dish, LocalizedText, Nutrition, Profile

# Controlled UTC timestamps corresponding to Asia/Karachi (UTC+5) dayparts:
# 03:00Z = 08:00 PKT (breakfast), 08:00Z = 13:00 PKT (lunch),
# 11:00Z = 16:00 PKT (snack),     15:00Z = 20:00 PKT (dinner).
BREAKFAST_UTC = datetime(2026, 12, 11, 3, 0, tzinfo=timezone.utc)
LUNCH_UTC = datetime(2026, 12, 11, 8, 0, tzinfo=timezone.utc)
SNACK_UTC = datetime(2026, 12, 11, 11, 0, tzinfo=timezone.utc)
DINNER_UTC = datetime(2026, 12, 11, 15, 0, tzinfo=timezone.utc)
FRESH = LUNCH_UTC - timedelta(days=1)
STALE = LUNCH_UTC - timedelta(days=90)

TEST_JWT_SECRET = "test-smart-recommendations-secret-at-least-32-bytes"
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


def _engine_menu() -> list[dict]:
    dishes = (
        # SAFE dishes spanning snack (280), moderate (420), meal (700), and hearty (950)
        _make_dish("light_chaat", "Light Fruit Chaat", "ہلکی فروٹ چاٹ", "Desserts", 280,
                   ["apple", "banana", "lemon"]),
        _make_dish("mod_tikka", "Moderate Chicken Tikka", "چکن تکہ", "Pakistani Food", 420,
                   ["chicken", "lemon", "cumin", "salt"]),
        _make_dish("meal_karahi", "Grilled Chicken Karahi", "چکن کڑاہی", "Pakistani Food", 700,
                   ["chicken", "tomato", "ginger", "salt"]),
        _make_dish("hearty_platter", "Hearty BBQ Platter", "باربی کیو پلیٹر", "Pakistani Food", 950,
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
        # UNAVAILABLE / incomplete (empty ingredients)
        _make_dish("empty_soup", "Incomplete Soup", "نامکمل سوپ", "Pakistani Food", 250,
                   ingredients=[]),
    )
    return [deps.dish_to_engine(d) for d in dishes]


def _seed_store_dishes() -> None:
    for d in (
        _make_dish("light_chaat", "Light Fruit Chaat", "ہلکی فروٹ چاٹ", "Desserts", 280,
                   ["apple", "banana", "lemon"]),
        _make_dish("mod_tikka", "Moderate Chicken Tikka", "چکن تکہ", "Pakistani Food", 420,
                   ["chicken", "lemon", "cumin", "salt"]),
        _make_dish("meal_karahi", "Grilled Chicken Karahi", "چکن کڑاہی", "Pakistani Food", 700,
                   ["chicken", "tomato", "ginger", "salt"]),
        _make_dish("hearty_platter", "Hearty BBQ Platter", "باربی کیو پلیٹر", "Pakistani Food", 950,
                   ["chicken", "rice", "lemon", "salt"]),
        _make_dish("danger_biryani", "Dairy Biryani", "چکن بریانی", "Pakistani Food", 650,
                   ["basmati rice", "chicken", "yogurt", "ghee"], allergen_ids=["dairy"]),
        _make_dish("caution_kebab", "Shared Kitchen Kebab", "شیئرڈ کچن کباب", "Pakistani Food", 350,
                   ["beef mince", "onion", "spices"], trace_flags=["shared_kitchen"]),
        _make_dish("stale_salad", "Stale Salad", "پرانا سلاد", "Pakistani Food", 200,
                   ["lettuce", "cucumber"], updated_at=STALE),
    ):
        stores.upsert_dish(d)


@pytest.fixture
def api_env(monkeypatch):
    db = mongomock.MongoClient().zaad
    monkeypatch.setattr(stores, "get_db", lambda: db)
    monkeypatch.setattr(db_mod, "get_db", lambda: db)
    stores.ensure_indexes()

    monkeypatch.setattr(settings, "jwt_secret", TEST_JWT_SECRET)
    monkeypatch.setattr(settings, "llm_provider", "none")
    monkeypatch.setattr(settings, "gemini_api_key", "")

    _seed_store_dishes()
    stores.save_profile(
        Profile(
            user_id="rec-user",
            allergen_ids=["dairy"],
            calorie_goal=2000,
            diet_type="maintenance",
            language="en",
            profile_complete=True,
            updated_at=FRESH,
        )
    )
    clock = {"now": LUNCH_UTC}
    prev = dict(app.dependency_overrides)
    app.dependency_overrides.clear()
    app.dependency_overrides[deps.get_now] = lambda: clock["now"]
    try:
        with TestClient(app) as tc:
            yield tc, clock
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(prev)


def _auth_hdr(user_id: str = "rec-user") -> dict[str, str]:
    return {"Authorization": f"Bearer {auth.create_access_token(user_id)}"}


# ---- 1. FR-REC-01: Proactive recommendation without chat prompt or LLM ----

def test_proactive_recommend_suggests_safe_dishes_and_excludes_unsafe_and_incomplete():
    menu = _engine_menu()
    rules = deps.get_rules()
    profile = {"allergens": ["dairy"]}
    session_src = {"dailyCalorieGoal": 2000, "dietType": "maintenance", "consumed": []}

    out = service.proactive_recommend(menu, profile, session_src, rules, LUNCH_UTC, "en", hour=13)
    assert out["status"] == "OK"
    assert out["daypart"] == "lunch"
    assert out["hunger"] is None
    assert len(out["dishCards"]) >= 1
    assert not service.has_safety_claim(out["message"])

    by_id = {d["id"]: d for d in menu}
    returned_ids = [c["dishId"] for c in out["dishCards"]]
    assert not ({"danger_biryani", "caution_kebab", "stale_salad", "empty_soup"} & set(returned_ids))
    for cid in returned_ids:
        assert guardian_result(by_id[cid], profile, rules, LUNCH_UTC)["status"] == "SAFE"


def test_proactive_recommend_fails_closed_without_profile_and_respects_calorie_budget():
    menu = _engine_menu()
    rules = deps.get_rules()

    # Missing profile -> UNAVAILABLE for all dishes -> NO_MATCH, 0 cards
    no_prof = service.proactive_recommend(menu, None, None, rules, LUNCH_UTC, "en", hour=13)
    assert no_prof["status"] == "NO_MATCH"
    assert no_prof["dishCards"] == []

    # Tight remaining budget (350 kcal left): only light_chaat (280 kcal) fits
    tight_session = {
        "dailyCalorieGoal": 2000,
        "dietType": "maintenance",
        "consumed": [{"confirmationId": "c1", "dishId": "prior", "calories": 1650}],
    }
    tight = service.proactive_recommend(menu, {"allergens": ["dairy"]}, tight_session, rules, LUNCH_UTC, "en", hour=13)
    assert tight["status"] == "OK"
    assert [c["dishId"] for c in tight["dishCards"]] == ["light_chaat"]


def test_proactive_recommend_uses_taste_fingerprint_and_excludes_rejected_dishes():
    menu = _engine_menu()
    rules = deps.get_rules()
    profile = {"allergens": ["dairy"]}
    session_src = {"dailyCalorieGoal": 2000, "dietType": "maintenance", "consumed": []}
    fp = {
        "eventCount": 4,
        "cuisine": {"Desserts": 1.0},
        "topCuisine": "Desserts",
        "spice": {},
        "portion": "small",
        "rejectedDishIds": ["meal_karahi"],
    }
    out = service.proactive_recommend(menu, profile, session_src, rules, LUNCH_UTC, "en", fingerprint=fp, hour=13)
    assert out["status"] == "OK"
    ids = [c["dishId"] for c in out["dishCards"]]
    assert ids[0] == "light_chaat"  # Desserts boosted to top
    assert "meal_karahi" not in ids  # rejected dish excluded


# ---- 2. FR-REC-05: Time-of-day (daypart) influence ----

@pytest.mark.parametrize(
    "hour,expected_daypart,expected_top_dish",
    [
        (8, "breakfast", "mod_tikka"),     # 0.25 * 2000 = 500 kcal -> 420 kcal closest
        (13, "lunch", "meal_karahi"),      # 0.35 * 2000 = 700 kcal -> 700 kcal exact fit
        (16, "snack", "light_chaat"),      # 0.15 * 2000 = 300 kcal -> 280 kcal closest
        (20, "dinner", "meal_karahi"),     # 0.35 * 2000 = 700 kcal -> 700 kcal exact fit
    ],
)
def test_time_of_day_shifts_top_proactive_recommendation(hour, expected_daypart, expected_top_dish):
    menu = _engine_menu()
    rules = deps.get_rules()
    session_src = {"dailyCalorieGoal": 2000, "dietType": "maintenance", "consumed": []}
    out = service.proactive_recommend(menu, {"allergens": ["dairy"]}, session_src, rules, LUNCH_UTC, "en", hour=hour)
    assert out["daypart"] == expected_daypart
    assert out["dishCards"][0]["dishId"] == expected_top_dish


def test_http_aria_endpoint_reflects_controlled_pkt_time_of_day(api_env):
    client, clock = api_env

    # 16:00 PKT (snack: target 300 kcal) -> light_chaat (280 kcal) ranked first
    clock["now"] = SNACK_UTC
    r_snack = client.post(
        "/aria/message",
        json={"message": "What should I eat?", "inputMode": "text", "language": "en"},
        headers=_auth_hdr(),
    )
    assert r_snack.status_code == 200
    assert r_snack.json()["dishCards"][0]["dishId"] == "light_chaat"

    # 13:00 PKT (lunch: target 700 kcal) -> meal_karahi (700 kcal) ranked first
    clock["now"] = LUNCH_UTC
    r_lunch = client.post(
        "/aria/message",
        json={"message": "What should I eat?", "inputMode": "text", "language": "en"},
        headers=_auth_hdr(),
    )
    assert r_lunch.status_code == 200
    assert r_lunch.json()["dishCards"][0]["dishId"] == "meal_karahi"


# ---- 3. FR-REC-06: Optional hunger level (1-5) and missing hunger ----

@pytest.mark.parametrize("hunger", [None, 1, 2, 3, 4, 5])
def test_proactive_recommend_accepts_all_valid_hunger_levels_and_none(hunger):
    menu = _engine_menu()
    rules = deps.get_rules()
    session_src = {"dailyCalorieGoal": 2000, "dietType": "maintenance", "consumed": []}
    out = service.proactive_recommend(
        menu, {"allergens": ["dairy"]}, session_src, rules, LUNCH_UTC, "en", hour=13, hunger=hunger
    )
    assert out["status"] == "OK"
    assert out["hunger"] == hunger
    assert len(out["dishCards"]) >= 1
    top_reasons = out["dishCards"][0]["reasons"]
    if hunger is None:
        assert all("hungry" not in r.lower() for r in top_reasons)
    else:
        assert any("hungry" in r.lower() for r in top_reasons)


def test_hunger_1_vs_hunger_5_shifts_recommended_portion_size():
    menu = _engine_menu()
    rules = deps.get_rules()
    session_src = {"dailyCalorieGoal": 2000, "dietType": "maintenance", "consumed": []}

    # At lunch (base target 700): hunger=1 -> 420 kcal (mod_tikka); hunger=5 -> 980 kcal (hearty_platter)
    low = service.proactive_recommend(menu, {"allergens": ["dairy"]}, session_src, rules, LUNCH_UTC, "en", hour=13, hunger=1)
    high = service.proactive_recommend(menu, {"allergens": ["dairy"]}, session_src, rules, LUNCH_UTC, "en", hour=13, hunger=5)
    assert low["dishCards"][0]["dishId"] == "mod_tikka"
    assert high["dishCards"][0]["dishId"] == "hearty_platter"


@pytest.mark.parametrize("bad_hunger", [0, 6, True])
def test_proactive_recommend_rejects_invalid_hunger_levels(bad_hunger):
    menu = _engine_menu()
    rules = deps.get_rules()
    with pytest.raises(ValueError):
        service.proactive_recommend(menu, {"allergens": ["dairy"]}, None, rules, LUNCH_UTC, "en", hour=13, hunger=bad_hunger)


def test_http_aria_endpoint_propagates_optional_hunger_level_to_fallback_and_tool(api_env):
    client, _ = api_env

    # Invalid hungerLevel rejected by AriaRequest schema validation (422)
    for bad in (0, 6):
        r_bad = client.post(
            "/aria/message",
            json={"message": "What should I eat?", "inputMode": "text", "language": "en", "hungerLevel": bad},
            headers=_auth_hdr(),
        )
        assert r_bad.status_code == 422

    # Provider-disabled fallback: hungerLevel=1 prefers mod_tikka (420), hungerLevel=5 prefers hearty_platter (950)
    r_h1 = client.post(
        "/aria/message",
        json={"message": "What should I eat?", "inputMode": "text", "language": "en", "hungerLevel": 1},
        headers=_auth_hdr(),
    )
    r_h5 = client.post(
        "/aria/message",
        json={"message": "What should I eat?", "inputMode": "text", "language": "en", "hungerLevel": 5},
        headers=_auth_hdr(),
    )
    assert r_h1.status_code == 200 and r_h1.json()["dishCards"][0]["dishId"] == "mod_tikka"
    assert r_h5.status_code == 200 and r_h5.json()["dishCards"][0]["dishId"] == "hearty_platter"

    # Tool-calling path: FakeChatProvider calls recommend() WITHOUT hunger arg -> ToolContext.hunger=5 applies!
    provider = FakeChatProvider([
        ModelTurn(tool_calls=[ToolCall("recommend", {"limit": 3})]),
        lambda msgs: ModelTurn(text=f"For a hearty appetite, consider {msgs[-1]['result']['dishes'][0]['name']}."),
    ])
    app.dependency_overrides[deps.get_llm_provider] = lambda: provider
    try:
        r_tool = client.post(
            "/aria/message",
            json={"message": "I am very hungry.", "inputMode": "text", "language": "en", "hungerLevel": 5},
            headers=_auth_hdr(),
        )
    finally:
        app.dependency_overrides.pop(deps.get_llm_provider, None)

    assert r_tool.status_code == 200
    assert r_tool.json()["dishCards"][0]["dishId"] == "hearty_platter"
    tool_dishes = provider.calls[1]["messages"][-1]["result"]["dishes"]
    assert tool_dishes[0]["dishId"] == "hearty_platter"
    assert "suits_hunger" in tool_dishes[0]["reasonCodes"]


# ---- 4. FR-REC-13: Bilingual English and Urdu recommendation reasons ----

@pytest.mark.parametrize("language", ["en", "ur"])
def test_proactive_and_http_recommendations_return_localized_reasons(api_env, language):
    client, _ = api_env
    menu = _engine_menu()
    rules = deps.get_rules()
    session_src = {"dailyCalorieGoal": 2000, "dietType": "maintenance", "consumed": []}

    out = service.proactive_recommend(
        menu, {"allergens": ["dairy"]}, session_src, rules, LUNCH_UTC, language, hour=13, hunger=3
    )
    assert out["status"] == "OK"
    assert not service.has_safety_claim(out["message"])
    if language == "ur":
        assert URDU_RE.search(out["message"])
        assert all(URDU_RE.search(r) for c in out["dishCards"] for r in c["reasons"])
    else:
        assert not URDU_RE.search(out["message"])

    r = client.post(
        "/aria/message",
        json={"message": "کوئی کھانا بتائیں" if language == "ur" else "Suggest a meal",
              "inputMode": "text", "language": language, "hungerLevel": 3},
        headers=_auth_hdr(),
    )
    assert r.status_code == 200
    cards = r.json()["dishCards"]
    assert len(cards) >= 1
    if language == "ur":
        assert all(URDU_RE.search(c["reason"]) for c in cards)


# ---- 5. Audit fix regression tests: PKT fallback, StrictInt, tool override, exhausted budget ----

def test_proactive_recommend_converts_utc_now_to_pkt_when_hour_is_none():
    menu = _engine_menu()
    rules = deps.get_rules()
    session_src = {"dailyCalorieGoal": 2000, "dietType": "maintenance", "consumed": []}

    # 2026-12-11T11:00:00Z == 16:00 Asia/Karachi (snack, target 300 kcal -> light_chaat 280)
    auto_pkt = service.proactive_recommend(
        menu, {"allergens": ["dairy"]}, session_src, rules, SNACK_UTC, "en", hour=None
    )
    assert auto_pkt["daypart"] == "snack"
    assert auto_pkt["dishCards"][0]["dishId"] == "light_chaat"

    # Explicit hour=13 overrides the UTC->PKT conversion on the same timestamp (lunch -> meal_karahi 700)
    explicit_override = service.proactive_recommend(
        menu, {"allergens": ["dairy"]}, session_src, rules, SNACK_UTC, "en", hour=13
    )
    assert explicit_override["daypart"] == "lunch"
    assert explicit_override["dishCards"][0]["dishId"] == "meal_karahi"


@pytest.mark.parametrize("bad_hunger", [True, False, 3.0, 3.5, "3", 0, 6])
def test_http_aria_endpoint_strictly_rejects_invalid_hunger_types_and_bounds(api_env, bad_hunger):
    client, _ = api_env
    r = client.post(
        "/aria/message",
        json={"message": "What should I eat?", "inputMode": "text", "language": "en", "hungerLevel": bad_hunger},
        headers=_auth_hdr(),
    )
    assert r.status_code == 422


@pytest.mark.parametrize("valid_hunger", [1, 2, 3, 4, 5, None])
def test_http_aria_endpoint_accepts_valid_int_and_null_hunger_levels(api_env, valid_hunger):
    client, _ = api_env
    r = client.post(
        "/aria/message",
        json={"message": "What should I eat?", "inputMode": "text", "language": "en", "hungerLevel": valid_hunger},
        headers=_auth_hdr(),
    )
    assert r.status_code == 200
    assert len(r.json()["dishCards"]) >= 1


def test_explicit_tool_hunger_overrides_context_hunger(api_env):
    client, _ = api_env
    # Request passes hungerLevel=5 (hearty_platter 950), but model explicitly calls recommend(hunger=1) -> mod_tikka 420
    provider = FakeChatProvider([
        ModelTurn(tool_calls=[ToolCall("recommend", {"hunger": 1, "limit": 3})]),
        lambda msgs: ModelTurn(text=f"For a light appetite, consider {msgs[-1]['result']['dishes'][0]['name']}."),
    ])
    app.dependency_overrides[deps.get_llm_provider] = lambda: provider
    try:
        r = client.post(
            "/aria/message",
            json={"message": "What should I eat?", "inputMode": "text", "language": "en", "hungerLevel": 5},
            headers=_auth_hdr(),
        )
    finally:
        app.dependency_overrides.pop(deps.get_llm_provider, None)

    assert r.status_code == 200
    assert r.json()["dishCards"][0]["dishId"] == "mod_tikka"
    tool_dishes = provider.calls[1]["messages"][-1]["result"]["dishes"]
    assert tool_dishes[0]["dishId"] == "mod_tikka"
    assert "suits_hunger" in tool_dishes[0]["reasonCodes"]


@pytest.mark.parametrize("language", ["en", "ur"])
def test_proactive_recommend_returns_no_match_when_calorie_budget_exhausted(language):
    menu = _engine_menu()
    rules = deps.get_rules()
    exhausted_session = {
        "dailyCalorieGoal": 2000,
        "dietType": "maintenance",
        "consumed": [{"confirmationId": "c-full", "dishId": "prior", "calories": 2000}],
    }
    out = service.proactive_recommend(
        menu, {"allergens": ["dairy"]}, exhausted_session, rules, LUNCH_UTC, language
    )
    assert out["status"] == "NO_MATCH"
    assert out["dishCards"] == []
    assert out["message"].strip()
    assert not service.has_safety_claim(out["message"])
    if language == "ur":
        assert URDU_RE.search(out["message"])
