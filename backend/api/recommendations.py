"""GET /recommendations (OpenAPI contract, S4-FM-29, FR-REC-01 to FR-REC-09).

Serves proactive dish picks in the customer's language with deterministic Allergy Guardian
filtering and simple calorie/hunger/time-of-day ordering. Khansa's ranking module can plug
into `deps.get_recommendation_ranker` later without changing her tasks.

Safety guarantees:
  - No LLM is called (FR-ALG-08).
  - Only live dishes whose Guardian verdict is SAFE are eligible; DANGER, CAUTION, UNAVAILABLE,
    draft, stale, or malformed dishes are always excluded (FR-REC-03, FR-REC-07).
  - If a custom ranker is plugged in, Guardian filtering still runs first and the endpoint
    drops any dish ID not in the verified SAFE candidate set.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

from fastapi import APIRouter, Depends, Query

from health import IntakeError, new_session

from . import deps
from .allergy import guardian_result

router = APIRouter(tags=["Memory"])

MAX_RECOMMENDATIONS = 5

# Hunger level (1-5) maps to desired portion size (share of remaining budget, capped by baseline kcal).
_HUNGER_FRACTION = {1: 0.25, 2: 0.35, 3: 0.50, 4: 0.65, 5: 0.80}
_HUNGER_BASELINE_KCAL = {1: 250.0, 2: 380.0, 3: 520.0, 4: 680.0, 5: 850.0}

# Urdu strings are drafts pending native Urdu speaker verification (FR-MENU-20 / S3-FM-18).
_NO_PROFILE_MESSAGE = {
    "en": "Complete your allergy and nutrition profile to see dish recommendations.",
    "ur": "ڈش کی تجاویز دیکھنے کے لیے اپنا الرجی اور غذائیت کا پروفائل مکمل کریں۔",
}
_NO_MATCH_MESSAGE = {
    "en": "No live dishes match your allergen profile and remaining calorie budget right now.",
    "ur": "اس وقت کوئی دستیاب ڈش آپ کے الرجی پروفائل اور باقی کیلوری ہدف کے مطابق نہیں ہے۔",
}


def _language(profile: dict | None) -> str:
    lang = (profile or {}).get("language")
    return lang if lang in ("en", "ur") else "en"


def _budget(user_id: str, profile: dict | None, intake, now: datetime) -> tuple[float | None, float | None]:
    if profile is None:
        return None, None
    try:
        session = new_session(profile.get("dailyCalorieGoal"), profile.get("dietType"))
    except IntakeError:
        return None, None  # never invent a default calorie goal
    day = now.astimezone(deps.DAY_TZ).date().isoformat()
    consumed = intake.consumed(user_id, day)
    goal = float(session["dailyGoal"])
    remaining = goal - sum(float(e["calories"]) for e in consumed)
    return goal, remaining


def _time_slot(hour: int) -> str:
    if 5 <= hour < 11:
        return "morning"
    if 11 <= hour < 16:
        return "lunch"
    if 16 <= hour < 22:
        return "dinner"
    return "late"


def _target_calories(remaining: float | None, hour: int, hunger: int | None) -> float:
    if hunger is not None:
        base = _HUNGER_BASELINE_KCAL[hunger]
        if remaining is None:
            return base
        return min(remaining, max(150.0, remaining * _HUNGER_FRACTION[hunger], base * 0.6))
    slot = _time_slot(hour)
    slot_base = 350.0 if slot in ("morning", "late") else 520.0
    if remaining is None:
        return slot_base
    return min(remaining, slot_base)


def _reason_text(dish: dict, remaining: float | None, hunger: int | None, hour: int, language: str) -> str:
    kcal = dish.get("calories")
    kcal_int = int(round(kcal)) if isinstance(kcal, (int, float)) else None
    slot = _time_slot(hour)

    if language == "ur":
        if remaining is not None and kcal_int is not None:
            if hunger is not None and hunger <= 2:
                return f"ہلکی بھوک کے لیے موزوں ({kcal_int} کیلوریز) اور آپ کے باقی ہدف میں شامل ہے۔"
            if hunger is not None and hunger >= 4:
                return f"زیادہ بھوک کے لیے بھرپور انتخاب ({kcal_int} کیلوریز) جو آپ کے باقی ہدف میں شامل ہے۔"
            return f"آپ کے باقی کیلوری ہدف میں شامل ہے ({kcal_int} کیلوریز) اور الرجی جانچ میں مطابقت نہیں ملی۔"
        return "دستیاب ڈیٹا میں آپ کی الرجی سے مطابقت نہیں ملی۔"

    if remaining is not None and kcal_int is not None:
        if hunger is not None and hunger <= 2:
            return f"Lighter option ({kcal_int} kcal) suited to low hunger and within your remaining budget."
        if hunger is not None and hunger >= 4:
            return f"Heartier option ({kcal_int} kcal) suited to high hunger and within your remaining budget."
        if slot in ("morning", "late"):
            return f"Lighter pick for this time of day ({kcal_int} kcal) within your remaining budget."
        return f"Fits your remaining calorie budget ({kcal_int} kcal) with no allergen match in available data."
    return "No allergen match found in available data for your profile."


def simple_rank_dishes(
    safe_dishes: list[dict],
    *,
    goal: float | None,
    remaining: float | None,
    hour: int,
    hunger: int | None,
    language: str,
) -> list[dict[str, Any]]:
    """Deterministic fallback ordering: calorie fit + optional hunger (1-5) + time of day."""
    eligible: list[dict] = []
    for dish in safe_dishes:
        kcal = dish.get("calories")
        if remaining is not None:
            if remaining <= 0 or not isinstance(kcal, (int, float)) or isinstance(kcal, bool):
                continue
            if float(kcal) > remaining:
                continue
        eligible.append(dish)

    target = _target_calories(remaining, hour, hunger)

    def sort_key(dish: dict) -> tuple[float, str]:
        kcal = dish.get("calories")
        distance = abs(float(kcal) - target) if isinstance(kcal, (int, float)) and not isinstance(kcal, bool) else 9999.0
        return (distance, str(dish.get("id", "")))

    ordered = sorted(eligible, key=sort_key)[:MAX_RECOMMENDATIONS]
    return [
        {
            "dishId": dish["id"],
            "reason": _reason_text(dish, remaining, hunger, hour, language),
        }
        for dish in ordered
    ]


@router.get("/recommendations")
def get_recommendations(
    hunger: int | None = Query(default=None, ge=1, le=5),
    user_id: str = Depends(deps.get_user_id),
    dishes=Depends(deps.get_dish_store),
    profiles=Depends(deps.get_profile_store),
    intake=Depends(deps.get_intake_store),
    rules: dict = Depends(deps.get_rules),
    now: datetime = Depends(deps.get_now),
    ranker: Callable | None = Depends(deps.get_recommendation_ranker),
):
    profile = profiles.get(user_id)
    language = _language(profile)
    if profile is None:
        return {
            "language": language,
            "recommendations": [],
            "message": _NO_PROFILE_MESSAGE[language],
        }

    engine_profile = {"allergens": profile.get("allergens")}
    goal, remaining = _budget(user_id, profile, intake, now)
    hour = now.astimezone(deps.DAY_TZ).hour

    # Step 1: Authoritative Guardian gate. Only live, verified, SAFE dishes may pass.
    safe_dishes: list[dict] = []
    safe_ids: set[str] = set()
    for dish in dishes.all():
        if dish.get("lifecycleState", "live") != "live":
            continue
        verdict = guardian_result(dish, engine_profile, rules, now)["status"]
        if verdict == "SAFE":
            safe_dishes.append(dish)
            safe_ids.add(dish["id"])

    # Step 2: Order safe dishes (simple ordering now; Khansa's ranker can plug in via dependency override).
    active_ranker = ranker or simple_rank_dishes
    raw_picks = active_ranker(
        safe_dishes,
        goal=goal,
        remaining=remaining,
        hour=hour,
        hunger=hunger,
        language=language,
    )

    # Defense-in-depth: never emit any dish ID that did not pass the Guardian SAFE gate.
    items = []
    for pick in raw_picks:
        dish_id = pick.get("dishId")
        if dish_id not in safe_ids:
            continue
        reason = str(pick.get("reason") or "").strip()
        if not reason:
            reason = _reason_text({"id": dish_id}, remaining, hunger, hour, language)
        items.append({"dishId": dish_id, "rank": len(items) + 1, "reason": reason})
        if len(items) >= MAX_RECOMMENDATIONS:
            break

    out: dict[str, Any] = {"language": language, "recommendations": items}
    if not items:
        out["message"] = _NO_MATCH_MESSAGE[language]
    return out
