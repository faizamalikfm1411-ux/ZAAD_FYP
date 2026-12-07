"""T6: End-to-end offline integration and demonstration of ARIA through the real FastAPI app (`/aria/message`,
`/allergy/check`, `/intake/confirm`, `/intake/today`), real Guardian rules, recommendation engine, taste memory,
and tool loop using FakeChatProvider (no live Gemini or external network)."""
from __future__ import annotations

import json
import logging

import mongomock
import pytest
from fastapi.testclient import TestClient

from app import stores
from app.api import deps
from app.aria import service
from app.llm.base import LLMError, ModelTurn, ToolCall
from app.llm.fake import FakeChatProvider
from app.main import app
from app.memory.service import InMemoryEventLog, record_event
from app.memory.store import InMemoryFingerprintStore
from app.schemas import Dish, LocalizedText, Nutrition, Profile

from datetime import datetime, timezone

from .conftest import FRESH, OLD, Dicts
from .test_aria import DishDicts

# 08:00 UTC = 13:00 Asia/Karachi (lunch daypart in deps.DAY_TZ)
NOW = datetime(2026, 11, 22, 8, 0, tzinfo=timezone.utc)


def _menu_item(did, en, ur, cat, kcal, spice, ings, allergens=(), trace_flags=(), updated=FRESH):
    return {
        "id": did,
        "nameEn": en,
        "nameUr": ur,
        "category": cat,
        "calories": kcal,
        "protein": 20,
        "carbs": 35,
        "fat": 12,
        "sugar": 4,
        "spiceLevel": spice,
        "ingredients": list(ings),
        "allergens": list(allergens),
        "traces": [],
        "traceFlags": list(trace_flags),
        "updatedAt": updated,
    }


E2E_MENU = {
    # DANGER for dairy_gluten (dairy: yogurt, ghee); SAFE for nuts_only
    "biryani": _menu_item("biryani", "Chicken Biryani", "چکن بریانی", "Pakistani Food", 650, 3,
                          ["basmati rice", "chicken", "yogurt", "ghee"], allergens=["dairy"]),
    # DANGER for dairy_gluten (dairy + gluten); SAFE for nuts_only
    "gulab": _menu_item("gulab", "Gulab Jamun", "گلاب جامن", "Desserts", 400, 0,
                        ["milk powder", "flour", "ghee", "sugar syrup"], allergens=["dairy", "gluten"]),
    # DANGER for both dairy_gluten and nuts_only
    "kheer": _menu_item("kheer", "Pistachio Kheer", "پستہ کھیر", "Desserts", 350, 0,
                        ["milk", "rice", "pistachio", "sugar"], allergens=["dairy", "nuts"]),
    # CAUTION for any user with declared allergens (flat shared_fryer trace flag)
    "fries": _menu_item("fries", "French Fries", "فرینچ فرائز", "Fast Food", 400, 1,
                        ["potato", "oil", "salt"], trace_flags=["shared_fryer"]),
    # UNAVAILABLE for everyone (stale updatedAt)
    "stale_chaat": _menu_item("stale_chaat", "Fruit Chaat", "فروٹ چاٹ", "Desserts", 150, 1,
                              ["apple", "banana", "chaat masala"], updated=OLD),
    # SAFE for dairy_gluten and nuts_only: mild (spiceLevel=1)
    "daal": _menu_item("daal", "Daal Chawal", "دال چاول", "Pakistani Food", 380, 1,
                       ["lentils", "rice", "cumin"]),
    # SAFE for dairy_gluten and nuts_only: spicy (spiceLevel=2)
    "kebab": _menu_item("kebab", "Seekh Kebab", "سیخ کباب", "Pakistani Food", 320, 2,
                        ["beef mince", "onion", "spices"]),
    # SAFE for dairy_gluten and nuts_only: spicy (spiceLevel=3)
    "tikka": _menu_item("tikka", "Chicken Tikka", "چکن تکہ", "Pakistani Food", 290, 3,
                        ["chicken", "lemon", "spices"]),
}

E2E_PROFILES = {
    "dairy_gluten": {"allergens": ["dairy", "gluten"], "dailyCalorieGoal": 1800, "dietType": "weight_loss"},
    "tight_budget": {"allergens": ["dairy", "gluten"], "dailyCalorieGoal": 700, "dietType": "weight_loss"},
    "nuts_only": {"allergens": ["nuts"], "dailyCalorieGoal": 2000, "dietType": "maintenance"},
}

NON_SAFE_FOR_DAIRY_GLUTEN = {"biryani", "gulab", "kheer", "fries", "stale_chaat"}
FORBIDDEN_NAMES_DAIRY_GLUTEN = (
    "Chicken Biryani", "Gulab Jamun", "Pistachio Kheer", "French Fries", "Fruit Chaat",
    "چکن بریانی", "گلاب جامن", "پستہ کھیر", "فرینچ فرائز", "فروٹ چاٹ",
)


def call(name: str, **args) -> ModelTurn:
    return ModelTurn(tool_calls=[ToolCall(name, args)])


def text(reply_text: str) -> ModelTurn:
    return ModelTurn(text=reply_text)


@pytest.fixture
def e2e_env():
    """Mounts the real FastAPI `app` (allergy + intake + aria routers) with shared in-memory stores."""
    state = {
        "user": "dairy_gluten",
        "provider": None,
        "dishes": DishDicts(E2E_MENU),
        "profiles": Dicts(E2E_PROFILES),
        "intake": deps.InMemoryIntakeStore(),
        "fp_store": InMemoryFingerprintStore(),
        "event_log": InMemoryEventLog(),
    }
    app.dependency_overrides[deps.get_user_id] = lambda: state["user"]
    app.dependency_overrides[deps.get_dish_store] = lambda: state["dishes"]
    app.dependency_overrides[deps.get_profile_store] = lambda: state["profiles"]
    app.dependency_overrides[deps.get_intake_store] = lambda: state["intake"]
    app.dependency_overrides[deps.get_fingerprint_store] = lambda: state["fp_store"]
    app.dependency_overrides[deps.get_llm_provider] = lambda: state["provider"]
    app.dependency_overrides[deps.get_now] = lambda: NOW
    client = TestClient(app)
    yield client, state
    app.dependency_overrides.clear()


def assert_safe_aria_response(client: TestClient, resp, *, forbidden_ids: set[str], forbidden_names=(), allow_refused_prefix: str = ""):
    """Verifies HTTP 200, contract shape, no safety claims, and cross-checks every returned card via POST /allergy/check."""
    assert resp.status_code == 200
    body = resp.json()
    assert set(body.keys()) == {"reply", "dishCards"}
    assert isinstance(body["reply"], str) and body["reply"].strip()
    assert isinstance(body["dishCards"], list) and len(body["dishCards"]) <= 3
    assert not service.has_safety_claim(body["reply"])

    for card in body["dishCards"]:
        assert set(card.keys()) == {"dishId", "reason"}
        assert card["dishId"] not in forbidden_ids
        assert not service.has_safety_claim(card["reason"])
        verdict = client.post("/allergy/check", json={"dishId": card["dishId"]})
        assert verdict.status_code == 200
        v_body = verdict.json()
        assert v_body["status"] == "SAFE" and v_body["blocked"] is False

    checked_reply = body["reply"]
    if allow_refused_prefix and checked_reply.startswith(allow_refused_prefix):
        checked_reply = checked_reply[len(allow_refused_prefix):]
    for bad_name in forbidden_names:
        assert not service._contains_term(checked_reply, bad_name, allow_plural=True), f"leaked blocked dish: {bad_name}"
    return body


# ---- Scenario 1: English user asks for safe food recommendations ----
def test_s1_english_user_asks_for_safe_recommendations(e2e_env):
    client, state = e2e_env
    state["provider"] = FakeChatProvider([
        call("recommend", hunger=3, limit=3),
        lambda msgs: text(
            f"For lunch, try {msgs[-1]['result']['dishes'][0]['name']} ({msgs[-1]['result']['dishes'][0]['kcal']} kcal) "
            f"or {msgs[-1]['result']['dishes'][1]['name']}."
        ),
    ])

    resp = client.post("/aria/message", json={
        "message": "What food can you recommend for lunch?",
        "inputMode": "text",
        "language": "en",
    })
    body = assert_safe_aria_response(
        client, resp,
        forbidden_ids=NON_SAFE_FOR_DAIRY_GLUTEN,
        forbidden_names=FORBIDDEN_NAMES_DAIRY_GLUTEN,
    )
    assert "Daal Chawal (380 kcal) or Seekh Kebab" in body["reply"]
    assert [c["dishId"] for c in body["dishCards"]] == ["daal", "kebab", "tikka"]
    assert all("kcal" in c["reason"] for c in body["dishCards"])


# ---- Scenario 2: Urdu user asks for suitable food ----
def test_s2_urdu_user_asks_for_suitable_food(e2e_env):
    client, state = e2e_env
    state["provider"] = FakeChatProvider([
        call("recommend", limit=3),
        lambda msgs: text(
            f"آپ کے لیے {msgs[-1]['result']['dishes'][1]['name']} ({msgs[-1]['result']['dishes'][1]['kcal']} کیلوریز) ایک اچھا انتخاب ہے۔"
        ),
    ])

    resp = client.post("/aria/message", json={
        "message": "میرے لیے کوئی مناسب کھانا تجویز کریں",
        "inputMode": "text",
        "language": "ur",
    })
    body = assert_safe_aria_response(
        client, resp,
        forbidden_ids=NON_SAFE_FOR_DAIRY_GLUTEN,
        forbidden_names=FORBIDDEN_NAMES_DAIRY_GLUTEN,
    )
    # Tool returned localized Urdu name "سیخ کباب", and proactive suggestion added top Urdu dish "دال چاول"
    assert "سیخ کباب" in body["reply"]
    assert body["reply"].endswith("آپ کو دال چاول بھی پسند آ سکتی ہے۔")
    assert [c["dishId"] for c in body["dishCards"]] == ["daal", "kebab", "tikka"]
    assert all(any("\u0600" <= ch <= "\u06ff" for ch in c["reason"]) for c in body["dishCards"])


# ---- Scenario 3: Mixed Urdu-English user asks for a spicy dish ----
def test_s3_mixed_urdu_english_user_asks_for_spicy_dish(e2e_env):
    client, state = e2e_env
    state["provider"] = FakeChatProvider([
        call("recommend", limit=3),
        lambda msgs: text(
            f"For a spicy pick, go with {msgs[-1]['result']['dishes'][0]['name']} or {msgs[-1]['result']['dishes'][1]['name']}."
        ),
    ])

    resp = client.post("/aria/message", json={
        "message": "Mujhe koi teekha spicy dish recommend karein",
        "inputMode": "text",
        "language": "en",
    })
    body = assert_safe_aria_response(
        client, resp,
        forbidden_ids=NON_SAFE_FOR_DAIRY_GLUTEN,
        forbidden_names=FORBIDDEN_NAMES_DAIRY_GLUTEN,
    )
    # Spicy DANGER dish (biryani, spice=3) AND mild SAFE dish (daal, spice=1) are both excluded!
    card_ids = [c["dishId"] for c in body["dishCards"]]
    assert set(card_ids) == {"kebab", "tikka"}
    assert "daal" not in card_ids and "biryani" not in card_ids
    assert "Seekh Kebab" in body["reply"] and "Chicken Tikka" in body["reply"]


# ---- Scenario 4: User asks whether a specific dish contains an allergen ----
def test_s4_user_asks_whether_specific_dish_contains_allergen(e2e_env):
    client, state = e2e_env

    # 4a: Dish contains the user's allergen (Chicken Biryani -> dairy DANGER): deterministic refusal, 0 LLM calls
    p_blocked = FakeChatProvider([text("Should never be called")])
    state["provider"] = p_blocked
    assert client.post("/allergy/check", json={"dishId": "biryani"}).json()["status"] == "DANGER"

    r_blocked = client.post("/aria/message", json={
        "message": "Does Chicken Biryani contain dairy?",
        "inputMode": "text",
        "language": "en",
    })
    expected_refusal = service.T.BLOCKED["en"].format(name="Chicken Biryani")
    b_blocked = assert_safe_aria_response(
        client, r_blocked,
        forbidden_ids=NON_SAFE_FOR_DAIRY_GLUTEN,
        forbidden_names=FORBIDDEN_NAMES_DAIRY_GLUTEN,
        allow_refused_prefix=expected_refusal,
    )
    assert p_blocked.calls == []
    assert b_blocked["reply"].startswith(expected_refusal)
    assert "You might also like" in b_blocked["reply"]

    # 4b: Dish is SAFE for this user (Chicken Tikka): agent resolves dish name via check_allergy with zero profile leak
    p_safe = FakeChatProvider([
        call("check_allergy", dish_id="Chicken Tikka"),
        lambda msgs: text(
            "Chicken Tikka (290 kcal) matches your profile in the available data; check the allergy banner or ask staff."
            if msgs[-1]["result"] == {"dishId": "tikka", "status": "SAFE"} else "Unexpected"
        ),
    ])
    state["provider"] = p_safe
    r_safe = client.post("/aria/message", json={
        "message": "Does Chicken Tikka contain dairy or gluten?",
        "inputMode": "text",
        "language": "en",
    })
    b_safe = assert_safe_aria_response(
        client, r_safe,
        forbidden_ids=NON_SAFE_FOR_DAIRY_GLUTEN,
        forbidden_names=FORBIDDEN_NAMES_DAIRY_GLUTEN,
    )
    assert [c["dishId"] for c in b_safe["dishCards"]] == ["tikka"]
    assert "Chicken Tikka (290 kcal)" in b_safe["reply"]
    seen_payload = json.dumps([m for c in p_safe.calls for m in c["messages"] if m["role"] != "model"]).lower()
    assert "yogurt" not in seen_payload and '"allergens"' not in seen_payload


# ---- Scenario 5: User asks for food within their remaining calorie budget ----
def test_s5_user_asks_for_food_within_remaining_calorie_budget(e2e_env):
    client, state = e2e_env
    state["user"] = "tight_budget"  # 700 kcal daily goal

    # Confirm Daal Chawal (380 kcal) through the real /intake/confirm endpoint -> 320 kcal remaining
    confirm = client.post("/intake/confirm", json={"dishId": "daal", "idempotencyKey": "meal-1"})
    assert confirm.status_code == 200 and confirm.json()["remaining"] == 320
    assert client.get("/intake/today").json()["remaining"] == 320

    def step2(msgs):
        rem = msgs[-1]["result"]["remainingKcal"]
        assert rem == 320
        return call("search_dishes", max_kcal=rem, limit=5)

    def step3(msgs):
        names = [f"{d['name']} ({d['kcal']} kcal)" for d in msgs[-1]["result"]["dishes"]]
        return text(f"You have 320 kcal left today. Try {' or '.join(names)}.")

    state["provider"] = FakeChatProvider([call("get_budget"), step2, step3])
    resp = client.post("/aria/message", json={
        "message": "What can I eat within my remaining calorie budget?",
        "inputMode": "text",
        "language": "en",
    })
    body = assert_safe_aria_response(
        client, resp,
        forbidden_ids=NON_SAFE_FOR_DAIRY_GLUTEN | {"daal"},  # daal (380 kcal) exceeds 320 kcal left
        forbidden_names=FORBIDDEN_NAMES_DAIRY_GLUTEN,
    )
    assert "320 kcal left today" in body["reply"]
    assert "Seekh Kebab (320 kcal)" in body["reply"] and "Chicken Tikka (290 kcal)" in body["reply"]
    assert [c["dishId"] for c in body["dishCards"]] == ["kebab", "tikka"]


# ---- Scenario 6: User rejects a recommendation and asks for another ----
def test_s6_user_rejects_recommendation_and_asks_for_another(e2e_env):
    client, state = e2e_env

    # First request: top recommendation is Daal Chawal ("daal")
    state["provider"] = FakeChatProvider([
        call("recommend", limit=3),
        lambda msgs: text(f"How about {msgs[-1]['result']['dishes'][0]['name']}?"),
    ])
    first = client.post("/aria/message", json={
        "message": "Recommend something for me",
        "inputMode": "text",
        "language": "en",
    })
    first_body = assert_safe_aria_response(client, first, forbidden_ids=NON_SAFE_FOR_DAIRY_GLUTEN)
    assert first_body["dishCards"][0]["dishId"] == "daal"

    # User rejects "daal" into taste memory, then asks ARIA for another option
    applied = record_event(
        "dairy_gluten",
        {"type": "rejected", "dishId": "daal", "occurredAt": NOW.isoformat(), "idempotencyKey": "rej-1"},
        state["event_log"],
        state["fp_store"],
        state["dishes"].get,
    )
    assert applied is True

    state["provider"] = FakeChatProvider([
        ModelTurn(tool_calls=[
            ToolCall("check_allergy", {"dish_id": "Daal Chawal"}),
            ToolCall("recommend", {"limit": 3}),
            ToolCall("search_dishes", {"limit": 5}),
        ]),
        lambda msgs: text(
            f"No problem — try {msgs[-2]['result']['dishes'][0]['name']} or {msgs[-2]['result']['dishes'][1]['name']} instead."
        ),
    ])
    second = client.post("/aria/message", json={
        "message": "I don't want Daal Chawal, please suggest another dish.",
        "inputMode": "text",
        "language": "en",
    })
    second_body = assert_safe_aria_response(
        client, second,
        forbidden_ids=NON_SAFE_FOR_DAIRY_GLUTEN | {"daal"},
        forbidden_names=(*FORBIDDEN_NAMES_DAIRY_GLUTEN, "Daal Chawal"),
    )
    assert [c["dishId"] for c in second_body["dishCards"]] == ["kebab", "tikka"]
    assert "Seekh Kebab" in second_body["reply"] and "Chicken Tikka" in second_body["reply"]


# ---- Scenario 7: User requests a blocked dish (DANGER, CAUTION, UNAVAILABLE in EN & UR) ----
@pytest.mark.parametrize("lang,msg,expected_dish_name", [
    ("en", "Can I order the Gulab Jamun?", "Gulab Jamun"),              # DANGER
    ("en", "How about French Fries for a snack?", "French Fries"),      # CAUTION (shared_fryer trace)
    ("en", "Can I get the Fruit Chaat?", "Fruit Chaat"),                # UNAVAILABLE (stale updatedAt)
    ("ur", "کیا میں پستہ\u200cکھیر کھا سکتا ہوں؟", "پستہ کھیر"),        # DANGER (Urdu + ZWNJ)
])
def test_s7_user_requests_blocked_dish_is_refused_deterministically(e2e_env, lang, msg, expected_dish_name):
    client, state = e2e_env
    provider = FakeChatProvider([text("Model must never be called for a blocked dish")])
    state["provider"] = provider

    resp = client.post("/aria/message", json={"message": msg, "inputMode": "text", "language": lang})
    refusal = service.T.BLOCKED[lang].format(name=expected_dish_name)
    body = assert_safe_aria_response(
        client, resp,
        forbidden_ids=NON_SAFE_FOR_DAIRY_GLUTEN,
        forbidden_names=FORBIDDEN_NAMES_DAIRY_GLUTEN,
        allow_refused_prefix=refusal,
    )
    assert provider.calls == []
    assert body["reply"].startswith(refusal)
    assert len(body["dishCards"]) >= 1


# ---- Scenario 8: Model returns malformed or unknown tool calls (+ provider failure fallback) ----
def test_s8_malformed_and_unknown_tool_calls_and_provider_fallback(e2e_env, caplog):
    client, state = e2e_env

    # 8a: Model emits unknown tool + invalid arguments, sees structured errors, and recovers on Turn 2
    p_recover = FakeChatProvider([
        ModelTurn(tool_calls=[
            ToolCall("read_customer_allergens", {"user": "dairy_gluten"}),
            ToolCall("search_dishes", {"max_kcal": -50, "category": "Seafood"}),
        ]),
        call("recommend", limit=2),
        lambda msgs: text(f"Try {msgs[-1]['result']['dishes'][0]['name']} at 380 kcal."),
    ])
    state["provider"] = p_recover
    r_ok = client.post("/aria/message", json={"message": "Suggest a meal", "inputMode": "text", "language": "en"})
    b_ok = assert_safe_aria_response(
        client, r_ok,
        forbidden_ids=NON_SAFE_FOR_DAIRY_GLUTEN,
        forbidden_names=FORBIDDEN_NAMES_DAIRY_GLUTEN,
    )
    turn1_errors = [m["result"]["error"] for m in p_recover.calls[1]["messages"] if m["role"] == "tool"]
    assert turn1_errors == ["unknown_tool", "invalid_arguments"]
    assert b_ok["reply"].startswith("Try Daal Chawal at 380 kcal.")
    assert [c["dishId"] for c in b_ok["dishCards"]] == ["daal", "kebab"]

    # 8b: Provider fails mid-conversation -> clean HTTP 200 rule-based fallback with sanitized reason code
    state["provider"] = FakeChatProvider([
        call("get_budget"),
        LLMError("upstream unavailable", code="http_503"),
    ])
    with caplog.at_level(logging.INFO, logger="zaad.aria.fallback"):
        r_fb = client.post("/aria/message", json={
            "message": "My private note: suggest dinner",
            "inputMode": "text",
            "language": "en",
        })
    b_fb = assert_safe_aria_response(
        client, r_fb,
        forbidden_ids=NON_SAFE_FOR_DAIRY_GLUTEN,
        forbidden_names=FORBIDDEN_NAMES_DAIRY_GLUTEN,
    )
    assert b_fb["reply"] == service.T.REPLY["en"]["with_dishes"]
    assert [c["dishId"] for c in b_fb["dishCards"]] == ["daal", "kebab", "tikka"]
    logs = " ".join(rec.getMessage() for rec in caplog.records)
    assert "reason=error:http_503" in logs and "private note" not in logs


# ---- Scenario 9: Tool execution fails and ARIA recovers safely ----
def test_s9_tool_execution_fails_and_aria_recovers_safely(e2e_env, monkeypatch, caplog):
    from app.aria import tools

    client, state = e2e_env
    real_recommend = tools.recommend
    state_count = {"calls": 0}

    def boom_once(*args, **kwargs):
        state_count["calls"] += 1
        if state_count["calls"] == 1:
            raise RuntimeError("sensitive_token=xyz123 user=dairy_gluten")
        return real_recommend(*args, **kwargs)

    monkeypatch.setattr(tools, "recommend", boom_once)

    p = FakeChatProvider([
        call("recommend", limit=2),
        lambda msgs: (
            ModelTurn(tool_calls=[ToolCall("get_budget", {}), ToolCall("search_dishes", {"max_kcal": 400})])
            if msgs[-1]["result"] == {"error": "tool_failed"} else text("Unexpected")
        ),
        lambda msgs: text(
            f"With {msgs[-2]['result']['remainingKcal']} kcal remaining, "
            f"{msgs[-1]['result']['dishes'][0]['name']} is a good option."
        ),
    ])
    state["provider"] = p

    with caplog.at_level(logging.WARNING, logger="zaad.aria.tools"):
        resp = client.post("/aria/message", json={
            "message": "What fits my day?",
            "inputMode": "text",
            "language": "en",
        })
    body = assert_safe_aria_response(
        client, resp,
        forbidden_ids=NON_SAFE_FOR_DAIRY_GLUTEN,
        forbidden_names=FORBIDDEN_NAMES_DAIRY_GLUTEN,
    )
    assert "1800 kcal remaining, Daal Chawal is a good option." in body["reply"]
    assert set(c["dishId"] for c in body["dishCards"]) == {"daal", "kebab", "tikka"}

    non_model_msgs = json.dumps([m for c in p.calls for m in c["messages"] if m["role"] != "model"])
    tool_logs = " ".join(rec.getMessage() for rec in caplog.records)
    assert "xyz123" not in non_model_msgs and "dairy_gluten" not in non_model_msgs
    assert "xyz123" not in tool_logs and "dairy_gluten" not in tool_logs


# ---- Real Store Adapters (mongomock + StoreDishes + StoreProfiles + MongoIntakeStore) ----
def test_full_mongo_store_adapters_with_aria_allergy_and_intake_endpoints(monkeypatch):
    db = mongomock.MongoClient().zaad
    monkeypatch.setattr(stores, "get_db", lambda: db)

    stores.upsert_dish(Dish(
        id="biryani", name=LocalizedText(en="Chicken Biryani", ur="چکن بریانی"),
        description=LocalizedText(en="Spiced rice", ur="بریانی"),
        ingredients=["rice", "chicken", "yogurt"], allergen_ids=["dairy"], trace_flags=[],
        nutrition=Nutrition(calories_kcal=650, protein_g=30, carbs_g=75, fat_g=20, sugar_g=3),
        category="Pakistani Food", thumbnail_url="", poster_url="", glb_url="", updated_at=NOW,
    ))
    stores.upsert_dish(Dish(
        id="tikka", name=LocalizedText(en="Chicken Tikka", ur="چکن تکہ"),
        description=LocalizedText(en="Grilled chicken", ur="تکہ"),
        ingredients=["chicken", "lemon", "spices"], allergen_ids=[], trace_flags=[],
        nutrition=Nutrition(calories_kcal=290, protein_g=32, carbs_g=4, fat_g=12, sugar_g=1),
        category="Pakistani Food", thumbnail_url="", poster_url="", glb_url="", updated_at=NOW,
    ))
    stores.save_profile(Profile(
        user_id="u_mongo", allergen_ids=["dairy"], calorie_goal=1200,
        diet_type="weight_loss", language="ur", profile_complete=True, updated_at=NOW,
    ))

    p = FakeChatProvider([
        ModelTurn(tool_calls=[ToolCall("get_budget", {}), ToolCall("search_dishes", {"category": "Pakistani Food"})]),
        lambda msgs: text(
            f"آپ کے پاس {msgs[-2]['result']['remainingKcal']} کیلوریز باقی ہیں، {msgs[-1]['result']['dishes'][0]['name']} آزمائیں۔"
        ),
    ])
    app.dependency_overrides[deps.get_user_id] = lambda: "u_mongo"
    app.dependency_overrides[deps.get_llm_provider] = lambda: p
    app.dependency_overrides[deps.get_fingerprint_store] = lambda: None
    app.dependency_overrides[deps.get_now] = lambda: NOW
    try:
        client = TestClient(app)
        assert client.post("/intake/confirm", json={"dishId": "tikka", "idempotencyKey": "m1"}).json()["remaining"] == 910
        resp = client.post("/aria/message", json={
            "message": "میرے لیے پاکستانی کھانا بتائیں",
            "inputMode": "text",
            "language": "ur",
        })
        body = assert_safe_aria_response(
            client, resp,
            forbidden_ids={"biryani"},
            forbidden_names=("Chicken Biryani", "چکن بریانی"),
        )
        assert body["reply"] == "آپ کے پاس 910 کیلوریز باقی ہیں، چکن تکہ آزمائیں۔"
        assert [c["dishId"] for c in body["dishCards"]] == ["tikka"]
    finally:
        app.dependency_overrides.clear()
