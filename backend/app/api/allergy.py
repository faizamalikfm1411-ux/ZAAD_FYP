"""POST /allergy/check: authoritative Allergy Guardian verdict (plan 6.3, S2-KF-10). No LLM (FR-ALG-08)."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.guardian import evaluate_dish
from app.guardian.engine import _norm, _result

from . import deps

router = APIRouter()


class AllergyCheckRequest(BaseModel):
    dishId: str = Field(min_length=1)


def _ingredient_risks(dish: dict, matches: list[dict]) -> list[dict]:
    out = []
    combined = list(dish.get("ingredients") or []) + list(dish.get("ingredientsUr") or [])
    for raw in combined:
        key = _norm(raw) if isinstance(raw, str) else ""
        ids = sorted({m["allergenId"] for m in matches if key and m["ingredient"] == key})
        out.append({"ingredient": raw, "risk": "DANGER" if ids else "SAFE", "allergenIds": ids})
    return out


@router.post("/allergy/check")
def allergy_check(body: AllergyCheckRequest,
                  user_id: str = Depends(deps.get_user_id),
                  dishes=Depends(deps.get_dish_store),
                  profiles=Depends(deps.get_profile_store),
                  rules: dict = Depends(deps.get_rules),
                  now: datetime = Depends(deps.get_now)):
    dish = dishes.get(body.dishId)
    if dish is None:
        raise HTTPException(status_code=404, detail="dish_not_found")
    profile = profiles.get(user_id)
    engine_profile = None if profile is None else {"allergens": profile.get("allergens")}
    traces = list(dish.get("traces", []))
    # Dish data carries flat trace flags (e.g. "shared_fryer"). SRS FR-ALG-05 does not say which allergen,
    # so a known flag applies to every allergen the customer declared (conservative; register #37),
    # while an unknown flag fails closed to UNAVAILABLE in evaluate_dish.
    known = {a["id"] for a in rules["allergens"]}
    known_flags = set(rules["traceFlags"])
    for flag in dish.get("traceFlags", []):
        if flag not in known_flags:
            traces.append({"allergenId": "", "flag": flag})
        else:
            traces += [
                {"allergenId": a, "flag": flag}
                for a in (engine_profile or {}).get("allergens") or []
                if a in known
            ]
    engine_dish = {"ingredients": dish.get("ingredients"), "allergens": dish.get("allergens", []),
                   "traces": traces, "dataStatus": deps.data_status(dish, now)}
    result = evaluate_dish(engine_dish, engine_profile, rules)

    ur_ingredients = dish.get("ingredientsUr")
    if ur_ingredients is not None:
        reasons = set(result["reasons"])
        matches = list(result["matches"])
        seen = {(m["allergenId"], m["term"], m["ingredient"]) for m in matches}
        if not isinstance(ur_ingredients, list):
            reasons.add("invalid_dish_data")
        else:
            valid_ur = []
            for item in ur_ingredients:
                if isinstance(item, str) and _norm(item):
                    valid_ur.append(item)
                else:
                    reasons.add("invalid_dish_data")
            if valid_ur:
                ur_result = evaluate_dish(
                    {"ingredients": valid_ur, "allergens": [], "traces": [], "dataStatus": engine_dish["dataStatus"]},
                    engine_profile,
                    rules,
                )
                reasons.update(ur_result["reasons"])
                for m in ur_result["matches"]:
                    key = (m["allergenId"], m["term"], m["ingredient"])
                    if key not in seen:
                        seen.add(key)
                        matches.append(m)
        if matches:
            result = _result(rules, "DANGER", "confirmed_match", matches, result["traces"], reasons)
        elif reasons:
            result = _result(rules, "UNAVAILABLE", "data_missing_stale_or_unverified", [], result["traces"], reasons)
        elif result["traces"]:
            result = _result(rules, "CAUTION", "trace_or_cross_contact_flag", [], result["traces"], reasons)
        else:
            result = _result(rules, "SAFE", "no_match_no_trace", [], [], reasons)

    return {"dishId": body.dishId, **result, "ingredients": _ingredient_risks(dish, result["matches"])}
