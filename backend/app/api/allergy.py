"""POST /allergy/check: authoritative Allergy Guardian verdict (plan 6.3, S2-KF-10). No LLM (FR-ALG-08)."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.guardian import evaluate_dish
from app.guardian.engine import _norm

from . import deps

router = APIRouter()


class AllergyCheckRequest(BaseModel):
    dishId: str = Field(min_length=1)


def _ingredient_risks(dish: dict, matches: list[dict]) -> list[dict]:
    out = []
    translations = dish.get("ingredientsUr") or []
    for index, raw in enumerate(dish.get("ingredients") or []):
        names = [raw, *translations[index:index + 1]]
        keys = {_norm(name) for name in names if isinstance(name, str) and name.strip()}
        ids = sorted({m["allergenId"] for m in matches if m["ingredient"] in keys})
        out.append({"ingredient": raw, "risk": "DANGER" if ids else "SAFE", "allergenIds": ids})
    return out


def guardian_result(dish: dict, engine_profile: dict | None, rules: dict, now: datetime) -> dict:
    """Authoritative Guardian verdict for one dish and profile. Shared by /allergy/check and ARIA."""
    traces = list(dish.get("traces", []))
    # Dish data carries flat trace flags (e.g. "shared_fryer"). SRS FR-ALG-05 does not say which allergen,
    # so a known flag applies to every allergen the customer declared (conservative; register #37),
    # while an unknown flag fails closed to UNAVAILABLE in evaluate_dish.
    known = {a["id"] for a in rules["allergens"]}
    known_flags = set(rules.get("traceFlags", []))
    for flag in dish.get("traceFlags", []):
        if known_flags and flag not in known_flags:
            traces.append({"allergenId": "", "flag": flag})
        else:
            traces += [
                {"allergenId": a, "flag": flag}
                for a in (engine_profile or {}).get("allergens") or []
                if a in known
            ]
    ingredients = dish.get("ingredients")
    translations = dish.get("ingredientsUr")
    if translations:
        if not isinstance(ingredients, list) or not isinstance(translations, list) or len(ingredients) != len(translations):
            ingredients = []
        else:
            ingredients = [*ingredients, *translations]
    engine_dish = {"ingredients": ingredients, "allergens": dish.get("allergens", []),
                   "traces": traces, "dataStatus": deps.data_status(dish, now)}
    return evaluate_dish(engine_dish, engine_profile, rules)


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
    result = guardian_result(dish, engine_profile, rules, now)
    return {"dishId": body.dishId, **result, "ingredients": _ingredient_risks(dish, result["matches"])}
