"""Focused unit and real-app HTTP integration tests for FR-FBK-10 fallback loader and renderer."""
from __future__ import annotations

import copy
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import mongomock
import pytest
from fastapi.testclient import TestClient

from app import auth, db as db_mod, stores
from app.api import deps
from app.aria import fallback as fb, service, templates as T
from app.config import settings
from app.main import app
from app.schemas import Dish, LocalizedText, Nutrition, Profile

NOW_UTC = datetime(2026, 12, 13, 8, 0, tzinfo=timezone.utc)
FRESH = NOW_UTC - timedelta(days=1)
TEST_JWT_SECRET = "test-aria-fallback-renderer-secret-at-least-32-bytes"

# Exact PR #82 (055dfd6) approved bilingual fallback-messages.json fixture for offline tests.
APPROVED_PR82_PAYLOAD = {
    "schemaVersion": 1,
    "languages": ["en", "ur"],
    "messages": {
        "suggest_safe_dish": {
            "parameters": ["dish_name"],
            "en": "You could try {dish_name}. No match was found with your saved allergens. Please confirm ingredients and cross-contact risks with restaurant staff.",
            "ur": "آپ {dish_name} آزما سکتے ہیں۔ آپ کے پروفائل میں درج الرجیز سے کوئی مطابقت نہیں ملی۔ براہِ کرم اجزاء اور الرجین کی آمیزش کے خطرے کی تصدیق ریستوران کے عملے سے کریں۔",
        },
        "no_safe_dish": {
            "parameters": [],
            "en": "I cannot suggest a suitable dish from the available information. Please ask restaurant staff to check the ingredients against your allergies.",
            "ur": "دستیاب معلومات کی بنیاد پر میں مناسب ڈش تجویز نہیں کر سکتا۔ براہِ کرم ریستوران کے عملے سے اپنی الرجیز کے مطابق اجزاء کی جانچ کروائیں۔",
        },
        "allergen_alert": {
            "parameters": ["dish_name", "allergen_name"],
            "en": "Do not choose {dish_name}: it contains an ingredient matching your saved allergy to {allergen_name}. Ask restaurant staff about an alternative.",
            "ur": "{dish_name} منتخب نہ کریں۔ اس میں {allergen_name} شامل ہے اور آپ کے پروفائل میں درج معلومات کے مطابق آپ کو اس سے الرجی ہے۔ متبادل کے لیے ریستوران کے عملے سے پوچھیں۔",
        },
        "cross_contact_caution": {
            "parameters": ["dish_name", "allergen_name"],
            "en": "{dish_name} may have cross-contact with {allergen_name}. Review this caution and confirm with restaurant staff before continuing.",
            "ur": "{dish_name} میں {allergen_name} کی آمیزش کا امکان ہے۔ آگے بڑھنے سے پہلے اس احتیاط کا جائزہ لیں اور ریستوران کے عملے سے تصدیق کریں۔",
        },
        "calorie_reply": {
            "parameters": ["dish_name", "dish_calories", "remaining_calories"],
            "en": "{dish_name} has {dish_calories} kcal. Your remaining daily budget is {remaining_calories} kcal. This check does not record consumption.",
            "ur": "{dish_name} میں {dish_calories} کیلوریز ہیں۔ آپ کے روزانہ ہدف میں {remaining_calories} کیلوریز باقی ہیں۔ اس جانچ سے کھانے کا استعمال درج نہیں ہوتا۔",
        },
        "calorie_over_budget": {
            "parameters": ["dish_name", "dish_calories", "remaining_calories"],
            "en": "{dish_name} has {dish_calories} kcal, which exceeds your remaining budget of {remaining_calories} kcal. Consider a smaller portion or another dish. Nothing has been recorded as eaten.",
            "ur": "آپ کے روزانہ کیلوریز کے ہدف میں {remaining_calories} کیلوریز باقی ہیں۔ {dish_name} میں {dish_calories} کیلوریز ہیں، جو اس حد سے زیادہ ہیں۔ کم مقدار یا دوسری ڈش پر غور کریں۔ ابھی کسی کھانے کا استعمال درج نہیں ہوا۔",
        },
        "safe_within_budget": {
            "parameters": ["dish_name", "remaining_after"],
            "en": "No match was found between {dish_name} and your saved allergens, and it fits your calorie budget. You would have {remaining_after} kcal left. Confirm cross-contact risks with restaurant staff. This check does not record consumption.",
            "ur": "{dish_name} اور آپ کے پروفائل میں درج الرجیز میں کوئی مطابقت نہیں ملی، اور یہ آپ کے کیلوریز کے ہدف کے اندر ہے۔ آپ کی {remaining_after} کیلوریز باقی رہیں گی۔ الرجین کی آمیزش کے خطرے کی تصدیق ریستوران کے عملے سے کریں۔ اس جانچ سے کھانے کا استعمال درج نہیں ہوتا۔",
        },
        "calorie_data_unavailable": {
            "parameters": [],
            "en": "I cannot check your calorie budget from the available information. Please check your profile and the dish nutrition details. Nothing has been recorded as eaten.",
            "ur": "دستیاب معلومات سے آپ کے کیلوریز کے ہدف کی جانچ نہیں ہو سکتی۔ براہِ کرم اپنا پروفائل اور ڈش کی غذائی معلومات دیکھیں۔ ابھی کسی کھانے کا استعمال درج نہیں ہوا۔",
        },
        "safety_data_unavailable": {
            "parameters": [],
            "en": "I cannot confirm a suitable dish because allergy or ingredient information is incomplete. Please complete your profile and ask restaurant staff to verify the ingredients.",
            "ur": "الرجی یا اجزاء کی معلومات نامکمل ہونے کی وجہ سے مناسب ڈش کی تصدیق نہیں ہو سکتی۔ براہِ کرم اپنا پروفائل مکمل کریں اور ریستوران کے عملے سے اجزاء کی تصدیق کروائیں۔",
        },
        "unknown_question": {
            "parameters": [],
            "en": "I can help with menu dishes, ingredient information and your calorie budget. Please ask about one of these, or ask restaurant staff for other help.",
            "ur": "میں مینو کی ڈشز، اجزاء کی معلومات اور آپ کے کیلوریز کے ہدف کے بارے میں مدد کر سکتا ہوں۔ براہِ کرم ان میں سے کسی موضوع پر سوال کریں، یا دوسری مدد کے لیے ریستوران کے عملے سے پوچھیں۔",
        },
    },
}


@pytest.fixture
def fallback_file(tmp_path: Path) -> Path:
    p = tmp_path / "fallback-messages.json"
    p.write_text(json.dumps(APPROVED_PR82_PAYLOAD, ensure_ascii=False), encoding="utf-8")
    return p


@pytest.fixture
def loaded_messages(fallback_file: Path) -> dict:
    return fb.load_fallback_messages(fallback_file, safety_checker=service.has_safety_claim)


# ---- 1. Strict loader & schema validation ----

def test_load_valid_fallback_messages(fallback_file: Path):
    msgs = fb.load_fallback_messages(fallback_file, safety_checker=service.has_safety_claim)
    assert set(msgs.keys()) == fb.REQUIRED_MESSAGE_KEYS


def test_loader_rejects_missing_and_malformed_json(tmp_path: Path):
    missing = tmp_path / "does-not-exist.json"
    with pytest.raises(fb.FallbackMessagesError):
        fb.load_fallback_messages(missing)
    assert fb.load_default_fallback_messages(missing, safety_checker=service.has_safety_claim) is None

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not-valid-json", encoding="utf-8")
    with pytest.raises(fb.FallbackMessagesError):
        fb.load_fallback_messages(bad_json)
    assert fb.load_default_fallback_messages(bad_json, safety_checker=service.has_safety_claim) is None


def test_loader_rejects_duplicate_json_keys(tmp_path: Path):
    dup = tmp_path / "dup.json"
    dup.write_text('{"schemaVersion": 1, "schemaVersion": 1}', encoding="utf-8")
    with pytest.raises(fb.FallbackMessagesError, match="Duplicate"):
        fb.load_fallback_messages(dup)


@pytest.mark.parametrize(
    "mutator",
    [
        lambda d: d.__setitem__("schemaVersion", 2),
        lambda d: d.__setitem__("schemaVersion", True),
        lambda d: d.__setitem__("languages", ["en"]),
        lambda d: d["messages"].pop("unknown_question"),
        lambda d: d["messages"]["no_safe_dish"].__setitem__("en", "   "),
        lambda d: d["messages"]["no_safe_dish"].__setitem__("ur", "English only text"),
        lambda d: d["messages"]["suggest_safe_dish"].__setitem__("en", "Try {dish_name} with {extra}."),
        lambda d: d["messages"]["suggest_safe_dish"].__setitem__("en", "Try {dish_name:s}."),
        lambda d: d["messages"]["suggest_safe_dish"].__setitem__("en", "{dish_name} is 100% safe and allergen-free!"),
        lambda d: d["messages"]["suggest_safe_dish"].__setitem__("ur", "آپ کے محفوظ شدہ الرجیز میں {dish_name} شامل نہیں۔"),
    ],
)
def test_validate_fallback_messages_rejects_invalid_schemas_and_safety_claims(mutator):
    bad = copy.deepcopy(APPROVED_PR82_PAYLOAD)
    mutator(bad)
    with pytest.raises(fb.FallbackMessagesError):
        fb.validate_fallback_messages(bad, safety_checker=service.has_safety_claim)


# ---- 2. Deterministic rendering of supported non-sensitive keys ----

@pytest.mark.parametrize(
    "key,params,en_expect,ur_expect",
    [
        ("suggest_safe_dish", {"dish_name": "Chicken Tikka"}, "Chicken Tikka", "Chicken Tikka"),
        ("no_safe_dish", {}, "cannot suggest a suitable dish", "مناسب ڈش تجویز نہیں کر سکتا"),
        ("calorie_reply", {"dish_name": "Chicken Tikka", "dish_calories": 420.4, "remaining_calories": 1200}, "420 kcal", "1200 کیلوریز"),
        ("calorie_over_budget", {"dish_name": "BBQ Platter", "dish_calories": 950, "remaining_calories": 300}, "exceeds your remaining budget of 300 kcal", "950 کیلوریز"),
        ("safe_within_budget", {"dish_name": "Chicken Tikka", "remaining_after": 780}, "780 kcal left", "780 کیلوریز باقی"),
        ("calorie_data_unavailable", {}, "cannot check your calorie budget", "کیلوریز کے ہدف کی جانچ نہیں ہو سکتی"),
        ("safety_data_unavailable", {}, "allergy or ingredient information is incomplete", "معلومات نامکمل"),
        ("unknown_question", {}, "menu dishes, ingredient information and your calorie budget", "مینو کی ڈشز"),
    ],
)
def test_render_supported_keys_en_and_ur(loaded_messages, key, params, en_expect, ur_expect):
    en_out = fb.render_fallback(key, "en", params, messages=loaded_messages, safety_checker=service.has_safety_claim)
    ur_out = fb.render_fallback(key, "ur", params, messages=loaded_messages, safety_checker=service.has_safety_claim)
    assert en_expect in en_out
    assert ur_expect in ur_out
    assert not service.has_safety_claim(en_out)
    assert not service.has_safety_claim(ur_out)
    assert "{" not in en_out and "}" not in en_out
    assert "{" not in ur_out and "}" not in ur_out


# ---- 3. Policy restrictions: allergen_name / allergen_alert / cross_contact_caution blocked ----

@pytest.mark.parametrize("restricted_key", ["allergen_alert", "cross_contact_caution"])
@pytest.mark.parametrize("lang", ["en", "ur"])
def test_policy_restricted_allergen_keys_never_expose_allergen_name(loaded_messages, restricted_key, lang):
    out = fb.render_fallback(
        restricted_key,
        lang,
        {"dish_name": "Dairy Biryani", "allergen_name": "dairy"},
        messages=loaded_messages,
        safety_checker=service.has_safety_claim,
    )
    assert out == loaded_messages["no_safe_dish"][lang]
    assert "dairy" not in out.lower()
    assert "Dairy Biryani" not in out


# ---- 4. Invalid placeholders, numeric edge cases, unsupported language, missing messages ----

@pytest.mark.parametrize("bad_dish", [None, "", "   ", "Bad {brace}", "Allergen-Free Cake", 123])
def test_render_rejects_invalid_or_unsafe_dish_name(loaded_messages, bad_dish):
    out = fb.render_fallback(
        "suggest_safe_dish",
        "en",
        {"dish_name": bad_dish},
        messages=loaded_messages,
        safety_checker=service.has_safety_claim,
    )
    assert out == loaded_messages["no_safe_dish"]["en"]
    assert "None" not in out


@pytest.mark.parametrize("bad_num", [None, True, False, float("nan"), float("inf"), float("-inf"), "420", ""])
def test_render_rejects_invalid_numeric_without_substituting_zero(loaded_messages, bad_num):
    out = fb.render_fallback(
        "safe_within_budget",
        "en",
        {"dish_name": "Chicken Tikka", "remaining_after": bad_num},
        messages=loaded_messages,
        safety_checker=service.has_safety_claim,
    )
    assert out == loaded_messages["calorie_data_unavailable"]["en"]
    assert "0 kcal" not in out


def test_render_handles_missing_params_unknown_key_unsupported_lang_and_none_messages(loaded_messages):
    # Missing placeholder -> safe fallback, never KeyError
    assert fb.render_fallback("suggest_safe_dish", "en", {}, messages=loaded_messages) == loaded_messages["no_safe_dish"]["en"]
    assert fb.render_fallback("calorie_reply", "en", {"dish_name": "Tikka"}, messages=loaded_messages) == loaded_messages["calorie_data_unavailable"]["en"]
    # Unknown key -> no_safe_dish
    assert fb.render_fallback("nonexistent_key", "ur", {}, messages=loaded_messages) == loaded_messages["no_safe_dish"]["ur"]
    # Unsupported language normalizes to en
    assert fb.render_fallback("no_safe_dish", "fr", {}, messages=loaded_messages) == loaded_messages["no_safe_dish"]["en"]
    # None messages -> built-in templates.py generic fallback
    assert fb.render_fallback("suggest_safe_dish", "en", {"dish_name": "Tikka"}, messages=None) == T.REPLY["en"]["no_dishes"]
    assert fb.render_fallback("suggest_safe_dish", "ur", {"dish_name": "Tikka"}, messages=None) == T.REPLY["ur"]["no_dishes"]


# ---- 5. Real-app HTTP POST /aria/message integration ----

def _make_dish(dish_id: str, name_en: str, name_ur: str, ingredients: list[str], allergens=None, traces=None) -> Dish:
    return Dish(
        id=dish_id,
        name=LocalizedText(en=name_en, ur=name_ur),
        description=LocalizedText(en=f"{name_en} desc", ur=f"{name_ur} تفصیل"),
        ingredients=ingredients,
        allergen_ids=list(allergens or []),
        trace_flags=list(traces or []),
        nutrition=Nutrition(calories_kcal=420, protein_g=20, carbs_g=30, fat_g=10, sugar_g=4),
        category="Pakistani Food",
        thumbnail_url=f"/img/{dish_id}.png",
        poster_url=f"/img/{dish_id}-poster.png",
        glb_url=f"/models/{dish_id}.glb",
        updated_at=FRESH,
    )


@pytest.fixture
def http_env(monkeypatch):
    db = mongomock.MongoClient().zaad
    monkeypatch.setattr(stores, "get_db", lambda: db)
    monkeypatch.setattr(db_mod, "get_db", lambda: db)
    monkeypatch.setattr(settings, "jwt_secret", TEST_JWT_SECRET)
    monkeypatch.setattr(settings, "llm_provider", "none")
    monkeypatch.setattr(settings, "gemini_api_key", "")
    stores.ensure_indexes()
    stores.upsert_dish(_make_dish("safe_tikka", "Chicken Tikka", "چکن تکہ", ["chicken", "lemon", "salt"]))
    stores.upsert_dish(_make_dish("danger_biryani", "Dairy Biryani", "چکن بریانی", ["rice", "yogurt"], ["dairy"]))
    stores.upsert_dish(_make_dish("caution_kebab", "Shared Kebab", "شیئرڈ کباب", ["beef", "onion"], traces=["shared_kitchen"]))
    stores.save_profile(Profile(
        user_id="u-fbk10",
        allergen_ids=["dairy"],
        calorie_goal=2000,
        diet_type="maintenance",
        language="en",
        profile_complete=True,
        updated_at=FRESH,
    ))
    prev = dict(app.dependency_overrides)
    app.dependency_overrides.clear()
    app.dependency_overrides[deps.get_now] = lambda: NOW_UTC
    app.dependency_overrides[deps.get_llm_provider] = lambda: None
    fb.clear_fallback_cache()
    try:
        with TestClient(app) as client:
            yield client
    finally:
        fb.clear_fallback_cache()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(prev)


def _hdr(uid: str = "u-fbk10") -> dict[str, str]:
    return {"Authorization": f"Bearer {auth.create_access_token(uid)}"}


@pytest.mark.parametrize("lang,expected_name", [("en", "Chicken Tikka"), ("ur", "چکن تکہ")])
def test_http_aria_uses_validated_fallback_file_and_preserves_guardian_safety(
    http_env, fallback_file: Path, monkeypatch, lang, expected_name
):
    monkeypatch.setattr(fb, "DEFAULT_FALLBACK_PATH", fallback_file)
    r = http_env.post(
        "/aria/message",
        json={"message": "Suggest a dish", "inputMode": "text", "language": lang},
        headers=_hdr(),
    )
    assert r.status_code == 200
    body = r.json()
    assert set(body.keys()) == {"reply", "dishCards"}
    assert [c["dishId"] for c in body["dishCards"]] == ["safe_tikka"]
    assert expected_name in body["reply"]
    assert "Dairy Biryani" not in body["reply"]
    assert "Shared Kebab" not in body["reply"]
    assert not service.has_safety_claim(body["reply"])


def test_http_aria_uses_safety_data_unavailable_when_profile_missing(http_env, fallback_file: Path, monkeypatch):
    monkeypatch.setattr(fb, "DEFAULT_FALLBACK_PATH", fallback_file)
    r = http_env.post(
        "/aria/message",
        json={"message": "Suggest a dish", "inputMode": "text", "language": "en"},
        headers=_hdr("user-without-profile"),
    )
    assert r.status_code == 200
    body = r.json()
    assert body["dishCards"] == []
    assert body["reply"] == APPROVED_PR82_PAYLOAD["messages"]["safety_data_unavailable"]["en"]


def test_http_aria_blocked_dish_keeps_reason_free_refusal(http_env, fallback_file: Path, monkeypatch):
    monkeypatch.setattr(fb, "DEFAULT_FALLBACK_PATH", fallback_file)
    r = http_env.post(
        "/aria/message",
        json={"message": "Can I eat Dairy Biryani?", "inputMode": "text", "language": "en"},
        headers=_hdr(),
    )
    assert r.status_code == 200
    body = r.json()
    assert body["reply"].startswith("I can't recommend Dairy Biryani for you.")
    assert "saved allergy" not in body["reply"].lower()


def test_http_aria_falls_back_to_builtin_templates_when_json_missing_or_corrupt(http_env, tmp_path: Path, monkeypatch):
    corrupt = tmp_path / "corrupt.json"
    corrupt.write_text("{broken", encoding="utf-8")
    monkeypatch.setattr(fb, "DEFAULT_FALLBACK_PATH", corrupt)
    r = http_env.post(
        "/aria/message",
        json={"message": "Suggest a dish", "inputMode": "text", "language": "en"},
        headers=_hdr(),
    )
    assert r.status_code == 200
    body = r.json()
    assert body["reply"] == T.REPLY["en"]["with_dishes"]
    assert [c["dishId"] for c in body["dishCards"]] == ["safe_tikka"]


# ---- 6. Distinct deterministic DANGER vs. UNAVAILABLE responses (EN & UR) ----

@pytest.mark.parametrize("lang", ["en", "ur"])
def test_builtin_danger_and_unavailable_templates_are_distinct_and_claim_free(lang):
    danger_detail = T.BLOCKED_DETAIL["DANGER"][lang]
    unavail_detail = T.BLOCKED_DETAIL["UNAVAILABLE"][lang]
    unavail_menu = T.REPLY[lang]["safety_unavailable"]
    no_dishes = T.REPLY[lang]["no_dishes"]

    assert danger_detail != unavail_detail
    assert unavail_menu != no_dishes
    for text in (danger_detail, unavail_detail, unavail_menu):
        assert text.strip()
        assert not service.has_safety_claim(text)
        assert not fb._default_safety_checker(text)
    assert fb.render_fallback("safety_data_unavailable", lang, messages=None) == unavail_menu


@pytest.mark.parametrize("lang", ["en", "ur"])
def test_http_aria_distinguishes_danger_unavailable_and_caution_without_llm(
    http_env, fallback_file: Path, monkeypatch, lang
):
    from app.llm.fake import FakeProvider

    stores.upsert_dish(_make_dish("unavail_soup", "Mystery Soup", "نامعلوم سوپ", []))
    monkeypatch.setattr(fb, "DEFAULT_FALLBACK_PATH", fallback_file)
    fake = FakeProvider("Try it, it is great!")
    app.dependency_overrides[deps.get_llm_provider] = lambda: fake

    q_danger = "Can I eat Dairy Biryani?" if lang == "en" else "کیا میں چکن بریانی کھا سکتا ہوں؟"
    q_unavail = "Can I eat Mystery Soup?" if lang == "en" else "کیا میں نامعلوم سوپ پی سکتا ہوں؟"
    q_caution = "Can I eat Shared Kebab?" if lang == "en" else "کیا میں شیئرڈ کباب کھا سکتا ہوں؟"

    r_danger = http_env.post("/aria/message", json={"message": q_danger, "inputMode": "text", "language": lang}, headers=_hdr())
    r_unavail = http_env.post("/aria/message", json={"message": q_unavail, "inputMode": "text", "language": lang}, headers=_hdr())
    r_caution = http_env.post("/aria/message", json={"message": q_caution, "inputMode": "text", "language": lang}, headers=_hdr())

    assert r_danger.status_code == 200
    assert r_unavail.status_code == 200
    assert r_caution.status_code == 200
    assert fake.calls == []  # zero LLM calls for DANGER, UNAVAILABLE, and CAUTION

    b_danger, b_unavail, b_caution = r_danger.json(), r_unavail.json(), r_caution.json()
    for body in (b_danger, b_unavail, b_caution):
        assert set(body.keys()) == {"reply", "dishCards"}
        assert [c["dishId"] for c in body["dishCards"]] == ["safe_tikka"]  # SAFE-only cards
        assert not service.has_safety_claim(body["reply"])

    # Distinct wording between DANGER, UNAVAILABLE, and CAUTION
    assert T.BLOCKED_DETAIL["DANGER"][lang] in b_danger["reply"]
    assert T.BLOCKED_DETAIL["UNAVAILABLE"][lang] not in b_danger["reply"]

    assert T.BLOCKED_DETAIL["UNAVAILABLE"][lang] in b_unavail["reply"]
    assert T.BLOCKED_DETAIL["DANGER"][lang] not in b_unavail["reply"]

    assert T.BLOCKED_DETAIL["DANGER"][lang] not in b_caution["reply"]
    assert T.BLOCKED_DETAIL["UNAVAILABLE"][lang] not in b_caution["reply"]

    # Allergen-name policy preserved: Urdu/English allergen names never surfaced as reason
    assert "دودھ" not in b_danger["reply"]
    assert "saved allergy" not in b_danger["reply"].lower()


@pytest.mark.parametrize("lang", ["en", "ur"])
def test_http_aria_all_unavailable_dishes_use_safety_unavailable_with_and_without_json(
    http_env, fallback_file: Path, tmp_path: Path, monkeypatch, lang
):
    # Replace menu with only an UNAVAILABLE dish (missing ingredients)
    stores.get_db().dishes.delete_many({})
    stores.upsert_dish(_make_dish("unavail_soup", "Mystery Soup", "نامعلوم سوپ", []))

    # 1. Valid fallback-messages.json -> safety_data_unavailable
    monkeypatch.setattr(fb, "DEFAULT_FALLBACK_PATH", fallback_file)
    fb.clear_fallback_cache()
    r_json = http_env.post(
        "/aria/message",
        json={"message": "Suggest a dish", "inputMode": "text", "language": lang},
        headers=_hdr(),
    )
    assert r_json.status_code == 200
    b_json = r_json.json()
    assert b_json["dishCards"] == []
    assert b_json["reply"] == APPROVED_PR82_PAYLOAD["messages"]["safety_data_unavailable"][lang]
    assert not service.has_safety_claim(b_json["reply"])

    # 2. Missing/corrupt fallback-messages.json -> degrades safely to built-in template without crashing
    missing = tmp_path / "missing.json"
    monkeypatch.setattr(fb, "DEFAULT_FALLBACK_PATH", missing)
    fb.clear_fallback_cache()
    r_builtin = http_env.post(
        "/aria/message",
        json={"message": "Suggest a dish", "inputMode": "text", "language": lang},
        headers=_hdr(),
    )
    assert r_builtin.status_code == 200
    b_builtin = r_builtin.json()
    assert b_builtin["dishCards"] == []
    assert b_builtin["reply"] == T.REPLY[lang]["no_dishes"]
    assert not service.has_safety_claim(b_builtin["reply"])

    # 3. Asking directly about the UNAVAILABLE dish still gives the distinct UNAVAILABLE reply even when JSON is missing
    q_unavail = "Can I eat Mystery Soup?" if lang == "en" else "کیا میں نامعلوم سوپ پی سکتا ہوں؟"
    r_direct = http_env.post(
        "/aria/message",
        json={"message": q_unavail, "inputMode": "text", "language": lang},
        headers=_hdr(),
    )
    assert r_direct.status_code == 200
    b_direct = r_direct.json()
    assert b_direct["dishCards"] == []
    assert T.BLOCKED_DETAIL["UNAVAILABLE"][lang] in b_direct["reply"]
    assert T.BLOCKED_DETAIL["DANGER"][lang] not in b_direct["reply"]
    assert not service.has_safety_claim(b_direct["reply"])
