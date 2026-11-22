"""Calorie budget and "I ate this" logic (S2-KF-12, FR-HLT-01..07). Pure functions, standard library only.

- Viewing or evaluating a dish NEVER changes intake (SRS 4.5.2).
- Intake changes only through confirm_consumed(), and undo_consumed() reverses it.
- confirm/undo are idempotent per confirmation_id, so a retried request cannot double count (S2-FM-12).
- The daily goal is mandatory. No default target is ever applied (UC-05 E1, FR-PROF-02).
- Nutrition data is manual dish data only; no external API (FR-HLT-05).
State is a plain dict, never mutated: every function returns a new one.
"""
from __future__ import annotations

import math
from copy import deepcopy

# Diet flag thresholds. SRS Table 4.7 gives the intent, not the numbers.
# PLACEHOLDERS: need supervisor / nutrition review before the demo.
DIET_THRESHOLDS = {
    "high_calorie_kcal": 700,       # weight_loss
    "high_fat_g": 35,               # weight_loss
    "low_protein_g": 15,            # muscle_gain
    "high_sugar_g": 20,             # diabetic_friendly
    "high_refined_carb_g": 75,      # diabetic_friendly
    "high_sat_fat_g": 10,           # heart_healthy
}
DIET_TYPES = ("weight_loss", "muscle_gain", "maintenance", "diabetic_friendly", "heart_healthy")


class IntakeError(ValueError):
    """Bad input: the caller must fix it. Never silently defaulted."""


def _num(x, allow_zero=True) -> bool:
    return (isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
            and (x >= 0 if allow_zero else x > 0))


def new_session(daily_goal, diet_type) -> dict:
    if not _num(daily_goal, allow_zero=False):
        raise IntakeError("daily_goal is required and must be a positive number (no default is applied)")
    if diet_type not in DIET_TYPES:
        raise IntakeError(f"unknown diet_type: {diet_type!r}")
    return {"dailyGoal": daily_goal, "dietType": diet_type, "consumed": []}


def consumed_total(session: dict) -> float:
    return sum(e["calories"] for e in session["consumed"])


def remaining(session: dict) -> float:
    return session["dailyGoal"] - consumed_total(session)


def _diet_flags(diet_type: str, dish: dict) -> list[str]:
    t, f = DIET_THRESHOLDS, []
    g = lambda k: dish.get(k) if _num(dish.get(k)) else None
    if diet_type == "weight_loss":
        if dish["calories"] >= t["high_calorie_kcal"]: f.append("high_calorie")
        if g("fat") is not None and g("fat") >= t["high_fat_g"]: f.append("high_fat")
    elif diet_type == "muscle_gain":
        if g("protein") is not None and g("protein") < t["low_protein_g"]: f.append("low_protein")
    elif diet_type == "diabetic_friendly":
        if g("sugar") is not None and g("sugar") >= t["high_sugar_g"]: f.append("high_sugar")
        if g("carbs") is not None and g("carbs") >= t["high_refined_carb_g"]: f.append("high_carb")
    elif diet_type == "heart_healthy":
        if g("saturatedFat") is not None and g("saturatedFat") >= t["high_sat_fat_g"]: f.append("high_saturated_fat")
        if any(isinstance(i, str) and "ghee" in i.lower() for i in dish.get("ingredients", []) or []): f.append("heavy_ghee")
    return f


def evaluate_dish_budget(session: dict, dish) -> dict:
    """FR-HLT-03/04/07. Read-only. status: FITS | OVER_BUDGET | UNAVAILABLE (missing calories never means FITS)."""
    rem = remaining(session)
    if not isinstance(dish, dict) or not _num(dish.get("calories")):
        return {"status": "UNAVAILABLE", "reason": "missing_nutrition", "remaining": rem,
                "remainingAfter": None, "flags": []}
    after = rem - dish["calories"]
    return {"status": "OVER_BUDGET" if after < 0 else "FITS", "reason": None, "remaining": rem,
            "remainingAfter": after, "flags": _diet_flags(session["dietType"], dish)}


def confirm_consumed(session: dict, dish, confirmation_id) -> tuple[dict, bool]:
    """FR-HLT-06. Returns (new_session, applied). A repeated confirmation_id changes nothing (applied=False)."""
    if not isinstance(confirmation_id, str) or not confirmation_id.strip():
        raise IntakeError("confirmation_id is required")
    if not isinstance(dish, dict) or not _num(dish.get("calories")) or not isinstance(dish.get("id"), str):
        raise IntakeError("dish needs an id and non-negative calories")
    if any(e["confirmationId"] == confirmation_id for e in session["consumed"]):
        return session, False
    new = deepcopy(session)
    new["consumed"].append({"confirmationId": confirmation_id, "dishId": dish["id"], "calories": dish["calories"]})
    return new, True


def undo_consumed(session: dict, confirmation_id) -> tuple[dict, bool]:
    """Reverse one confirmation. Unknown or already undone id changes nothing (applied=False)."""
    if not any(e["confirmationId"] == confirmation_id for e in session["consumed"]):
        return session, False
    new = deepcopy(session)
    new["consumed"] = [e for e in new["consumed"] if e["confirmationId"] != confirmation_id]
    return new, True
