"""POST /intake/evaluate, POST /intake/confirm, POST /intake/undo, GET /intake/today (plan 6.3, S2-KF-12).

Viewing or evaluating never changes intake. Only confirm does, once per idempotencyKey (FR-HLT-06).
A missing daily calorie goal is an error (409); no default is ever applied (UC-05 E1).
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.health import IntakeError, confirm_consumed, evaluate_dish_budget, new_session, undo_consumed
from app.health.calorie import consumed_total, remaining

from . import deps

router = APIRouter()


class DishRef(BaseModel):
    dishId: str = Field(min_length=1)


class ConfirmRequest(DishRef):
    idempotencyKey: str = Field(min_length=1)


class UndoRequest(BaseModel):
    idempotencyKey: str = Field(min_length=1)


def _session(user_id, profiles, store, now):
    profile = profiles.get(user_id)
    goal = None if profile is None else profile.get("dailyCalorieGoal")
    try:
        session = new_session(goal, None if profile is None else profile.get("dietType"))
    except IntakeError:
        raise HTTPException(status_code=409, detail="profile_incomplete")
    day = now.astimezone(deps.DAY_TZ).date().isoformat()
    session["consumed"] = store.consumed(user_id, day)
    return session, day


def _summary(session: dict) -> dict:
    return {"dailyGoal": session["dailyGoal"], "dietType": session["dietType"],
            "consumedTotal": consumed_total(session), "remaining": remaining(session),
            "entries": session["consumed"]}


def _dish(dishes, dish_id):
    dish = dishes.get(dish_id)
    if dish is None:
        raise HTTPException(status_code=404, detail="dish_not_found")
    return dish


@router.post("/intake/evaluate")
def intake_evaluate(body: DishRef, user_id: str = Depends(deps.get_user_id), dishes=Depends(deps.get_dish_store),
                    profiles=Depends(deps.get_profile_store), store=Depends(deps.get_intake_store),
                    now: datetime = Depends(deps.get_now)):
    session, _ = _session(user_id, profiles, store, now)
    return {"dishId": body.dishId, **evaluate_dish_budget(session, _dish(dishes, body.dishId)),
            "consumedTotal": consumed_total(session)}


@router.post("/intake/confirm")
def intake_confirm(body: ConfirmRequest, user_id: str = Depends(deps.get_user_id), dishes=Depends(deps.get_dish_store),
                   profiles=Depends(deps.get_profile_store), store=Depends(deps.get_intake_store),
                   now: datetime = Depends(deps.get_now)):
    session, day = _session(user_id, profiles, store, now)
    try:
        new, applied = confirm_consumed(session, _dish(dishes, body.dishId), body.idempotencyKey)
    except IntakeError as e:
        raise HTTPException(status_code=422, detail=str(e))
    if applied:
        applied = store.add(user_id, day, new["consumed"][-1])  # atomic; False if a concurrent request won
        new, _ = _session(user_id, profiles, store, now)
    return {"applied": applied, **_summary(new)}


@router.post("/intake/undo")
def intake_undo(body: UndoRequest, user_id: str = Depends(deps.get_user_id),
                profiles=Depends(deps.get_profile_store), store=Depends(deps.get_intake_store),
                now: datetime = Depends(deps.get_now)):
    session, day = _session(user_id, profiles, store, now)
    new, applied = undo_consumed(session, body.idempotencyKey)
    if applied:
        applied = store.remove(user_id, day, body.idempotencyKey)
        new, _ = _session(user_id, profiles, store, now)
    return {"applied": applied, **_summary(new)}


@router.get("/intake/today")
def intake_today(user_id: str = Depends(deps.get_user_id), profiles=Depends(deps.get_profile_store),
                 store=Depends(deps.get_intake_store), now: datetime = Depends(deps.get_now)):
    session, _ = _session(user_id, profiles, store, now)
    return _summary(session)
