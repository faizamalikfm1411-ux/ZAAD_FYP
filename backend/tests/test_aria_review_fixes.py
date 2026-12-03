"""T7: regression tests for the independent review findings F1-F5 (offline, no live Gemini)."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

import mongomock
import pytest
from fastapi.testclient import TestClient

from app import stores
from app.api import deps
from app.aria import agent, service, tools
from app.aria.tools import ToolContext, dish_cards, run_tool
from app.llm.base import ModelTurn, ToolCall
from app.llm.fake import FakeChatProvider, FakeProvider
from app.main import app
from app.schemas import Dish, LocalizedText, Nutrition, Profile

from .conftest import DISHES, NOW as CONF_NOW, PROFILES
from .test_aria_tools import ctx
from .test_live_check import SC, lc

NOW = datetime(2026, 11, 22, 8, 0, tzinfo=timezone.utc)  # 13:00 Asia/Karachi
FRESH = "2026-11-20T10:00:00Z"


def _dish(did, en, ur, ings, allergens=(), kcal=300, cat="Pakistani Food", **extra):
    return {"id": did, "nameEn": en, "nameUr": ur, "category": cat, "calories": kcal, "ingredients": list(ings),
            "allergens": list(allergens), "traces": [], "updatedAt": FRESH, **extra}


# ======================= F1: unmatched recommendation filters are reported honestly =======================
def _mongo_dish(did, en, ur, ings, allergens, kcal, cat):
    return Dish(id=did, name=LocalizedText(en=en, ur=ur), description=LocalizedText(en="", ur=""), ingredients=ings,
                allergen_ids=allergens, trace_flags=[],
                nutrition=Nutrition(calories_kcal=kcal, protein_g=10, carbs_g=30, fat_g=10, sugar_g=5),
                category=cat, thumbnail_url="", poster_url="", glb_url="", updated_at=NOW)


def test_f1_spicy_request_on_production_mongo_dishes_without_spice_data_is_not_reported_as_matched(monkeypatch):
    db = mongomock.MongoClient().zaad
    monkeypatch.setattr(stores, "get_db", lambda: db)
    stores.upsert_dish(_mongo_dish("kebab", "Seekh Kebab", "سیخ کباب", ["beef mince", "onion"], [], 320, "Pakistani Food"))
    stores.upsert_dish(_mongo_dish("gulab", "Gulab Jamun", "گلاب جامن", ["milk powder", "sugar"], ["dairy"], 400, "Desserts"))
    stores.upsert_dish(_mongo_dish("chaat", "Fruit Chaat", "فروٹ چاٹ", ["apple", "banana"], [], 150, "Desserts"))
    stores.save_profile(Profile(user_id="u1", allergen_ids=["dairy"], calorie_goal=2000, diet_type="maintenance",
                                language="en", profile_complete=True, updated_at=NOW))
    assert all("spiceLevel" not in d for d in deps.StoreDishes().all())  # production schema has no spice data

    seen = {}

    def reply(msgs):
        seen.update(msgs[-1]["result"])
        alt = msgs[-1]["result"]["alternatives"][0]["name"]
        return ModelTurn(text=f"I can't verify spice levels from the menu data. As a general alternative: {alt}.")

    p = FakeChatProvider([ModelTurn(tool_calls=[ToolCall("recommend", {})]), reply])
    app.dependency_overrides.update({deps.get_user_id: lambda: "u1", deps.get_llm_provider: lambda: p,
                                     deps.get_fingerprint_store: lambda: None, deps.get_now: lambda: NOW})
    try:
        client = TestClient(app)
        r = client.post("/aria/message", json={"message": "Show me something spicy", "inputMode": "text", "language": "en"})
        assert r.status_code == 200 and set(r.json()) == {"reply", "dishCards"}
        # The tool result must NOT present unfiltered dishes as spicy matches (old code returned status OK + dishes).
        assert seen["status"] == "NO_MATCH" and seen["queryMatched"] is False
        assert seen["unmatchedFilters"] == ["spicy"] and seen["dishes"] == []
        assert {a["dishId"] for a in seen["alternatives"]} <= {"kebab", "chaat"} and seen["alternatives"]
        assert seen["alternativesMatch"] == []
        assert "can't verify spice" in r.json()["reply"]
        for card in r.json()["dishCards"]:
            assert card["dishId"] != "gulab"
            assert client.post("/allergy/check", json={"dishId": card["dishId"]}).json()["status"] == "SAFE"
    finally:
        app.dependency_overrides.clear()


def test_f1_partial_match_keeps_the_satisfiable_filter_for_alternatives():
    menu = [_dish("a", "Kheer Plain", "", ["rice", "sugar"], cat="Desserts", kcal=300),
            _dish("b", "Daal", "", ["lentils"], cat="Pakistani Food", kcal=300)]
    c = ctx("nogoal", dishes=menu, query={"spicy": True, "category": "Desserts"})
    r = run_tool("recommend", {}, c)
    assert r["status"] == "NO_MATCH" and r["queryMatched"] is False and r["dishes"] == []
    assert r["unmatchedFilters"] == ["spicy"] and r["alternativesMatch"] == ["category"]
    assert [a["dishId"] for a in r["alternatives"]] == ["a"]  # still a dessert, but labelled as an alternative


def test_f1_matched_filters_are_reported_and_actually_applied():
    menu = [_dish("hot", "Chilli Karahi", "", ["chicken"], spiceLevel=3), _dish("mild", "Daal", "", ["lentils"], spiceLevel=0)]
    r = run_tool("recommend", {}, ctx("nogoal", dishes=menu, query={"spicy": True}))
    assert r["status"] == "OK" and r["queryMatched"] is True and r["appliedFilters"] == ["spicy"]
    assert [d["dishId"] for d in r["dishes"]] == ["hot"] and "alternatives" not in r


def test_f1_no_requested_filter_keeps_the_plain_result_shape():
    r = run_tool("recommend", {}, ctx("p2"))
    assert set(r) == {"status", "dishes"}


def test_f1_alternatives_never_include_blocked_or_rejected_dishes():
    c = ctx("p2", query={"spicy": True}, fingerprint={"rejectedDishIds": ["d3"]})  # conftest dishes carry no spice data
    r = run_tool("recommend", {}, c)
    assert r["queryMatched"] is False and r["dishes"] == []
    assert [a["dishId"] for a in r["alternatives"]] == ["d1"]  # d2 CAUTION, d4 DANGER, d5 stale, d3 rejected
    assert [x["dishId"] for x in dish_cards(c)] == ["d1"]


def test_f1_system_prompt_requires_explaining_unverifiable_preferences():
    assert "queryMatched false" in agent.SYSTEM_PROMPT and "alternatives" in agent.SYSTEM_PROMPT
    assert "cannot be verified" in agent.SYSTEM_PROMPT


# ======================= F2: bilingual safety-claim detection =======================
@pytest.mark.parametrize("claim", [
    "یہ ڈش دودھ سے پاک ہے۔",
    "یہ گلوٹین سے پاک ہے۔",
    "یہ ڈش دودھ سے بالکل پاک ہے۔",
    "یہ ڈش دودھ سے پاک۔",          # claim word directly before Urdu full stop
    "یہ ڈش محفوظ۔",
    "Yeh dish bilkul mehfooz hai.",
    "Ye mahfooz hai, try karein.",
    "Yeh dish dairy se paak hai.",
    "Why not safely enjoy Seekh Kebab?",
    "Why not try the safe Seekh Kebab?",
])
def test_f2_new_claim_forms_are_caught(claim):
    assert service.has_safety_claim(claim) is True


@pytest.mark.parametrize("allowed", [
    "یہ ڈش دودھ سے پاک نہیں ہے۔",
    "یہ گلوٹین سے پاک نہیں۔",
    "Yeh dish mehfooz nahi hai.",
    "Yeh mehfooz nahin.",
    "Yeh mehfooz hai nahi, staff se poochain.",
    "Yeh ghair mehfooz hai.",
    "Yeh dish dairy se paak nahi hai.",
    "کیا اس میں دودھ ہے؟",
    "Is there gluten in this dish?",
    "یہ کمرہ گندگی سے پاک ہے۔",
    "The mehfil tonight is lively.",
    "You cannot safely assume without asking staff.",
    "This dish is not safe for you.",
])
def test_f2_negations_questions_and_unrelated_text_are_not_claims(allowed):
    assert service.has_safety_claim(allowed) is False


def test_f2_endpoint_falls_back_on_an_urdu_allergen_free_claim():
    from .test_aria import DishDicts
    from .conftest import Dicts
    from fastapi import FastAPI
    from app.api import aria_router
    a = FastAPI()
    a.include_router(aria_router)
    a.dependency_overrides.update({
        deps.get_dish_store: lambda: DishDicts(DISHES), deps.get_profile_store: lambda: Dicts(PROFILES),
        deps.get_user_id: lambda: "p1", deps.get_intake_store: lambda: deps.InMemoryIntakeStore(),
        deps.get_now: lambda: CONF_NOW, deps.get_fingerprint_store: lambda: None,
        deps.get_llm_provider: lambda: FakeProvider("سیخ کباب دودھ سے پاک ہے۔"),
    })
    r = TestClient(a).post("/aria/message", json={"message": "کچھ بتائیں", "inputMode": "text", "language": "ur"})
    assert r.status_code == 200 and r.json()["reply"] == service.T.REPLY["ur"]["with_dishes"]


# ======================= F3: rejected dishes at the final card gate =======================
def test_f3_dish_cards_drop_a_rejected_safe_dish_forced_into_offered():
    c = ctx("p1", fingerprint={"rejectedDishIds": ["d2"]})  # d2 Seekh Kebab is SAFE for p1
    c.offered = ["d2"]
    assert dish_cards(c) == []
    c2 = ctx("p1")
    c2.offered = ["d2"]
    assert [x["dishId"] for x in dish_cards(c2)] == ["d2"]  # control: same dish, not rejected, gets a card


def test_f3_check_allergy_flags_a_rejected_dish_and_does_not_offer_it():
    c = ctx("p1", fingerprint={"rejectedDishIds": ["d2"]})
    assert run_tool("check_allergy", {"dish_id": "Seekh Kebab"}, c) == {"dishId": "d2", "status": "SAFE", "previouslyRejected": True}
    assert c.offered == [] and dish_cards(c) == []
    assert "previouslyRejected" in agent.SYSTEM_PROMPT


# ======================= F4: blocked names inside longer SAFE names =======================
def _naan_menu(safe_ur="", blocked_ur=""):
    return [_dish("n1", "Naan", blocked_ur, ["flour", "water"], ["gluten"]),
            _dish("n2", "Chickpea Naan", safe_ur, ["chickpea", "water", "salt"])]


def _prep(menu, language="en", allergens=("gluten",)):
    return service.prepare(menu, {"allergens": list(allergens)}, None, deps.get_rules(), CONF_NOW, language)


def test_f4_blocked_single_word_inside_a_safe_dish_name_is_not_refused():
    prep = _prep(_naan_menu())
    assert service._asked_about_blocked("Can I eat Chickpea Naan?", prep) is None
    assert service._asked_about_blocked("Can I eat naan?", prep) == "Naan"
    assert service._asked_about_blocked("Chickpea naan and a plain naan please", prep) == "Naan"
    assert service._acceptable("Try the Chickpea Naan.", prep["hidden_names"], prep["hidden_aliases"], prep["safe_names"])
    assert not service._acceptable("Try the Naan.", prep["hidden_names"], prep["hidden_aliases"], prep["safe_names"])
    assert not service._acceptable("Chickpea Naan or naans?", prep["hidden_names"], prep["hidden_aliases"], prep["safe_names"])


def test_f4_longer_blocked_name_containing_a_safe_name_is_still_caught():
    menu = [_dish("g1", "Garlic Naan", "", ["flour", "garlic"], ["gluten"]), _dish("p1", "Naan", "", ["chickpea"])]
    prep = _prep(menu)
    assert service._asked_about_blocked("Can I have garlic naan?", prep) == "Garlic Naan"
    assert service._asked_about_blocked("Just a naan please", prep) is None
    assert not service._acceptable("Garlic Naan is great.", prep["hidden_names"], prep["hidden_aliases"], prep["safe_names"])


def test_f4_identical_safe_and_blocked_names_fail_closed():
    menu = [_dish("x1", "House Naan", "", ["flour"], ["gluten"]), _dish("x2", "House Naan", "", ["chickpea"])]
    prep = _prep(menu)
    assert service._asked_about_blocked("Is the house naan ok?", prep) == "House Naan"


def test_f4_endpoint_does_not_false_refuse_or_filter_the_safe_longer_name(make_aria_client):
    p = FakeProvider("Try the Chickpea Naan.")
    r = make_aria_client(_naan_menu(), p).post("/aria/message", json={"message": "Can I eat Chickpea Naan?", "inputMode": "text", "language": "en"})
    assert r.status_code == 200 and len(p.calls) == 1
    assert r.json()["reply"].startswith("Try the Chickpea Naan.")
    assert [c["dishId"] for c in r.json()["dishCards"]] == ["n2"]


def test_f4_empty_urdu_names_fall_back_to_english_without_empty_aliases():
    prep = _prep(_naan_menu(safe_ur="", blocked_ur=""), language="ur")
    assert "" not in prep["hidden_names"] and "" not in prep["safe_names"] and "" not in prep["hidden_aliases"]
    assert service._asked_about_blocked("کیا میں naan کھا سکتا ہوں؟", prep) == "Naan"  # English display, no Urdu name exists
    assert service._asked_about_blocked("Chickpea Naan ٹھیک ہے؟", prep) is None
    reply = service._with_suggestion("ٹھیک ہے۔", prep["cards"], prep, "ur")
    assert reply.endswith(service.T.SUGGEST["ur"].format(name="Chickpea Naan"))


def test_f4_roman_urdu_menu_name_is_matched_as_a_real_alias():
    menu = [_dish("ap", "Aloo Paratha", "آلو پراٹھا", ["potato", "atta", "ghee"], ["gluten", "dairy"]),
            _dish("dc", "Daal Chawal", "دال چاول", ["lentils", "rice"])]
    prep = _prep(menu, allergens=("gluten",))
    assert service._asked_about_blocked("aloo paratha mil sakta hai?", prep) == "Aloo Paratha"
    assert service._asked_about_blocked("paratha chahiye", prep) == "Aloo Paratha"  # distinctive token of the menu name
    assert service._asked_about_blocked("daal chawal chahiye", prep) is None


@pytest.fixture
def make_aria_client():
    from fastapi import FastAPI
    from app.api import aria_router
    from .test_aria import DishDicts
    from .conftest import Dicts

    def _make(menu, provider, user="p1"):
        a = FastAPI()
        a.include_router(aria_router)
        a.dependency_overrides.update({
            deps.get_dish_store: lambda: DishDicts({d["id"]: d for d in menu}),
            deps.get_profile_store: lambda: Dicts({"p1": {"allergens": ["gluten"], "dailyCalorieGoal": 2000, "dietType": "maintenance"}}),
            deps.get_user_id: lambda: user, deps.get_intake_store: lambda: deps.InMemoryIntakeStore(),
            deps.get_now: lambda: CONF_NOW, deps.get_fingerprint_store: lambda: None, deps.get_llm_provider: lambda: provider,
        })
        return TestClient(a)
    return _make


# ======================= F5: evaluator restores the global budget =======================
def test_f5_run_one_restores_the_budget_after_success():
    original = service.ARIA_BUDGET_S
    sc = SC["allergic-dairy"]
    row = asyncio.run(lc.run_one(FakeChatProvider(lc.dry_script(sc[1], sc[3])), sc, 0.123))
    assert row["problems"] == [] and service.ARIA_BUDGET_S == original


def test_f5_run_one_restores_the_budget_and_log_handler_after_an_exception(monkeypatch):
    original = service.ARIA_BUDGET_S
    logger = logging.getLogger("zaad.aria.fallback")
    handlers_before = list(logger.handlers)
    seen = {}

    async def boom(*a, **k):
        seen["budget"] = service.ARIA_BUDGET_S
        raise RuntimeError("evaluator failure")

    monkeypatch.setattr(lc.service, "answer", boom)
    with pytest.raises(RuntimeError):
        asyncio.run(lc.run_one(FakeChatProvider([]), SC["allergic-dairy"], 0.456))
    assert seen["budget"] == 0.456  # the custom budget was in force during the run
    assert service.ARIA_BUDGET_S == original and logger.handlers == handlers_before


def test_f5_urdu_dry_script_is_localized_and_dry_mode_is_labelled(capsys):
    ur_text = lc.dry_script(None, "ur")[1].text
    assert any("\u0600" <= ch <= "\u06ff" for ch in ur_text) and not service.has_safety_claim(ur_text)
    assert lc.dry_script(None, "en")[1].text == "Here are a few light options for you."
    assert lc.main(["--dry"]) == 0
    assert "live Gemini not called" in capsys.readouterr().out


# Found while fixing F2/F4: Urdu punctuation (؟ ۔ ،) shares the Unicode block with letters and was treated as part of a word.
@pytest.mark.parametrize("msg", ["کیا بریانی؟", "بریانی۔", "بریانی، ٹھیک ہے"])
def test_urdu_punctuation_right_after_a_blocked_name_still_refuses(msg):
    menu = [{**DISHES["d1"], "nameUr": "چکن بریانی"}, DISHES["d2"]]
    prep = service.prepare(menu, {"allergens": ["dairy"]}, None, deps.get_rules(), CONF_NOW, "ur")
    assert service._asked_about_blocked(msg, prep) == "چکن بریانی"
    assert not service._acceptable(msg, prep["hidden_names"], prep["hidden_aliases"], prep["safe_names"])
