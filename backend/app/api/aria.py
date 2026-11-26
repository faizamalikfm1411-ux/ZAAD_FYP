"""POST /aria/message (plan 6.3). Always answers 200 with a reply: the rule-based fallback covers LLM failure."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from app.aria import service

from . import deps

router = APIRouter()


class AriaRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    inputMode: Literal["text", "voice"]
    language: Literal["en", "ur"]


def _prepare(user_id, dishes, profiles, intake, rules, now, language):
    profile = profiles.get(user_id)
    engine_profile = None if profile is None else {"allergens": profile.get("allergens")}
    session_src = None
    if profile is not None:
        day = now.astimezone(deps.DAY_TZ).date().isoformat()
        session_src = {"dailyCalorieGoal": profile.get("dailyCalorieGoal"), "dietType": profile.get("dietType"),
                       "consumed": intake.consumed(user_id, day)}
    return service.prepare(dishes.all(), engine_profile, session_src, rules, now, language)


@router.post("/aria/message")
async def aria_message(body: AriaRequest,
                       user_id: str = Depends(deps.get_user_id),
                       dishes=Depends(deps.get_dish_store),
                       profiles=Depends(deps.get_profile_store),
                       intake=Depends(deps.get_intake_store),
                       rules: dict = Depends(deps.get_rules),
                       now: datetime = Depends(deps.get_now),
                       provider=Depends(deps.get_llm_provider)):
    prepared = await run_in_threadpool(_prepare, user_id, dishes, profiles, intake, rules, now, body.language)
    return await service.answer(body.message, body.language, prepared, provider)
