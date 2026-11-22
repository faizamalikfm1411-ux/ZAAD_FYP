"""POST /allergy/check: authoritative Allergy Guardian verdict (plan 6.3, S2-KF-10). No LLM (FR-ALG-08)."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.guardian import evaluate_dish

from . import deps

router = APIRouter()


class AllergyCheckRequest(BaseModel):
    dishId: str = Field(min_length=1)


def _ingredient_risks(dish: dict, matches: list[dict]) -> list[dict]:
    out = []
    for raw in dish.get("ingredients") or []:
        key = " ".join(str(raw).strip().lower().split())
        ids = sorted({m["allergenId"] for m in matches if m["ingredient"] == key})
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
    engine_dish = {"ingredients": dish.get("ingredients"), "allergens": dish.get("allergens", []),
                   "traces": dish.get("traces", []), "dataStatus": deps.data_status(dish, now)}
    result = evaluate_dish(engine_dish, engine_profile, rules)
    return {"dishId": body.dishId, **result, "ingredients": _ingredient_risks(dish, result["matches"])}
