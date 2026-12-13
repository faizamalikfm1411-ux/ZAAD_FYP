"""POST /aria/message (plan 6.3). Always answers 200 with a reply: the rule-based fallback covers LLM failure."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from app.aria import service
from app.aria.tools import ToolContext
from app.recommend import parse_query

from . import deps

router = APIRouter()


class AriaRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    inputMode: Literal["text", "voice"]
    language: Literal["en", "ur"]


def _prepare(user_id, dishes, profiles, intake, rules, now, language, memory=None, message=""):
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
    prepared = service.prepare(all_dishes, engine_profile, session_src, rules, now, language, fingerprint, hour, query)
    prepared["tool_ctx"] = ToolContext(dishes=all_dishes, engine_profile=engine_profile, session_src=session_src, rules=rules,
                                       now=now, hour=hour, fingerprint=fingerprint, language=language, query=query)
    return prepared


@router.post("/aria/message")
async def aria_message(body: AriaRequest,
                       background_tasks: BackgroundTasks,
                       user_id: str = Depends(deps.get_user_id),
                       dishes=Depends(deps.get_dish_store),
                       profiles=Depends(deps.get_profile_store),
                       intake=Depends(deps.get_intake_store),
                       rules: dict = Depends(deps.get_rules),
                       now: datetime = Depends(deps.get_now),
                       provider=Depends(deps.get_llm_provider),
                       memory=Depends(deps.get_fingerprint_store),
                       fallback_log=Depends(deps.get_fallback_log_store)):
    prepared = await run_in_threadpool(_prepare, user_id, dishes, profiles, intake, rules, now, body.language, memory, body.message)
    return await service.answer(
        body.message,
        body.language,
        prepared,
        provider,
        fallback_log=fallback_log,
        input_mode=body.inputMode,
        now=now,
        log_scheduler=background_tasks.add_task,
    )
