from fastapi import APIRouter, Depends, Header, Response

from app import stores
from app.api.deps import StoreDishes, get_fingerprint_store
from app.errors import ApiError
from app.memory.service import rebuild_fingerprint
from app.memory.store import MongoEventLog
import logging
from app.api_schemas import EventIn, FallbackLogIn, StoredOut
from app.auth import get_current_user_id

router = APIRouter(tags=["Memory", "Fallback"])


@router.post("/events", response_model=StoredOut, status_code=202)
def record_event(
    body: EventIn,
    user_id: str = Depends(get_current_user_id),
    idempotency_key: str | None = Header(default=None, min_length=8, max_length=100),
):
    if body.occurredAt.utcoffset() is None:
        raise ApiError(422, "timezone_aware", "Include a timezone in occurredAt",
                       [{"field": "occurredAt", "code": "timezone_aware"}])
    dishes = StoreDishes()
    dish = dishes.get(body.dishId)
    if not dish or dish.get("lifecycleState") != "live":
        raise ApiError(404, "dish_not_found", "Dish not found")
    stored = stores.add_event(
        user_id, body.type, body.dishId, body.occurredAt, idempotency_key
    )
    # Replaying an idempotent request also repairs a previously failed projection.
    memory = get_fingerprint_store()
    if memory is not None:
        try:
            rebuild_fingerprint(user_id, MongoEventLog(stores.add_event, stores.list_events),
                                memory, dishes.get)
        except Exception as exc:
            logging.getLogger(__name__).warning("Memory refresh failed: %s", type(exc).__name__)
    return StoredOut(stored=stored)


@router.post("/logs/fallback", status_code=204)
def log_fallback(body: FallbackLogIn, user_id: str = Depends(get_current_user_id)):
    stores.add_fallback_log(user_id, body.reason, body.endpoint, body.occurredAt)
    return Response(status_code=204)