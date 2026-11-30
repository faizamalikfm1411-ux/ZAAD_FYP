"""Record events and keep the fingerprint current (FR-MEM-01 to 06).

The event log store is Faiza's module (POST /events, plan 6.3: Faiza stores, Khansa uses). This service takes any
EventLog with append and all, so it works with her store or the in-memory one below."""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any, Protocol

from .fingerprint import EVENT_TYPES, derive_fingerprint, empty_fingerprint
from .store import FingerprintStore


class EventLog(Protocol):
    def append(self, user_id: str, event: dict) -> bool: ...  # False if the same idempotency key was already stored
    def all(self, user_id: str) -> list[dict]: ...


class InMemoryEventLog:
    def __init__(self):
        self._events: dict[str, list[dict]] = {}
        self._keys: dict[str, set[str]] = {}

    def append(self, user_id, event):
        key = event.get("idempotencyKey")
        if key is not None:
            if key in self._keys.setdefault(user_id, set()):
                return False
            self._keys[user_id].add(key)
        self._events.setdefault(user_id, []).append(dict(event))
        return True

    def all(self, user_id):
        return [dict(e) for e in self._events.get(user_id, [])]


class EventError(ValueError):
    pass


def validate_event(event: Any) -> dict:
    if not isinstance(event, dict):
        raise EventError("event must be an object")
    if event.get("type") not in EVENT_TYPES:
        raise EventError("unknown event type")
    if not isinstance(event.get("dishId"), str) or not event["dishId"].strip():
        raise EventError("dishId is required")
    at = event.get("occurredAt")
    try:
        datetime.fromisoformat(str(at).replace("Z", "+00:00"))
    except ValueError:
        raise EventError("occurredAt must be an ISO-8601 date-time") from None
    return {"type": event["type"], "dishId": event["dishId"], "occurredAt": at,
            **({"idempotencyKey": event["idempotencyKey"]} if event.get("idempotencyKey") else {})}


def record_event(user_id: str, event: Any, log: EventLog, store: FingerprintStore,
                 get_dish: Callable[[str], dict | None]) -> bool:
    """Append the event, then rebuild and save the fingerprint from the whole log. False for a repeated key."""
    ev = validate_event(event)
    if get_dish(ev["dishId"]) is None:
        raise EventError("unknown dish")
    if not log.append(user_id, ev):
        return False
    store.put(user_id, derive_fingerprint(log.all(user_id), get_dish))
    return True


def get_fingerprint(user_id: str, store: FingerprintStore) -> dict:
    """For Smart Recommendation and the ARIA greeting (FR-MEM-06). A customer with no history gets an empty one."""
    return store.get(user_id) or empty_fingerprint()
