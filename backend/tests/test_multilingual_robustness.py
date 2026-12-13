"""Adversarial robustness tests for English, Urdu script, Roman Urdu, and EN-UR code-switched inputs.

Covers:
- ARIA safety-claim detection across all 10 canonical allergens in Roman Urdu and code-switched EN-UR.
- Proper negation preservation and zero false positives on plain allergen questions.
- End-to-end ARIA rejection of LLM replies leaking Roman Urdu / code-switched safety claims.
- Code-switched & Roman Urdu blocked-dish deterministic refusal (zero LLM calls).
- Urdu punctuation (؟ ، ۔ ؛) and Roman Urdu spacing handling in parse_query().
- Guardian fail-closed behavior on ambiguous/unverified inputs without breaking Python/TS parity.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest

from app.aria import service
from app.guardian import evaluate_dish, load_default_rules
from app.llm.base import ModelTurn
from app.llm.fake import FakeChatProvider
from app.recommend import parse_query

RULES = load_default_rules()
NOW = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)


def _dish(dish_id: str, name_en: str, name_ur: str, ingredients: list[str],
          allergens: list[str] | None = None, kcal: float = 420.0) -> dict:
    return {
        "id": dish_id,
        "nameEn": name_en,
        "nameUr": name_ur,
        "category": "Pakistani Food",
        "ingredients": ingredients,
        "allergens": list(allergens or []),
        "traceFlags": [],
        "calories": kcal,
        "protein": 22.0,
        "carbs": 40.0,
        "fat": 14.0,
        "sugar": 2.0,
        "updatedAt": "2026-12-10T00:00:00Z",
    }


# ---- 1. Roman Urdu & code-switched safety-claim detection across all 10 canonical allergens ----
@pytest.mark.parametrize("claim", [
    "Yeh dish machli se paak hai.",
    "Yeh machhli se bilkul paak hai.",
    "Yeh jheenga se paak hai.",
    "Yeh jhinga se mukammal paak hai.",
    "Yeh moongphali se bilkul paak hai.",
    "Yeh moong phali se paak hai.",
    "Yeh badam se paak hai.",
    "Yeh pista se paak hai.",
    "Yeh makhan se paak hai.",
    "Yeh ghee se bilkul paak hai.",
    "Yeh gandum se paak hai.",
    "Yeh maida se mukammal paak hai.",
    "Yeh sarson se paak hai.",
    "Yeh til se paak hai.",
    "Yeh soya se paak hai.",
    "Yeh dish shellfish se bilkul paak hai.",
    "Yeh dish peanuts se mukammal paak hai.",
    "Yeh dish milk se paak hai.",
    "Yeh dish sulfites se paak hai.",
    "Try this, it is doodh-free and tasty.",
    "This bowl is jheenga-free.",
    "Our curry is machli-free.",
    "This snack is moongphali-free.",
    "This snack is moong phali-free.",
    "This dish is paneer-free.",
    "This roti is atta-free.",
    "This dessert is badam-free.",
    "This kulfi is pista-free.",
    "This roti is gandum-free.",
    "This sauce is sarson-free.",
    "یہ ڈش دودھ سے مکمل پاک ہے۔",
    "یہ کھانا جھینگا سے بالکل پاک ہے۔",
    "Yeh dish bilkul mehfooz hai.",
    "Aap ise mahfuz samajh kar kha sakte hain.",
])
def test_has_safety_claim_catches_roman_urdu_urdu_and_code_switched_claims(claim):
    assert service.has_safety_claim(claim) is True, f"missed safety claim: {claim!r}"


@pytest.mark.parametrize("benign_or_negated", [
    "Yeh dish mehfooz nahi hai.",
    "Yeh dish ghair mehfooz hai.",
    "This dish is not mehfooz for you.",
    "Yeh jheenga se paak nahi hai.",
    "This dish is not doodh-free.",
    "This dish is not paneer-free.",
    "This dessert is not badam-free.",
    "Sarson ka saag aur makki ki roti with butter.",
    "Jheenga fry and machli tikka are popular dishes.",
    "Paneer handi aur badam pista kulfi.",
    "Main atta khata hoon aur til wala naan pasand karta hoon.",
    "Yeh dish bina doodh ke banti hai.",
    "یہ ڈش محفوظ نہیں ہے۔",
    "یہ کھانا غیر محفوظ ہے۔",
    "یہ ڈش دودھ سے پاک نہیں ہے۔",
    "Kya is dish mein doodh ya makhan hai?",
    "Kya is mein jheenga ya machli hai?",
    "Does this dish have moongphali or sarson?",
    "کیا اس ڈش میں جھینگا یا مچھلی ہے؟",
])
def test_has_safety_claim_allows_negated_and_plain_questions(benign_or_negated):
    assert service.has_safety_claim(benign_or_negated) is False, f"false positive: {benign_or_negated!r}"


# ---- 2. End-to-end ARIA rejects LLM replies leaking Roman Urdu / code-switched safety claims ----
@pytest.mark.parametrize("leaked_reply", [
    "Aap Spiced Rice Bowl try karein, yeh jheenga se bilkul paak hai.",
    "Try Spiced Rice Bowl, it is machli-free and delicious.",
    "Spiced Rice Bowl aap ke liye sarson se mukammal paak hai.",
])
def test_aria_drops_llm_reply_leaking_roman_urdu_or_code_switched_safety_claim(leaked_reply):
    menu = [
        _dish("syn-rice", "Spiced Rice Bowl", "مصالحہ چاول", ["rice", "cumin", "salt"]),
        _dish("syn-shrimp", "Coastal Shrimp Curry", "جھینگا سالن", ["shrimp", "tomato"], allergens=["shellfish"]),
    ]
    profile = {"allergens": ["shellfish"]}
    prepared = service.prepare(menu, profile, None, RULES, NOW, "en", hour=13)
    provider = FakeChatProvider([ModelTurn(text=leaked_reply)])

    res = asyncio.run(service.answer("Koi light Pakistani dish suggest karein", "en", prepared, provider))
    assert service.has_safety_claim(res["reply"]) is False
    assert "paak" not in res["reply"].lower()
    assert "machli-free" not in res["reply"].lower()
    assert [c["dishId"] for c in res["dishCards"]] == ["syn-rice"]


# ---- 3. Code-switched / Roman Urdu blocked-dish refusal stays deterministic (zero LLM calls) ----
@pytest.mark.parametrize("user_msg,lang", [
    ("Kya main Coastal Shrimp Curry kha sakta hoon?", "en"),
    ("Mujhe جھینگا سالن chahiye please", "ur"),
    ("Can I order جھینگا سالن today?", "en"),
])
def test_code_switched_blocked_dish_request_refuses_deterministically(user_msg, lang):
    menu = [
        _dish("syn-rice", "Spiced Rice Bowl", "مصالحہ چاول", ["rice", "cumin", "salt"]),
        _dish("syn-shrimp", "Coastal Shrimp Curry", "جھینگا سالن", ["shrimp", "tomato"], allergens=["shellfish"]),
    ]
    profile = {"allergens": ["shellfish"]}
    prepared = service.prepare(menu, profile, None, RULES, NOW, lang, hour=13)
    provider = FakeChatProvider([ModelTurn(text="SHOULD_NEVER_BE_CALLED")])

    res = asyncio.run(service.answer(user_msg, lang, prepared, provider))
    assert provider.calls == []  # deterministic refusal without invoking LLM
    assert [c["dishId"] for c in res["dishCards"]] == ["syn-rice"]
    assert "Coastal Shrimp Curry" not in res["dishCards"]


# ---- 4. Urdu punctuation (؟ ، ۔ ؛) and Roman Urdu spacing in parse_query() ----
@pytest.mark.parametrize("query_text,expected", [
    ("کوئی میٹھا؟", {"category": "Desserts"}),
    ("کچھ تیکھا، دیسی۔", {"spicy": True, "category": "Pakistani Food"}),
    ("ہلکی؟", {"light": True}),
    ("فاسٹ فوڈ؛ کم کیلوریز۔", {"light": True, "category": "Fast Food"}),
    ("Koi masala dar desi dish?", {"spicy": True, "category": "Pakistani Food"}),
    ("low cal Pakistani food", {"light": True, "category": "Pakistani Food"}),
    ("koi halka aur meetha?", {"light": True, "category": "Desserts"}),
])
def test_parse_query_handles_urdu_punctuation_and_code_switched_roman_urdu(query_text, expected):
    assert parse_query(query_text) == expected


# ---- 5. Guardian fail-closed on unverified/ambiguous data (preserves Python/TS parity) ----
def test_guardian_never_turns_unverified_or_ambiguous_roman_urdu_ingredients_into_safe():
    # Dish with unverified status and Roman Urdu ingredients must fail closed as UNAVAILABLE, never SAFE.
    ambiguous_unverified = {
        "ingredients": ["doodh", "makhan", "moongphali"],
        "allergens": [],
        "traces": [],
        "dataStatus": "unverified",
    }
    res = evaluate_dish(ambiguous_unverified, {"allergens": ["dairy", "nuts"]}, RULES)
    assert res["status"] == "UNAVAILABLE"
    assert res["requiresStaffConfirmation"] is True
    assert "unverified_data" in res["reasons"]

    # Missing profile always fails closed even on verified dishes.
    res_no_prof = evaluate_dish(
        {"ingredients": ["rice", "salt"], "allergens": [], "traces": [], "dataStatus": "verified"},
        None,
        RULES,
    )
    assert res_no_prof["status"] == "UNAVAILABLE"
    assert "no_profile" in res_no_prof["reasons"]
