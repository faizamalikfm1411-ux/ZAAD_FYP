"""Real-app intake-to-ARIA integration tests (POST /intake/* -> MongoIntakeStore -> POST /aria/message).

Exercises the production FastAPI application (`app.main.app`), real JWT
authentication (`app.auth.get_current_user_id`), real `MongoIntakeStore`,
`StoreDishes`, and `StoreProfiles` backed by an isolated per-test `mongomock`
database, plus both provider-disabled fallback and tool-calling `FakeChatProvider`.

Runs completely offline with zero live Gemini, Atlas, or external network calls.
"""
from __future__ import annotations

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

# Same UTC date (2026-12-11), different Asia/Karachi (UTC+5) calendar dates:
# 18:30 UTC == 23:30 PKT (2026-12-11); 19:30 UTC == 00:30 PKT (2026-12-12).
DAY1_BEFORE_MIDNIGHT_PKT = datetime(2026, 12, 11, 18, 30, tzinfo=timezone.utc)
DAY2_AFTER_MIDNIGHT_PKT = datetime(2026, 12, 11, 19, 30, tzinfo=timezone.utc)
FRESH = DAY1_BEFORE_MIDNIGHT_PKT - timedelta(days=1)

TEST_JWT_SECRET = "test-intake-aria-integration-secret-at-least-32-bytes"
ARIA_BODY = {"message": "What can I eat right now?", "inputMode": "text", "language": "en"}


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
            protein_g=22.0,
            carbs_g=35.0,
            fat_g=10.0,
            fiber_g=2.0,
            sugar_g=4.0,
        ),
        lifecycle_state="live",
        category=category,
        thumbnail_url=f"/img/{dish_id}.png",
        poster_url=f"/img/{dish_id}-poster.png",
        glb_url=f"/models/{dish_id}.glb",
        updated_at=updated_at,
    )


def _seed_dishes() -> None:
    for dish in (
        # SAFE for both users: 250 kcal (fits even when remaining == 400)
        _make_dish(
            "light_tikka", "Light Chicken Tikka", "ہلکا چکن تکہ", "Pakistani Food", 250,
            ["chicken", "lemon", "cumin", "salt"],
        ),
        # SAFE for both users: 500 kcal (fits at 1800, excluded when remaining == 400)
        _make_dish(
            "medium_daal", "Medium Daal Chawal", "دال چاول", "Pakistani Food", 500,
            ["lentils", "rice", "cumin", "salt"],
        ),
        # SAFE for both users: 1400 kcal (used to consume 1400 of an 1800 goal -> 400 remaining)
        _make_dish(
            "feast_platter", "Grilled Feast Platter", "گرلڈ پلیٹر", "Pakistani Food", 1400,
            ["chicken", "rice", "lemon", "salt"],
        ),
        # DANGER for dairy; SAFE for nuts
        _make_dish(
            "blocked_biryani", "Dairy Chicken Biryani", "چکن بریانی", "Pakistani Food", 600,
            ["basmati rice", "chicken", "yogurt", "ghee"],
            allergen_ids=["dairy"],
        ),
        # CAUTION for any profile with declared allergens
        _make_dish(
            "caution_kebab", "Shared Kitchen Kebab", "شیئرڈ کچن کباب", "Pakistani Food", 300,
            ["beef mince", "onion", "spices"],
            trace_flags=["shared_kitchen"],
        ),
    ):
        stores.upsert_dish(dish)


def _seed_profile(
    user_id: str,
    allergen_ids: list[str],
    *,
    calorie_goal: int = 1800,
    diet_type: str = "weight_loss",
    language: str = "en",
) -> None:
    stores.save_profile(
        Profile(
            user_id=user_id,
            allergen_ids=allergen_ids,
            calorie_goal=calorie_goal,
            diet_type=diet_type,
            language=language,
            profile_complete=True,
            updated_at=FRESH,
        )
    )


def _auth_header(user_id: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {auth.create_access_token(user_id)}"}


def _card_ids(response) -> list[str]:
    return [c["dishId"] for c in response.json()["dishCards"]]


def _assert_all_cards_safe(card_ids: list[str], allergens: list[str], now: datetime) -> None:
    rules = deps.get_rules()
    engine_profile = {"allergens": allergens}
    dish_store = deps.StoreDishes()
    for cid in card_ids:
        dish = dish_store.get(cid)
        assert dish is not None
        assert guardian_result(dish, engine_profile, rules, now)["status"] == "SAFE"


def _budget_and_recommend_provider() -> FakeChatProvider:
    return FakeChatProvider([
        ModelTurn(tool_calls=[ToolCall("get_budget", {}), ToolCall("recommend", {"limit": 3})]),
        lambda msgs: ModelTurn(
            text=(
                f"You have {next(m['result']['remainingKcal'] for m in msgs if m['role'] == 'tool' and m['name'] == 'get_budget')} "
                f"kcal left today."
            )
        ),
    ])


@pytest.fixture
def env(monkeypatch):
    """Real `app.main.app` wired to an isolated per-test mongomock DB and mutable PKT clock.

    Does NOT override `deps.get_user_id`, `deps.get_dish_store`,
    `deps.get_profile_store`, `deps.get_intake_store`, or `deps.get_llm_provider`.
    """
    client_db = mongomock.MongoClient().zaad
    monkeypatch.setattr(stores, "get_db", lambda: client_db)
    monkeypatch.setattr(db_mod, "get_db", lambda: client_db)
    stores.ensure_indexes()

    monkeypatch.setattr(settings, "jwt_secret", TEST_JWT_SECRET)
    monkeypatch.setattr(settings, "llm_provider", "none")
    monkeypatch.setattr(settings, "gemini_api_key", "")

    _seed_dishes()
    clock = {"now": DAY1_BEFORE_MIDNIGHT_PKT}

    prev_overrides = dict(app.dependency_overrides)
    app.dependency_overrides.clear()
    app.dependency_overrides[deps.get_now] = lambda: clock["now"]
    try:
        with TestClient(app) as client:
            yield client, clock
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(prev_overrides)


# ---- Scenario A: Confirmed intake changes ARIA budget and cards ----

def test_confirmed_intake_updates_aria_budget_and_excludes_over_budget_dishes(env):
    client, clock = env
    _seed_profile("user-a", ["dairy"], calorie_goal=1800)
    hdr = _auth_header("user-a")

    # 1. Provider-disabled fallback before confirm: both 250 kcal and 500 kcal SAFE dishes eligible
    r_before_fb = client.post("/aria/message", json=ARIA_BODY, headers=hdr)
    assert r_before_fb.status_code == 200
    assert r_before_fb.json()["reply"] == service.T.REPLY["en"]["with_dishes"]
    before_ids = _card_ids(r_before_fb)
    assert {"light_tikka", "medium_daal", "feast_platter"} == set(before_ids)
    _assert_all_cards_safe(before_ids, ["dairy"], clock["now"])

    # 2. Confirm 1400 kcal dish via real POST /intake/confirm -> remaining drops from 1800 to 400
    r_conf = client.post(
        "/intake/confirm",
        json={"dishId": "feast_platter", "idempotencyKey": "conf-a-1"},
        headers=hdr,
    )
    assert r_conf.status_code == 200
    conf_body = r_conf.json()
    assert conf_body["applied"] is True
    assert conf_body["consumedTotal"] == 1400
    assert conf_body["remaining"] == 400

    # 3. Verify GET /intake/today agrees
    r_today = client.get("/intake/today", headers=hdr)
    assert r_today.status_code == 200
    assert r_today.json()["consumedTotal"] == 1400
    assert r_today.json()["remaining"] == 400
    assert len(r_today.json()["entries"]) == 1

    # 4. Provider-disabled fallback after confirm: 500 kcal & 1400 kcal dishes excluded (> 400 remaining)
    r_after_fb = client.post("/aria/message", json=ARIA_BODY, headers=hdr)
    assert r_after_fb.status_code == 200
    assert r_after_fb.json()["reply"] == service.T.REPLY["en"]["with_dishes"]
    after_fb_ids = _card_ids(r_after_fb)
    assert after_fb_ids == ["light_tikka"]
    assert "medium_daal" not in after_fb_ids
    assert "feast_platter" not in after_fb_ids
    _assert_all_cards_safe(after_fb_ids, ["dairy"], clock["now"])

    # 5. Tool-calling path (get_budget + recommend) sees exact remainingKcal == 400 and SAFE <= 400 cards
    provider = _budget_and_recommend_provider()
    app.dependency_overrides[deps.get_llm_provider] = lambda: provider
    try:
        r_tool = client.post("/aria/message", json=ARIA_BODY, headers=hdr)
    finally:
        app.dependency_overrides.pop(deps.get_llm_provider, None)

    assert r_tool.status_code == 200
    assert "400 kcal left today" in r_tool.json()["reply"]
    tool_msgs = [m for m in provider.calls[1]["messages"] if m["role"] == "tool"]
    budget_res = next(m["result"] for m in tool_msgs if m["name"] == "get_budget")
    rec_res = next(m["result"] for m in tool_msgs if m["name"] == "recommend")
    assert budget_res == {"goalSet": True, "remainingKcal": 400}
    assert [d["dishId"] for d in rec_res["dishes"]] == ["light_tikka"]
    assert _card_ids(r_tool) == ["light_tikka"]
    _assert_all_cards_safe(_card_ids(r_tool), ["dairy"], clock["now"])


# ---- Scenario B: Idempotency and undo ----

def test_duplicate_confirm_does_not_double_count_and_undo_restores_aria_budget(env):
    client, clock = env
    _seed_profile("user-b", ["dairy"], calorie_goal=1800)
    hdr = _auth_header("user-b")

    first = client.post(
        "/intake/confirm",
        json={"dishId": "feast_platter", "idempotencyKey": "dup-key-1"},
        headers=hdr,
    )
    dup = client.post(
        "/intake/confirm",
        json={"dishId": "feast_platter", "idempotencyKey": "dup-key-1"},
        headers=hdr,
    )
    assert first.status_code == 200 and first.json()["applied"] is True
    assert dup.status_code == 200 and dup.json()["applied"] is False
    assert dup.json()["consumedTotal"] == 1400
    assert dup.json()["remaining"] == 400

    # If duplicate had double-counted (2800 consumed -> -1000 left), light_tikka (250) would also be excluded.
    p_dup = _budget_and_recommend_provider()
    app.dependency_overrides[deps.get_llm_provider] = lambda: p_dup
    try:
        r_aria_dup = client.post("/aria/message", json=ARIA_BODY, headers=hdr)
    finally:
        app.dependency_overrides.pop(deps.get_llm_provider, None)

    assert r_aria_dup.status_code == 200
    assert "400 kcal left today" in r_aria_dup.json()["reply"]
    assert _card_ids(r_aria_dup) == ["light_tikka"]
    _assert_all_cards_safe(_card_ids(r_aria_dup), ["dairy"], clock["now"])

    # Undo confirmation -> remaining restored to 1800 and medium_daal (500) + feast_platter (1400) eligible again
    r_undo = client.post("/intake/undo", json={"idempotencyKey": "dup-key-1"}, headers=hdr)
    assert r_undo.status_code == 200
    assert r_undo.json()["applied"] is True
    assert r_undo.json()["consumedTotal"] == 0
    assert r_undo.json()["remaining"] == 1800

    p_restored = _budget_and_recommend_provider()
    app.dependency_overrides[deps.get_llm_provider] = lambda: p_restored
    try:
        r_aria_restored = client.post("/aria/message", json=ARIA_BODY, headers=hdr)
    finally:
        app.dependency_overrides.pop(deps.get_llm_provider, None)

    assert r_aria_restored.status_code == 200
    assert "1800 kcal left today" in r_aria_restored.json()["reply"]
    restored_ids = _card_ids(r_aria_restored)
    assert set(restored_ids) == {"light_tikka", "medium_daal", "feast_platter"}
    _assert_all_cards_safe(restored_ids, ["dairy"], clock["now"])


# ---- Scenario C: Cross-user isolation ----

def test_user_a_confirmed_intake_does_not_affect_user_b_aria_budget_or_cards(env):
    client, clock = env
    _seed_profile("user-a", ["dairy"], calorie_goal=1800, diet_type="weight_loss")
    _seed_profile("user-b", ["nuts"], calorie_goal=1800, diet_type="maintenance")
    hdr_a = _auth_header("user-a")
    hdr_b = _auth_header("user-b")

    # Confirm 1400 kcal for User A only
    r_conf_a = client.post(
        "/intake/confirm",
        json={"dishId": "feast_platter", "idempotencyKey": "iso-key-a"},
        headers=hdr_a,
    )
    assert r_conf_a.status_code == 200 and r_conf_a.json()["remaining"] == 400

    # User A sees 400 remaining and only light_tikka
    p_a = _budget_and_recommend_provider()
    app.dependency_overrides[deps.get_llm_provider] = lambda: p_a
    try:
        r_a = client.post("/aria/message", json=ARIA_BODY, headers=hdr_a)
    finally:
        app.dependency_overrides.pop(deps.get_llm_provider, None)

    assert r_a.status_code == 200
    assert "400 kcal left today" in r_a.json()["reply"]
    assert _card_ids(r_a) == ["light_tikka"]
    _assert_all_cards_safe(_card_ids(r_a), ["dairy"], clock["now"])

    # User B still has 1800 remaining on /intake/today and ARIA, and still sees >400 kcal SAFE dishes
    r_today_b = client.get("/intake/today", headers=hdr_b)
    assert r_today_b.status_code == 200
    assert r_today_b.json()["consumedTotal"] == 0
    assert r_today_b.json()["remaining"] == 1800

    p_b = _budget_and_recommend_provider()
    app.dependency_overrides[deps.get_llm_provider] = lambda: p_b
    try:
        r_b = client.post("/aria/message", json=ARIA_BODY, headers=hdr_b)
    finally:
        app.dependency_overrides.pop(deps.get_llm_provider, None)

    assert r_b.status_code == 200
    assert "1800 kcal left today" in r_b.json()["reply"]
    b_ids = _card_ids(r_b)
    assert "medium_daal" in b_ids or "blocked_biryani" in b_ids  # both > 400 kcal and SAFE for nuts profile
    assert "caution_kebab" not in b_ids
    _assert_all_cards_safe(b_ids, ["nuts"], clock["now"])


# ---- Scenario D: Asia/Karachi (PKT) midnight day-boundary rollover ----

def test_pkt_midnight_rollover_resets_aria_and_intake_today_budget(env):
    client, clock = env
    _seed_profile("user-pkt", ["dairy"], calorie_goal=1800)
    hdr = _auth_header("user-pkt")

    # Day 1 at 23:30 PKT (2026-12-11T18:30Z): confirm 1400 kcal -> remaining 400
    clock["now"] = DAY1_BEFORE_MIDNIGHT_PKT
    r_conf = client.post(
        "/intake/confirm",
        json={"dishId": "feast_platter", "idempotencyKey": "pkt-day1-key"},
        headers=hdr,
    )
    assert r_conf.status_code == 200 and r_conf.json()["remaining"] == 400

    r_day1_aria = client.post("/aria/message", json=ARIA_BODY, headers=hdr)
    assert r_day1_aria.status_code == 200
    assert _card_ids(r_day1_aria) == ["light_tikka"]

    # Advance 1 hour to 00:30 PKT next day (2026-12-11T19:30Z — still same UTC date 2026-12-11!)
    clock["now"] = DAY2_AFTER_MIDNIGHT_PKT

    # Both GET /intake/today and POST /aria/message must agree on the new PKT day (0 consumed, 1800 remaining)
    r_day2_today = client.get("/intake/today", headers=hdr)
    assert r_day2_today.status_code == 200
    assert r_day2_today.json()["consumedTotal"] == 0
    assert r_day2_today.json()["remaining"] == 1800
    assert r_day2_today.json()["entries"] == []

    p_day2 = _budget_and_recommend_provider()
    app.dependency_overrides[deps.get_llm_provider] = lambda: p_day2
    try:
        r_day2_aria = client.post("/aria/message", json=ARIA_BODY, headers=hdr)
    finally:
        app.dependency_overrides.pop(deps.get_llm_provider, None)

    assert r_day2_aria.status_code == 200
    assert "1800 kcal left today" in r_day2_aria.json()["reply"]
    day2_ids = _card_ids(r_day2_aria)
    assert set(day2_ids) == {"light_tikka", "medium_daal", "feast_platter"}
    _assert_all_cards_safe(day2_ids, ["dairy"], clock["now"])
