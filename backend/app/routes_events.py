from fastapi import APIRouter, Depends, Header, Response

from app import stores
from app.api_schemas import EventIn, FallbackLogIn, StoredOut
from app.auth import get_current_user_id

router = APIRouter(tags=["Memory", "Fallback"])


@router.post("/events", response_model=StoredOut, status_code=202)
def record_event(
    body: EventIn,
    user_id: str = Depends(get_current_user_id),
    idempotency_key: str | None = Header(default=None, min_length=8, max_length=100),
):
    stored = stores.add_event(
        user_id, body.type, body.dishId, body.occurredAt, idempotency_key
    )
    return StoredOut(stored=stored)


@router.post("/logs/fallback", status_code=204)
def log_fallback(body: FallbackLogIn, user_id: str = Depends(get_current_user_id)):
    stores.add_fallback_log(user_id, body.reason, body.endpoint, body.occurredAt)
    return Response(status_code=204)