"""POST /aria/message and proposed GET /aria/proactive (plan 6.3, FR-REC-01/05/06).

POST /aria/message always answers 200 with a reply: the rule-based fallback covers LLM failure.
GET /aria/proactive is a proposed, deterministic, zero-LLM endpoint pending FM/HM contract confirmation.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field, StrictInt

from app.aria import service
from app.aria.tools import ToolContext
from app.recommend import parse_query

from . import deps

router = APIRouter()


class AriaRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    inputMode: Literal["text", "voice"]
    language: Literal["en", "ur"]
    hungerLevel: StrictInt | None = Field(default=None, ge=1, le=5)


def _prepare(user_id, dishes, profiles, intake, rules, now, language, memory=None, message="", hunger=None):
    profile = profiles.get(user_id)
    engine_profile = None if profile is None else {"allergens": profile.get("allergens")}
    session_src = None
    if profile is not None:
        day = now.astimezone(deps.DAY_TZ).date().isoformat()
        session_src = {"dailyCalorieGoal": profile.get("dailyCalorieGoal"), "dietType": profile.get("dietType"),
                       "consumed": intake.consumed(user_id, day)}
    all_dishes = dishes.all()
    fingerprint = None
    if memory is not None:
        try:
            fingerprint = memory.get(user_id)
        except Exception:  # taste memory is optional: never block an answer on it
            fingerprint = None
    hour = now.astimezone(deps.DAY_TZ).hour
    query = parse_query(message)
    prepared = service.prepare(all_dishes, engine_profile, session_src, rules, now, language, fingerprint, hour, query, hunger)
    prepared["tool_ctx"] = ToolContext(dishes=all_dishes, engine_profile=engine_profile, session_src=session_src, rules=rules,
                                       now=now, hour=hour, fingerprint=fingerprint, language=language, query=query, hunger=hunger)
    return prepared


@router.post("/aria/message")
async def aria_message(body: AriaRequest,
                       user_id: str = Depends(deps.get_user_id),
                       dishes=Depends(deps.get_dish_store),
                       profiles=Depends(deps.get_profile_store),
                       intake=Depends(deps.get_intake_store),
                       rules: dict = Depends(deps.get_rules),
                       now: datetime = Depends(deps.get_now),
                       provider=Depends(deps.get_llm_provider),
                       memory=Depends(deps.get_fingerprint_store)):
    prepared = await run_in_threadpool(_prepare, user_id, dishes, profiles, intake, rules, now, body.language, memory, body.message, body.hungerLevel)
    return await service.answer(body.message, body.language, prepared, provider)


def _proactive(user_id, dishes, profiles, intake, rules, now, language, memory=None, hunger=None, limit=service.MAX_CARDS):
    if not isinstance(rules, dict) or not rules.get("allergens"):
        raise HTTPException(status_code=503, detail="rules_unavailable")
    profile = profiles.get(user_id)
    engine_profile = None if profile is None else {"allergens": profile.get("allergens")}
    session_src = None
    if profile is not None:
        day = now.astimezone(deps.DAY_TZ).date().isoformat()
        session_src = {
            "dailyCalorieGoal": profile.get("dailyCalorieGoal"),
            "dietType": profile.get("dietType"),
            "consumed": intake.consumed(user_id, day),
        }
    all_dishes = dishes.all()
    fingerprint = None
    if memory is not None:
        try:
            fingerprint = memory.get(user_id)
        except Exception:  # taste memory is optional: never block proactive suggestions on it
            fingerprint = None
    hour = now.astimezone(deps.DAY_TZ).hour
    result = service.proactive_recommend(
        all_dishes, engine_profile, session_src, rules, now, language,
        fingerprint=fingerprint, hour=hour, hunger=hunger, limit=limit,
    )
    # Match POST /aria/message dishCards item shape ({"dishId", "reason"}) for contract consistency
    # and include PR #80 personalized greeting fields when present.
    return {
        "status": result["status"],
        "daypart": result["daypart"],
        "hunger": result["hunger"],
        "greeting": result.get("greeting", ""),
        "greetingMode": result.get("greetingMode", "generic"),
        "message": result["message"],
        "dishCards": [{"dishId": c["dishId"], "reason": c["reason"]} for c in result["dishCards"]],
    }


@router.get("/aria/proactive")
async def aria_proactive(language: Literal["en", "ur"] = Query(default="en"),
                         hungerLevel: int | None = Query(default=None, ge=1, le=5),
                         limit: int = Query(default=service.MAX_CARDS, ge=1, le=service.MAX_CARDS),
                         user_id: str = Depends(deps.get_user_id),
                         dishes=Depends(deps.get_dish_store),
                         profiles=Depends(deps.get_profile_store),
                         intake=Depends(deps.get_intake_store),
                         rules: dict = Depends(deps.get_rules),
                         now: datetime = Depends(deps.get_now),
                         memory=Depends(deps.get_fingerprint_store)):
    """Proposed authenticated proactive recommendation endpoint (FR-REC-01/05/06; pending FM/HM contract approval).

    Deterministic and zero-LLM: Guardian runs first on every dish and only SAFE, complete, in-budget dishes are returned.
    """
    return await run_in_threadpool(
        _proactive, user_id, dishes, profiles, intake, rules, now, language, memory, hungerLevel, limit
    )
