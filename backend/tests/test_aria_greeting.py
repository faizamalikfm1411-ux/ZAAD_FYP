"""FR-PROF-08, FR-PROF-09, FR-MEM-06, FR-ALG-09: Deterministic bilingual ARIA greetings.

Covers:
- English and Urdu generic greetings (first-time / missing / empty / malformed / unavailable memory).
- English and Urdu personalized greetings (returning customers with meaningful stored preferences).
- Nonzero eventCount without meaningful preference signals falls back to generic.
- Daypart salutation behavior and Asia/Karachi (UTC+5) timezone boundaries.
- Zero allergen-safety claims (FR-ALG-09) and zero rejectedDishIds leakage.
- Backwards-compatible integration into service.proactive_recommend().
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.aria import service
from app.guardian import load_default_rules

NOW_LUNCH_UTC = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)  # 13:00 PKT (lunch)


def _empty_fp() -> dict:
    return {
        "version": 1,
        "cuisine": {"Pakistani Food": 0.0, "Fast Food": 0.0, "Desserts": 0.0},
        "topCuisine": None,
        "spice": {"level": None, "samples": 0},
        "portion": None,
        "rejectedDishIds": [],
        "eventCount": 0,
        "skippedEvents": 0,
    }


def _dish(dish_id: str, name_en: str, name_ur: str, kcal: float, category: str = "Pakistani Food",
          allergens: list[str] | None = None) -> dict:
    return {
        "id": dish_id,
        "nameEn": name_en,
        "nameUr": name_ur,
        "category": category,
        "ingredients": ["rice", "spices"],
        "allergens": list(allergens or []),
        "traceFlags": [],
        "calories": kcal,
        "protein": 20.0,
        "carbs": 40.0,
        "fat": 10.0,
        "sugar": 3.0,
        "updatedAt": "2026-12-10T00:00:00Z",
    }


# ---- 1. Generic greetings (FR-PROF-09) ----
@pytest.mark.parametrize("language,expected_fragment", [
    ("en", "I'm ARIA, your menu assistant"),
    ("ur", "میں ARIA ہوں، آپ کا مینو معاون"),
])
def test_generic_greeting_for_first_time_or_missing_memory(language, expected_fragment):
    for fp in (None, {}, _empty_fp()):
        res = service.build_greeting(fp, language, now=NOW_LUNCH_UTC)
        assert res["mode"] == "generic"
        assert res["daypart"] == "lunch"
        assert expected_fragment in res["greeting"]
        assert service.has_safety_claim(res["greeting"]) is False


@pytest.mark.parametrize("bad_fp", [
    "corrupt-string",
    123,
    ["not", "a", "dict"],
    {"eventCount": True, "topCuisine": "Pakistani Food"},
    {"eventCount": -2, "topCuisine": "Pakistani Food"},
    {"eventCount": 0, "topCuisine": "Pakistani Food", "portion": "large"},
    {"eventCount": 3, "topCuisine": "Unknown Cuisine", "portion": "giant", "spice": {"level": 9, "samples": 2}},
    {"eventCount": 3, "topCuisine": None, "spice": {"level": float("nan"), "samples": 2}, "portion": None},
    {"eventCount": 3, "topCuisine": None, "spice": {"level": float("inf"), "samples": 2}, "portion": None},
    {"eventCount": 3, "topCuisine": None, "spice": {"level": float("-inf"), "samples": 2}, "portion": None},
    {"eventCount": 3, "topCuisine": None, "spice": {"level": -0.5, "samples": 2}, "portion": None},
    {"eventCount": 3, "topCuisine": None, "spice": {"level": True, "samples": 2}, "portion": None},
    {"eventCount": 3, "topCuisine": None, "spice": {"level": 2.0, "samples": 0}, "portion": None},
    {"eventCount": 3, "topCuisine": None, "spice": {"level": 2.0, "samples": False}, "portion": None},
])
def test_malformed_or_invalid_fingerprints_fall_back_to_generic(bad_fp):
    for lang in ("en", "ur"):
        res = service.build_greeting(bad_fp, lang, now=NOW_LUNCH_UTC)  # type: ignore[arg-type]
        assert res["mode"] == "generic"
        assert res["greeting"].strip()
        assert service.has_safety_claim(res["greeting"]) is False


def test_nonzero_event_count_without_meaningful_preferences_stays_generic():
    # Customer only rejected dishes: eventCount > 0, but no positive preference signals exist.
    fp = {
        "version": 1,
        "cuisine": {"Pakistani Food": 0.0, "Fast Food": 0.0, "Desserts": 0.0},
        "topCuisine": None,
        "spice": {"level": None, "samples": 0},
        "portion": None,
        "rejectedDishIds": ["synthetic-secret-dish-99", "spicy-special-42"],
        "eventCount": 4,
        "skippedEvents": 0,
    }
    for lang in ("en", "ur"):
        res = service.build_greeting(fp, lang, now=NOW_LUNCH_UTC)
        assert res["mode"] == "generic"
        assert "synthetic-secret-dish-99" not in res["greeting"]
        assert "spicy-special-42" not in res["greeting"]


# ---- 2. Personalized greetings (FR-PROF-08, FR-MEM-06) ----
@pytest.mark.parametrize("cuisine,en_label,ur_label", [
    ("Pakistani Food", "Pakistani food", "پاکستانی کھانے"),
    ("Fast Food", "fast food", "فاسٹ فوڈ"),
    ("Desserts", "desserts", "میٹھے پکوان"),
])
def test_personalized_greeting_localizes_cuisine_in_en_and_ur(cuisine, en_label, ur_label):
    fp = {**_empty_fp(), "eventCount": 3, "topCuisine": cuisine}
    en_res = service.build_greeting(fp, "en", now=NOW_LUNCH_UTC)
    ur_res = service.build_greeting(fp, "ur", now=NOW_LUNCH_UTC)

    assert en_res["mode"] == "personalized"
    assert "Welcome back" in en_res["greeting"]
    assert en_label in en_res["greeting"]

    assert ur_res["mode"] == "personalized"
    assert "دوبارہ خوش آمدید" in ur_res["greeting"]
    assert ur_label in ur_res["greeting"]


@pytest.mark.parametrize("spice_level,en_label,ur_label", [
    (0.5, "mild flavors", "ہلکے مصالحے"),
    (1.5, "medium-spiced dishes", "درمیانے مصالحے"),
    (2.5, "spicy dishes", "مصالحے دار کھانے"),
])
def test_personalized_greeting_supports_spice_without_cuisine(spice_level, en_label, ur_label):
    fp = {**_empty_fp(), "eventCount": 2, "spice": {"level": spice_level, "samples": 2}}
    en_res = service.build_greeting(fp, "en", hour=19)
    ur_res = service.build_greeting(fp, "ur", hour=19)

    assert en_res["mode"] == "personalized" and en_label in en_res["greeting"]
    assert ur_res["mode"] == "personalized" and ur_label in ur_res["greeting"]


@pytest.mark.parametrize("portion,en_label,ur_label", [
    ("small", "lighter portions", "ہلکے پورشن"),
    ("medium", "regular portions", "درمیانے پورشن"),
    ("large", "heartier portions", "بھرپور پورشن"),
])
def test_personalized_greeting_supports_portion_preference(portion, en_label, ur_label):
    fp = {**_empty_fp(), "eventCount": 2, "portion": portion}
    en_res = service.build_greeting(fp, "en", hour=13)
    ur_res = service.build_greeting(fp, "ur", hour=13)

    assert en_res["mode"] == "personalized" and en_label in en_res["greeting"]
    assert ur_res["mode"] == "personalized" and ur_label in ur_res["greeting"]


def test_personalized_greeting_caps_at_two_preferences_and_never_leaks_rejected_ids():
    fp = {
        **_empty_fp(),
        "eventCount": 6,
        "topCuisine": "Pakistani Food",
        "spice": {"level": 2.6, "samples": 3},
        "portion": "large",
        "rejectedDishIds": ["blocked-peanut-curry", "rejected-shrimp-bowl"],
    }
    en_res = service.build_greeting(fp, "en", hour=20)
    ur_res = service.build_greeting(fp, "ur", hour=20)

    assert en_res["mode"] == "personalized"
    assert "Pakistani food and spicy dishes" in en_res["greeting"]
    assert "heartier portions" not in en_res["greeting"]  # capped at 2 preferences
    assert "blocked-peanut-curry" not in en_res["greeting"]
    assert "rejected-shrimp-bowl" not in en_res["greeting"]

    assert ur_res["mode"] == "personalized"
    assert "پاکستانی کھانے اور مصالحے دار کھانے" in ur_res["greeting"]
    assert "blocked-peanut-curry" not in ur_res["greeting"]
    assert "rejected-shrimp-bowl" not in ur_res["greeting"]


# ---- 3. Daypart & Asia/Karachi (PKT = UTC+5) timezone boundaries ----
@pytest.mark.parametrize("utc_hour,expected_daypart,en_salutation,ur_salutation", [
    (0, "breakfast", "Good morning!", "صبح بخیر!"),   # 05:00 PKT -> breakfast start
    (5, "breakfast", "Good morning!", "صبح بخیر!"),   # 10:00 PKT -> breakfast
    (6, "lunch", "Good afternoon!", "السلام علیکم!"),  # 11:00 PKT -> lunch start
    (11, "snack", "Hello!", "السلام علیکم!"),          # 16:00 PKT -> afternoon snack
    (13, "dinner", "Good evening!", "شام بخیر!"),     # 18:00 PKT -> dinner start
    (18, "snack", "Hello!", "السلام علیکم!"),          # 23:00 PKT -> late-night snack
])
def test_daypart_salutation_respects_asia_karachi_timezone_boundaries(
    utc_hour, expected_daypart, en_salutation, ur_salutation
):
    utc_now = datetime(2026, 12, 12, utc_hour, 0, tzinfo=timezone.utc)
    en_res = service.build_greeting(None, "en", now=utc_now)
    ur_res = service.build_greeting(None, "ur", now=utc_now)
    assert en_res["daypart"] == expected_daypart
    assert en_res["greeting"].startswith(en_salutation)
    assert ur_res["daypart"] == expected_daypart
    assert ur_res["greeting"].startswith(ur_salutation)


@pytest.mark.parametrize("bad_hour", [-1, 24, True, "12"])
def test_build_greeting_rejects_invalid_explicit_hour(bad_hour):
    with pytest.raises(ValueError):
        service.build_greeting(None, "en", hour=bad_hour)  # type: ignore[arg-type]


# ---- 4. FR-ALG-09 no-safety-claim guarantee ----
def test_greetings_never_make_allergen_safety_or_verification_claims():
    forbidden = ("safe", "allergen", "allergy", "hypoallergenic", "verified", "محفوظ", "الرجی")
    fps = [
        None,
        _empty_fp(),
        {**_empty_fp(), "eventCount": 5, "topCuisine": "Pakistani Food", "spice": {"level": 2.5, "samples": 2}},
        {**_empty_fp(), "eventCount": 2, "topCuisine": "Desserts", "portion": "small"},
    ]
    for fp in fps:
        for lang in ("en", "ur"):
            for hour in (8, 13, 19, 23):
                text = service.build_greeting(fp, lang, hour=hour)["greeting"]
                assert service.has_safety_claim(text) is False
                low = text.lower()
                for word in forbidden:
                    assert word not in low, f"forbidden word {word!r} appeared in greeting: {text!r}"


# ---- 5. Backwards-compatible integration into service.proactive_recommend() ----
def test_proactive_recommend_includes_greeting_without_breaking_existing_contract():
    rules = load_default_rules()
    menu = [
        _dish("syn-bowl", "Spiced Rice Bowl", "مصالحہ چاول", 480.0, category="Pakistani Food"),
        _dish("syn-dairy", "Creamy Soup", "کریمی سوپ", 320.0, category="Pakistani Food", allergens=["dairy"]),
    ]
    profile = {"allergens": ["dairy"]}
    session_src = {"dailyCalorieGoal": 2000, "dietType": "maintenance", "consumed": []}

    # First-time customer -> generic greeting + existing proactive keys preserved.
    generic_out = service.proactive_recommend(
        menu, profile, session_src, rules, NOW_LUNCH_UTC, "en", fingerprint=None, hour=13
    )
    assert generic_out["status"] == "OK"
    assert generic_out["daypart"] == "lunch"
    assert generic_out["hunger"] is None
    assert [c["dishId"] for c in generic_out["dishCards"]] == ["syn-bowl"]
    assert "Spiced Rice Bowl" in generic_out["message"]
    assert generic_out["greetingMode"] == "generic"
    assert generic_out["greeting"].startswith("Good afternoon!")
    assert "Creamy Soup" not in generic_out["greeting"]

    # Returning customer with stored preferences -> personalized greeting in Urdu.
    fp = {
        **_empty_fp(),
        "eventCount": 3,
        "topCuisine": "Pakistani Food",
        "rejectedDishIds": ["syn-dairy"],
    }
    pers_out = service.proactive_recommend(
        menu, profile, session_src, rules, NOW_LUNCH_UTC, "ur", fingerprint=fp, hour=19
    )
    assert pers_out["status"] == "OK"
    assert pers_out["daypart"] == "dinner"
    assert [c["dishId"] for c in pers_out["dishCards"]] == ["syn-bowl"]
    assert pers_out["greetingMode"] == "personalized"
    assert "دوبارہ خوش آمدید" in pers_out["greeting"]
    assert "پاکستانی کھانے" in pers_out["greeting"]
    assert "syn-dairy" not in pers_out["greeting"]
    assert "کریمی سوپ" not in pers_out["greeting"]


def test_daypart_respects_non_utc_timezone_offsets_and_default_clock():
    # 09:00 UTC-5 == 14:00 UTC == 19:00 PKT (dinner), regardless of caller's local offset.
    est = timezone(timedelta(hours=-5))
    est_now = datetime(2026, 12, 12, 9, 0, tzinfo=est)
    res_est = service.build_greeting(None, "en", now=est_now)
    assert res_est["daypart"] == "dinner"
    assert res_est["greeting"].startswith("Good evening!")

    # 12:30 UTC+5 (PKT) == lunch; Urdu personalized lunch greeting must not repeat "خوش آمدید".
    pkt = timezone(timedelta(hours=5))
    pkt_lunch = datetime(2026, 12, 12, 12, 30, tzinfo=pkt)
    fp = {**_empty_fp(), "eventCount": 2, "topCuisine": "Pakistani Food"}
    res_ur_lunch = service.build_greeting(fp, "ur", now=pkt_lunch)
    assert res_ur_lunch["daypart"] == "lunch"
    assert res_ur_lunch["greeting"].startswith("السلام علیکم! دوبارہ خوش آمدید")
    assert res_ur_lunch["greeting"].count("خوش آمدید") == 1

    # now=None and hour=None uses current Asia/Karachi clock cleanly.
    res_default = service.build_greeting(None, "en", now=None, hour=None)
    assert res_default["mode"] == "generic"
    assert res_default["daypart"] in {"breakfast", "lunch", "dinner", "snack"}
    assert res_default["greeting"].strip()


def test_proactive_recommend_no_match_still_returns_valid_greeting():
    rules = load_default_rules()
    menu = [_dish("syn-dairy", "Creamy Soup", "کریمی سوپ", 320.0, allergens=["dairy"])]
    profile = {"allergens": ["dairy"]}
    session_src = {"dailyCalorieGoal": 2000, "dietType": "maintenance", "consumed": []}

    out_en = service.proactive_recommend(
        menu, profile, session_src, rules, NOW_LUNCH_UTC, "en", fingerprint=None, hour=13
    )
    assert out_en["status"] == "NO_MATCH"
    assert out_en["dishCards"] == []
    assert out_en["greetingMode"] == "generic"
    assert out_en["greeting"].startswith("Good afternoon!")
    assert service.has_safety_claim(out_en["greeting"]) is False

    fp = {**_empty_fp(), "eventCount": 2, "topCuisine": "Desserts"}
    out_ur = service.proactive_recommend(
        menu, profile, session_src, rules, NOW_LUNCH_UTC, "ur", fingerprint=fp, hour=13
    )
    assert out_ur["status"] == "NO_MATCH"
    assert out_ur["dishCards"] == []
    assert out_ur["greetingMode"] == "personalized"
    assert out_ur["greeting"].startswith("السلام علیکم! دوبارہ خوش آمدید")
    assert "میٹھے پکوان" in out_ur["greeting"]
    assert service.has_safety_claim(out_ur["greeting"]) is False
