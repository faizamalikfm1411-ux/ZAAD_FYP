"""Deterministic rule-based fallback engine (S4-FM-30, FR-FBK-04 to 10, FR-ALG-08/09).

Pure functions: no LLM, no network, no database I/O.
Reuses `app.guardian.evaluate_dish` and `app.health.calorie` directly so allergen and calorie
logic exist in one authoritative place (NFR-ARCH-01, NFR-ARCH-02).

Result levels (FR-FBK-05, 06, 07, plus fail-closed UNAVAILABLE):
  - RED         (status="DANGER")              : allergen detected (blocked=True).
  - UNAVAILABLE (status="UNAVAILABLE")         : missing/stale/unverified dish or missing profile (never GREEN).
  - AMBER       (status="CAUTION")             : cross-contact trace flag for customer's allergen.
  - AMBER       (status="OVER_BUDGET")         : no allergen match, but calories exceed remaining budget.
  - AMBER       (status="CALORIE_UNAVAILABLE") : no allergen match, but dish calories or calorie goal unavailable.
  - GREEN       (status="SAFE_AND_FITS")       : no allergen match in verified data AND within calorie budget.

Wording note:
  - Never uses fallback/error/timeout language (FR-FBK-08).
  - Never guarantees protection from cross-contamination (FR-ALG-09).
  - Urdu strings are drafts pending native Urdu speaker verification.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.api.deps import data_status
from app.guardian import evaluate_dish
from app.health import IntakeError, evaluate_dish_budget, new_session

FALLBACK_REASONS = ("timeout", "error", "offline")

# Advisory disclaimer (FR-ALG-09; Urdu is a draft pending native speaker review).
DISCLAIMER = {
    "en": (
        "Allergen results are advisory. They are based on ingredient data entered by the restaurant "
        "and do not guarantee protection from cross-contamination. If you have a serious allergy, "
        "check with restaurant staff before ordering."
    ),
    "ur": (
        "الرجی کے نتائج صرف مشورے کے طور پر ہیں۔ یہ ریستوران کے درج کردہ اجزاء کے ڈیٹا پر مبنی ہیں "
        "اور کراس کنٹیمینیشن سے تحفظ کی ضمانت نہیں دیتے۔ اگر آپ کو شدید الرجی ہے تو آرڈر سے پہلے "
        "ریستوران کے عملے سے پوچھ لیں۔"
    ),
}

# Bilingual user-facing messages (FR-FBK-08, FR-FBK-10). Never mentions fallback/error/timeout.
# Urdu strings are drafts pending native Urdu speaker review.
MESSAGES = {
    "en": {
        "DANGER": "{name} contains an allergen from your profile and is blocked.",
        "UNAVAILABLE": (
            "We could not check {name} because required ingredient or profile data is missing or out of date. "
            "Do not assume it is suitable. Please ask restaurant staff."
        ),
        "CAUTION": "{name} has a cross-contact notice for your profile. Please check with restaurant staff.",
        "OVER_BUDGET": (
            "No allergen match found in the available data for {name}, "
            "but it exceeds your remaining calorie budget ({kcal} kcal; {remaining} kcal remaining)."
        ),
        "CALORIE_UNAVAILABLE": (
            "No allergen match found in the available data for {name}. "
            "Calorie budget comparison is unavailable."
        ),
        "SAFE_AND_FITS": (
            "No allergen match found in the available data for {name}, "
            "and it fits your remaining calorie budget ({kcal} kcal; {remaining_after} kcal remaining after)."
        ),
    },
    "ur": {
        "DANGER": "{name} میں آپ کے پروفائل کی الرجی کا جزو موجود ہے اور یہ ڈش بلاک کر دی گئی ہے۔",
        "UNAVAILABLE": (
            "{name} کے اجزاء یا پروفائل کا ضروری ڈیٹا موجود نہیں یا پرانا ہے، اس لیے جانچ نہیں ہو سکی۔ "
            "براہِ کرم ریستوران کے عملے سے پوچھ لیں۔"
        ),
        "CAUTION": "{name} میں کراس کنٹیکٹ کا انتباہ موجود ہے۔ براہِ کرم ریستوران کے عملے سے تصدیق کریں۔",
        "OVER_BUDGET": (
            "دستیاب ڈیٹا میں {name} میں آپ کی الرجی سے مطابقت نہیں ملی، "
            "لیکن یہ آپ کے باقی ماندہ کیلوری ہدف سے زیادہ ہے ({kcal} کیلوریز؛ باقی {remaining} کیلوریز)۔"
        ),
        "CALORIE_UNAVAILABLE": (
            "دستیاب ڈیٹا میں {name} میں آپ کی الرجی سے مطابقت نہیں ملی۔ "
            "کیلوری ہدف کا موازنہ دستیاب نہیں ہے۔"
        ),
        "SAFE_AND_FITS": (
            "دستیاب ڈیٹا میں {name} میں آپ کی الرجی سے مطابقت نہیں ملی، "
            "اور یہ آپ کے باقی ماندہ کیلوری ہدف میں فٹ ہے ({kcal} کیلوریز؛ بعد میں باقی {remaining_after} کیلوریز)۔"
        ),
    },
}


def _dish_name(dish: dict[str, Any] | None, language: str) -> str:
    if not isinstance(dish, dict):
        return "یہ ڈش" if language == "ur" else "this dish"
    if language == "ur" and dish.get("nameUr"):
        return str(dish["nameUr"])
    if dish.get("nameEn"):
        return str(dish["nameEn"])
    if dish.get("id"):
        return str(dish["id"])
    return "یہ ڈش" if language == "ur" else "this dish"


def _expand_traces(dish: dict[str, Any], engine_profile: dict[str, Any] | None, rules: dict[str, Any]) -> list[dict]:
    """Conservative expansion of flat traceFlags matching backend/app/api/allergy.py."""
    traces = list(dish.get("traces") or [])
    known = {a["id"] for a in rules.get("allergens", [])}
    user_allergens = (engine_profile or {}).get("allergens") or []
    for flag in dish.get("traceFlags") or []:
        traces += [{"allergenId": a, "flag": flag} for a in user_allergens if a in known]
    return traces


def _evaluate_calorie(dish: dict[str, Any] | None, profile: dict[str, Any] | None,
                      consumed: list[dict[str, Any]] | tuple[dict[str, Any], ...]) -> dict[str, Any]:
    if not isinstance(profile, dict):
        return {
            "status": "UNAVAILABLE",
            "reason": "profile_incomplete",
            "remaining": None,
            "remainingAfter": None,
            "flags": [],
        }
    try:
        session = new_session(profile.get("dailyCalorieGoal"), profile.get("dietType"))
    except IntakeError:
        return {
            "status": "UNAVAILABLE",
            "reason": "profile_incomplete",
            "remaining": None,
            "remainingAfter": None,
            "flags": [],
        }
    session["consumed"] = [dict(e) for e in consumed]
    return evaluate_dish_budget(session, dish)


def evaluate_dish_fallback(
    dish: dict[str, Any] | None,
    profile: dict[str, Any] | None,
    rules: dict[str, Any],
    *,
    consumed: list[dict[str, Any]] | tuple[dict[str, Any], ...] = (),
    now: datetime | None = None,
    language: str = "en",
) -> dict[str, Any]:
    """Produce an instant deterministic dish-level fallback verdict (FR-FBK-04 to 10).

    Uses only pre-supplied dish/profile/intake/rules dicts — zero network or LLM calls.
    """
    if language not in MESSAGES:
        raise ValueError("language must be 'en' or 'ur'")
    current_time = now if now is not None else datetime.now(timezone.utc)
    engine_profile = None if not isinstance(profile, dict) else {"allergens": profile.get("allergens")}

    if isinstance(dish, dict):
        status_str = dish.get("dataStatus") or data_status(dish, current_time)
        if dish.get("lifecycleState", "live") != "live":
            status_str = "unverified"
        engine_dish: dict[str, Any] | None = {
            "ingredients": dish.get("ingredients"),
            "allergens": dish.get("allergens", []),
            "traces": _expand_traces(dish, engine_profile, rules),
            "dataStatus": status_str,
        }
    else:
        engine_dish = None

    allergen = evaluate_dish(engine_dish, engine_profile, rules)
    calorie = _evaluate_calorie(dish, profile, consumed)
    name = _dish_name(dish, language)
    allergen_status = allergen["status"]

    if allergen_status == "DANGER":
        level, status = "RED", "DANGER"
        blocked, staff = True, False
        message = MESSAGES[language]["DANGER"].format(name=name)
    elif allergen_status == "UNAVAILABLE":
        level, status = "UNAVAILABLE", "UNAVAILABLE"
        blocked, staff = False, True
        message = MESSAGES[language]["UNAVAILABLE"].format(name=name)
    elif allergen_status == "CAUTION":
        level, status = "AMBER", "CAUTION"
        blocked, staff = False, True
        message = MESSAGES[language]["CAUTION"].format(name=name)
    elif calorie["status"] == "OVER_BUDGET":
        level, status = "AMBER", "OVER_BUDGET"
        blocked, staff = False, False
        message = MESSAGES[language]["OVER_BUDGET"].format(
            name=name,
            kcal=round(dish["calories"]),
            remaining=round(calorie["remaining"]),
        )
    elif calorie["status"] == "FITS":
        level, status = "GREEN", "SAFE_AND_FITS"
        blocked, staff = False, False
        message = MESSAGES[language]["SAFE_AND_FITS"].format(
            name=name,
            kcal=round(dish["calories"]),
            remaining_after=round(calorie["remainingAfter"]),
        )
    else:
        level, status = "AMBER", "CALORIE_UNAVAILABLE"
        blocked, staff = False, False
        message = MESSAGES[language]["CALORIE_UNAVAILABLE"].format(name=name)

    return {
        "dishId": dish.get("id") if isinstance(dish, dict) else None,
        "level": level,
        "status": status,
        "blocked": blocked,
        "requiresStaffConfirmation": staff,
        "language": language,
        "message": message,
        "disclaimer": DISCLAIMER[language],
        "allergen": allergen,
        "calorie": calorie,
    }


def build_fallback_log(reason: str, endpoint: str, occurred_at: datetime | None = None) -> dict[str, str]:
    """Build a silent fallback telemetry payload matching POST /logs/fallback (FR-FBK-09)."""
    if reason not in FALLBACK_REASONS:
        raise ValueError(f"reason must be one of {FALLBACK_REASONS}")
    if not isinstance(endpoint, str) or not endpoint.strip():
        raise ValueError("endpoint is required")
    ts = occurred_at if occurred_at is not None else datetime.now(timezone.utc)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return {
        "reason": reason,
        "endpoint": endpoint.strip(),
        "occurredAt": ts.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
