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
    """Build per-ingredient risk entries, syncing parallel EN/UR pairs without crashing on malformed inputs."""
    raw_en = dish.get("ingredients")
    raw_ur = dish.get("ingredientsUr")
    en_list = raw_en if isinstance(raw_en, list) else []
    ur_list = raw_ur if isinstance(raw_ur, list) else []

    def _ids_for(raw: object) -> list[str]:
        if not isinstance(raw, str):
            return []
        key = _norm(raw)
        if not key:
            return []
        return sorted({m["allergenId"] for m in matches if m["ingredient"] == key})

    en_ids = [_ids_for(item) for item in en_list]
    ur_ids = [_ids_for(item) for item in ur_list]
    parallel = len(en_list) == len(ur_list) and len(en_list) > 0

    out = []
    for idx, raw in enumerate(en_list):
        if not isinstance(raw, str) or not _norm(raw):
            continue
        ids = sorted(set(en_ids[idx]) | set(ur_ids[idx])) if parallel else en_ids[idx]
        out.append({"ingredient": raw, "risk": "DANGER" if ids else "SAFE", "allergenIds": ids})
    for idx, raw in enumerate(ur_list):
        if not isinstance(raw, str) or not _norm(raw):
            continue
        ids = sorted(set(en_ids[idx]) | set(ur_ids[idx])) if parallel else ur_ids[idx]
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
    raw_traces = dish.get("traces", [])
    traces = list(raw_traces) if isinstance(raw_traces, list) else []
    # Dish data carries flat trace flags (e.g. "shared_fryer"). SRS FR-ALG-05 does not say which allergen,
    # so a known flag applies to every allergen the customer declared (conservative; register #37),
    # while an unknown flag fails closed to UNAVAILABLE in evaluate_dish.
    known = {a["id"] for a in rules["allergens"]}
    known_flags = set(rules["traceFlags"])
    raw_trace_flags = dish.get("traceFlags", [])
    trace_flags = raw_trace_flags if isinstance(raw_trace_flags, list) else []
    for flag in trace_flags:
        if not isinstance(flag, str) or flag not in known_flags:
            traces.append({"allergenId": "", "flag": flag if isinstance(flag, str) else ""})
        else:
            traces += [
                {"allergenId": a, "flag": flag}
                for a in (engine_profile or {}).get("allergens") or []
                if a in known
            ]
    engine_dish = {"ingredients": dish.get("ingredients"), "allergens": dish.get("allergens", []),
                   "traces": traces, "dataStatus": deps.data_status(dish, now)}
    result = evaluate_dish(engine_dish, engine_profile, rules)

    raw_en = dish.get("ingredients")
    ur_ingredients = dish.get("ingredientsUr")
    reasons = set(result["reasons"])
    if not isinstance(raw_traces, list) or not isinstance(raw_trace_flags, list):
        reasons.add("invalid_dish_data")
    matches = list(result["matches"])
    seen = {(m["allergenId"], m["term"], m["ingredient"]) for m in matches}
    if raw_en is not None and not isinstance(raw_en, list):
        reasons.add("invalid_dish_data")
    if ur_ingredients is None or (isinstance(ur_ingredients, list) and len(ur_ingredients) == 0):
        reasons.add("missing_ingredients")
    elif not isinstance(ur_ingredients, list):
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
