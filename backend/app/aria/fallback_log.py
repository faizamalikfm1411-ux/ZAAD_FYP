"""Structured, privacy-safe ARIA fallback logging (FR-FBK-09).

Records only sanitized metadata when ARIA falls back to a rule-based reply:
- reason: allowlisted category code (never raw exception text or arbitrary strings)
- language: "en" | "ur" | None
- inputMode: "text" | "voice" | None
- timestampUtc: ISO-8601 UTC timestamp ending in "Z"

Strictly prohibits storing user messages, user IDs, allergen profiles, dish names,
ingredients, exception messages, LLM prompts, or LLM responses.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Protocol

from app import stores

log = logging.getLogger("zaad.aria.fallback")

ALLOWED_LANGUAGES = frozenset({"en", "ur"})
ALLOWED_INPUT_MODES = frozenset({"text", "voice"})

# Explicit allowlist of sanitized fallback reason codes produced by service.answer(),
# agent.run_agent(), and llm.gemini.classify_http_failure().
ALLOWED_REASONS = frozenset({
    "unavailable",
    "timeout",
    "filtered",
    "error",
    "agent_empty",
    "agent_too_many_tool_calls",
    "agent_max_steps",
    "agent_error",
    "error:http_400",
    "error:http_401",
    "error:http_403",
    "error:http_404",
    "error:http_429",
    "error:http_500",
    "error:http_503",
    "error:http_4xx",
    "error:http_5xx",
    "error:http_error",
    "error:connect_timeout",
    "error:read_timeout",
    "error:timeout",
    "error:connect_error",
    "error:network_error",
    "error:invalid_response",
    "error:empty_reply",
    "error:unavailable",
})

ALLOWED_RECORD_KEYS = frozenset({"reason", "language", "inputMode", "timestampUtc"})


class FallbackLogStore(Protocol):
    """Minimal write-only storage protocol for structured ARIA fallback events."""

    def record(self, entry: dict) -> None: ...


def sanitize_reason(reason: Any) -> str:
    """Map a fallback reason to an allowlisted code. Unknown values collapse to 'error' or 'agent_error'."""
    if not isinstance(reason, str):
        return "error"
    cleaned = reason.strip().lower()
    if cleaned in ALLOWED_REASONS:
        return cleaned
    if cleaned.startswith("agent_"):
        return "agent_error"
    return "error"


def sanitize_language(language: Any) -> str | None:
    if isinstance(language, str):
        cleaned = language.strip().lower()
        if cleaned in ALLOWED_LANGUAGES:
            return cleaned
    return None


def sanitize_input_mode(input_mode: Any) -> str | None:
    if isinstance(input_mode, str):
        cleaned = input_mode.strip().lower()
        if cleaned in ALLOWED_INPUT_MODES:
            return cleaned
    return None


def format_utc_timestamp(now: datetime | None = None) -> str:
    """Format a UTC ISO-8601 timestamp ending in 'Z'."""
    ts = datetime.now(timezone.utc) if now is None else now
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    else:
        ts = ts.astimezone(timezone.utc)
    return ts.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def build_fallback_record(
    reason: Any,
    language: Any = None,
    input_mode: Any = None,
    now: datetime | None = None,
) -> dict:
    """Build a strictly schema-bounded, PII-free fallback log record."""
    return {
        "reason": sanitize_reason(reason),
        "language": sanitize_language(language),
        "inputMode": sanitize_input_mode(input_mode),
        "timestampUtc": format_utc_timestamp(now),
    }


def _sanitize_entry(entry: dict) -> dict:
    """Defense-in-depth sanitizer ensuring only allowed keys and sanitized values are persisted."""
    raw_ts = entry.get("timestampUtc")
    ts_str: str
    if isinstance(raw_ts, str) and raw_ts.endswith("Z"):
        try:
            parsed = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
            ts_str = format_utc_timestamp(parsed)
        except ValueError:
            ts_str = format_utc_timestamp(None)
    else:
        ts_str = format_utc_timestamp(None)
    return {
        "reason": sanitize_reason(entry.get("reason")),
        "language": sanitize_language(entry.get("language")),
        "inputMode": sanitize_input_mode(entry.get("inputMode")),
        "timestampUtc": ts_str,
    }


class InMemoryFallbackLogStore:
    """Deterministic in-memory store for offline unit and HTTP integration tests."""

    def __init__(self) -> None:
        self._entries: list[dict] = []

    def record(self, entry: dict) -> None:
        self._entries.append(_sanitize_entry(entry))

    def entries(self) -> list[dict]:
        return [dict(e) for e in self._entries]


class MongoFallbackLogStore:
    """MongoDB-backed fallback log store using the shared `stores.get_db()` connection."""

    def _coll(self):
        return stores.get_db().aria_fallback_logs

    def record(self, entry: dict) -> None:
        self._coll().insert_one(_sanitize_entry(entry))


def record_fallback_safely(store: FallbackLogStore | None, entry: dict) -> bool:
    """Fail-open write helper: never raises and never recursively triggers fallback logging."""
    if store is None:
        return False
    try:
        store.record(_sanitize_entry(entry))
        return True
    except Exception as exc:
        log.warning("aria fallback log store failed: %s", type(exc).__name__)
        return False
