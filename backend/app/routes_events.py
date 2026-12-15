import logging

from fastapi import APIRouter, Depends, Header, Response
from pydantic import ValidationError

from app import stores
from app.api_schemas import EventIn, FallbackLogIn, StoredOut
from app.auth import get_current_user_id
from app.errors import ApiError

log = logging.getLogger("zaad")

router = APIRouter(tags=["Memory", "Fallback"])


@router.post("/events", response_model=StoredOut, status_code=202)
def record_event(
    body: EventIn,
    user_id: str = Depends(get_current_user_id),
    idempotency_key: str | None = Header(default=None, min_length=8, max_length=100),
):
    """Record a dish interaction event for a live dish."""
    try:
        dish = stores.get_dish(body.dishId)
    except ValidationError as exc:
        log.warning("Skipping unreadable dish record %r on /events: %s", body.dishId, exc)
        raise ApiError(404, "dish_not_found", "Dish not found")
    if dish is None or dish.lifecycle_state != "live":
        raise ApiError(404, "dish_not_found", "Dish not found")

    stored = stores.add_event(
        user_id, body.type, body.dishId, body.occurredAt, idempotency_key
    )
    return StoredOut(stored=stored)


@router.post("/logs/fallback", status_code=204)
def log_fallback(body: FallbackLogIn, user_id: str = Depends(get_current_user_id)):
    """Record a client fallback telemetry event."""
    stores.add_fallback_log(user_id, body.reason, body.endpoint, body.occurredAt)
    return Response(status_code=204)
