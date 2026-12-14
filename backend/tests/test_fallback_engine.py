"""Tests for the deterministic rule-based fallback engine (S4-FM-30, FR-FBK-04 to 10).

Test dishes and profiles here are test data, not verified restaurant data.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.fallback import build_fallback_log, evaluate_dish_fallback
from app.guardian import load_default_rules

NOW = datetime(2026, 11, 22, 12, 0, tzinfo=timezone.utc)
FRESH = "2026-11-20T10:00:00Z"
OLD = "2026-09-01T10:00:00Z"
RULES = load_default_rules()

BASE_PROFILE = {
    "allergens": ["dairy"],
    "dailyCalorieGoal": 1000,
    "dietType": "weight_loss",
}


def dish(**overrides):
    base = {
        "id": "d-safe",
        "nameEn": "Grilled Salad",
        "nameUr": "گرلڈ سلاد",
        "ingredients": ["lettuce", "chicken", "olive oil"],
        "allergens": [],
        "traces": [],
        "traceFlags": [],
        "calories": 300,
        "protein": 28,
        "carbs": 10,
        "fat": 12,
        "sugar": 2,
        "updatedAt": FRESH,
    }
    base.update(overrides)
    return base


def test_danger_returns_red_blocked_even_when_over_budget_or_missing_calories():
    # FR-FBK-05: red alert immediately if allergen detected (both direct tag and hidden ingredient)
    biryani = dish(id="d-bir", nameEn="Biryani", ingredients=["rice", "ghee"], calories=None)
    res = evaluate_dish_fallback(biryani, BASE_PROFILE, RULES, now=NOW, language="en")
    assert res["level"] == "RED"
    assert res["status"] == "DANGER"
    assert res["blocked"] is True
    assert res["allergen"]["status"] == "DANGER"
    assert "blocked" in res["message"].lower()


def test_over_budget_with_no_allergen_returns_amber():
    # FR-FBK-06: amber caution when calories exceed remaining budget and no allergen detected
    consumed = [{"confirmationId": "c1", "dishId": "x", "calories": 800}]  # 200 remaining
    res = evaluate_dish_fallback(dish(calories=350), BASE_PROFILE, RULES, consumed=consumed, now=NOW, language="en")
    assert res["level"] == "AMBER"
    assert res["status"] == "OVER_BUDGET"
    assert res["blocked"] is False
    assert res["calorie"]["status"] == "OVER_BUDGET"
    assert res["calorie"]["remainingAfter"] == -150


def test_safe_and_within_budget_returns_green_without_false_safety_guarantee():
    # FR-FBK-07 + FR-ALG-09: green confirmation, advisory wording, disclaimer always attached
    res = evaluate_dish_fallback(dish(calories=300), BASE_PROFILE, RULES, now=NOW, language="en")
    assert res["level"] == "GREEN"
    assert res["status"] == "SAFE_AND_FITS"
    assert res["blocked"] is False
    assert res["calorie"]["status"] == "FITS"
    assert res["calorie"]["remainingAfter"] == 700
    assert "cross-contamination" in res["disclaimer"].lower()


def test_trace_flag_returns_amber_caution_requiring_staff():
    # Conservative flat traceFlags expansion matching origin/main allergy.py
    fries = dish(id="d-fries", nameEn="Fries", ingredients=["potato", "oil"], traceFlags=["shared_fryer"])
    res = evaluate_dish_fallback(fries, BASE_PROFILE, RULES, now=NOW, language="en")
    assert res["level"] == "AMBER"
    assert res["status"] == "CAUTION"
    assert res["blocked"] is False
    assert res["requiresStaffConfirmation"] is True


def test_stale_missing_profile_or_draft_dish_never_returns_green():
    stale = evaluate_dish_fallback(dish(updatedAt=OLD), BASE_PROFILE, RULES, now=NOW)
    assert stale["level"] == "UNAVAILABLE" and stale["requiresStaffConfirmation"] is True

    no_profile = evaluate_dish_fallback(dish(), None, RULES, now=NOW)
    assert no_profile["level"] == "UNAVAILABLE" and "no_profile" in no_profile["allergen"]["reasons"]

    draft = evaluate_dish_fallback(dish(lifecycleState="draft"), BASE_PROFILE, RULES, now=NOW)
    assert draft["level"] == "UNAVAILABLE" and draft["status"] == "UNAVAILABLE"

    no_dish = evaluate_dish_fallback(None, BASE_PROFILE, RULES, now=NOW)
    assert no_dish["level"] == "UNAVAILABLE"


def test_safe_dish_with_missing_nutrition_or_missing_goal_is_amber_not_green():
    no_kcal = evaluate_dish_fallback(dish(calories=None), BASE_PROFILE, RULES, now=NOW)
    assert no_kcal["level"] == "AMBER"
    assert no_kcal["status"] == "CALORIE_UNAVAILABLE"

    no_goal_profile = {"allergens": ["dairy"], "dietType": "weight_loss"}
    no_goal = evaluate_dish_fallback(dish(calories=300), no_goal_profile, RULES, now=NOW)
    assert no_goal["level"] == "AMBER"
    assert no_goal["status"] == "CALORIE_UNAVAILABLE"


@pytest.mark.parametrize("lang", ["en", "ur"])
def test_no_fallback_error_jargon_in_any_state_and_bilingual_messages(lang):
    # FR-FBK-08 + FR-FBK-10: no error/timeout/fallback wording; valid en & ur text
    cases = [
        evaluate_dish_fallback(dish(ingredients=["ghee"]), BASE_PROFILE, RULES, now=NOW, language=lang),
        evaluate_dish_fallback(dish(updatedAt=OLD), BASE_PROFILE, RULES, now=NOW, language=lang),
        evaluate_dish_fallback(dish(traceFlags=["shared_fryer"]), BASE_PROFILE, RULES, now=NOW, language=lang),
        evaluate_dish_fallback(dish(calories=1200), BASE_PROFILE, RULES, now=NOW, language=lang),
        evaluate_dish_fallback(dish(calories=None), BASE_PROFILE, RULES, now=NOW, language=lang),
        evaluate_dish_fallback(dish(calories=300), BASE_PROFILE, RULES, now=NOW, language=lang),
    ]
    forbidden = ("fallback", "timeout", "timed out", "error", "failed", "llm", "504", "spinner")
    for out in cases:
        low = out["message"].lower()
        assert out["language"] == lang
        assert out["message"].strip() and out["disclaimer"].strip()
        assert not any(w in low for w in forbidden)
        if lang == "ur":
            assert any("\u0600" <= ch <= "\u06ff" for ch in out["message"])


def test_invalid_language_raises_value_error():
    with pytest.raises(ValueError):
        evaluate_dish_fallback(dish(), BASE_PROFILE, RULES, now=NOW, language="fr")


def test_build_fallback_log_matches_contract():
    payload = build_fallback_log("timeout", "/aria/message", NOW)
    assert payload == {
        "reason": "timeout",
        "endpoint": "/aria/message",
        "occurredAt": "2026-11-22T12:00:00Z",
    }
    with pytest.raises(ValueError):
        build_fallback_log("unknown", "/aria/message", NOW)
    with pytest.raises(ValueError):
        build_fallback_log("offline", "   ", NOW)
