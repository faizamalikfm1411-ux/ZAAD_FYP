"""Focused unit and real-app HTTP integration tests for FR-FBK-09 structured ARIA fallback logging."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import mongomock
import pytest
from fastapi.testclient import TestClient

from app import auth, db as db_mod, llm, stores
from app.api import deps
from app.aria import service
from app.aria.fallback_log import (
    ALLOWED_RECORD_KEYS,
    InMemoryFallbackLogStore,
    MongoFallbackLogStore,
    build_fallback_record,
    record_fallback_safely,
    sanitize_reason,
)
from app.config import settings
from app.llm.base import ModelTurn, ToolCall
from app.llm.fake import FakeChatProvider
from app.main import app
from app.schemas import Dish, LocalizedText, Nutrition, Profile

NOW_UTC = datetime(2026, 12, 13, 8, 0, tzinfo=timezone.utc)
NOW_PKT = datetime(2026, 12, 13, 13, 0, tzinfo=deps.DAY_TZ)
FRESH = NOW_UTC - timedelta(days=1)
TEST_JWT_SECRET = "test-aria-fallback-logging-secret-at-least-32-bytes"


def _make_dish(
    dish_id: str,
    name_en: str,
    name_ur: str,
    calories: float,
    ingredients: list[str],
    allergen_ids: list[str] | None = None,
) -> Dish:
    return Dish(
        id=dish_id,
        name=LocalizedText(en=name_en, ur=name_ur),
        description=LocalizedText(en=f"{name_en} desc", ur=f"{name_ur} تفصیل"),
        ingredients=ingredients,
        allergen_ids=list(allergen_ids or []),
        trace_flags=[],
        nutrition=Nutrition(
            calories_kcal=calories,
            protein_g=20.0,
            carbs_g=30.0,
            fat_g=10.0,
            sugar_g=4.0,
        ),
        category="Pakistani Food",
        thumbnail_url=f"/img/{dish_id}.png",
        poster_url=f"/img/{dish_id}-poster.png",
        glb_url=f"/models/{dish_id}.glb",
        updated_at=FRESH,
    )


def _seed_env(db) -> None:
    stores.ensure_indexes()
    stores.upsert_dish(_make_dish("safe_tikka", "Chicken Tikka", "چکن تکہ", 420, ["chicken", "lemon", "salt"]))
    stores.upsert_dish(
        _make_dish("danger_biryani", "Dairy Biryani", "چکن بریانی", 650, ["rice", "chicken", "yogurt"], ["dairy"])
    )
    stores.save_profile(
        Profile(
            user_id="user-secret-pii-42",
            allergen_ids=["dairy"],
            calorie_goal=2000,
            diet_type="maintenance",
            language="en",
            profile_complete=True,
            updated_at=FRESH,
        )
    )


@pytest.fixture
def env(monkeypatch):
    db = mongomock.MongoClient().zaad
    monkeypatch.setattr(stores, "get_db", lambda: db)
    monkeypatch.setattr(db_mod, "get_db", lambda: db)
    monkeypatch.setattr(settings, "jwt_secret", TEST_JWT_SECRET)
    monkeypatch.setattr(settings, "mongodb_uri", "")
    monkeypatch.setattr(settings, "llm_provider", "none")
    monkeypatch.setattr(settings, "gemini_api_key", "")
    _seed_env(db)

    prev = dict(app.dependency_overrides)
    app.dependency_overrides.clear()
    app.dependency_overrides[deps.get_now] = lambda: NOW_UTC
    try:
        with TestClient(app) as client:
            yield client, db
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(prev)


def _auth_hdr(user_id: str = "user-secret-pii-42") -> dict[str, str]:
    return {"Authorization": f"Bearer {auth.create_access_token(user_id)}"}


# ---- 1. Sanitization & allowlist unit tests ----

@pytest.mark.parametrize(
    "raw,expected",
    [
        ("unavailable", "unavailable"),
        ("timeout", "timeout"),
        ("filtered", "filtered"),
        ("error:http_429", "error:http_429"),
        ("error:read_timeout", "error:read_timeout"),
        ("agent_max_steps", "agent_max_steps"),
        ("agent_empty", "agent_empty"),
        ("agent_too_many_tool_calls", "agent_too_many_tool_calls"),
        ("agent_weird_secret_detail", "agent_error"),
        ("error:ValueError: secret prompt leaked", "error"),
        ("arbitrary_unknown_code", "error"),
        ("", "error"),
        (None, "error"),
        (12345, "error"),
    ],
)
def test_sanitize_reason_enforces_allowlist(raw, expected):
    assert sanitize_reason(raw) == expected


def test_build_fallback_record_utc_timestamp_and_allowed_keys():
    rec = build_fallback_record("timeout", language="ur", input_mode="voice", now=NOW_PKT)
    assert set(rec.keys()) == ALLOWED_RECORD_KEYS
    assert rec == {
        "reason": "timeout",
        "language": "ur",
        "inputMode": "voice",
        "timestampUtc": "2026-12-13T08:00:00Z",
    }

    rec_bad = build_fallback_record("bad_code", language="fr", input_mode="sms", now=NOW_UTC)
    assert rec_bad["reason"] == "error"
    assert rec_bad["language"] is None
    assert rec_bad["inputMode"] is None
    assert rec_bad["timestampUtc"] == "2026-12-13T08:00:00Z"


def test_mongo_fallback_log_store_persists_sanitized_entry_only(env):
    _client, db = env
    store = MongoFallbackLogStore()
    store.record({
        "reason": "error:RuntimeError: user prompt secret",
        "language": "en",
        "inputMode": "text",
        "timestampUtc": "2026-12-13T08:00:00Z",
        "userId": "user-secret-pii-42",
        "message": "I am allergic to dairy",
        "dishName": "Dairy Biryani",
    })
    docs = list(db.aria_fallback_logs.find({}, {"_id": 0}))
    assert len(docs) == 1
    assert set(docs[0].keys()) == ALLOWED_RECORD_KEYS
    assert docs[0]["reason"] == "error"
    assert "user-secret-pii-42" not in str(docs[0])
    assert "dairy" not in str(docs[0]).lower()
    assert "Biryani" not in str(docs[0])


def test_get_fallback_log_store_optional_dependency(monkeypatch):
    monkeypatch.setattr(settings, "mongodb_uri", "")
    assert deps.get_fallback_log_store() is None
    monkeypatch.setattr(settings, "mongodb_uri", "mongodb://localhost:27017/zaad")
    assert isinstance(deps.get_fallback_log_store(), MongoFallbackLogStore)


# ---- 2. Every applicable fallback path through HTTP POST /aria/message ----

class _SlowChatProvider:
    name = "slow"

    async def chat(self, system, messages, tools):
        await asyncio.sleep(5)
        return ModelTurn(text="too late")


class _ErrorChatProvider:
    name = "err"

    def __init__(self, exc: Exception):
        self._exc = exc

    async def chat(self, system, messages, tools):
        raise self._exc


class _SimpleGenerateProvider:
    name = "simple"

    def __init__(self, outcome):
        self._outcome = outcome

    async def generate(self, system, user):
        if isinstance(self._outcome, Exception):
            raise self._outcome
        return self._outcome


@pytest.mark.parametrize(
    "case_name,provider_factory,expected_reason",
    [
        ("provider_unavailable", lambda: None, "unavailable"),
        ("chat_timeout", lambda: _SlowChatProvider(), "timeout"),
        ("chat_http_429", lambda: _ErrorChatProvider(llm.LLMError("rate limit secret body", code="http_429")), "error:http_429"),
        ("chat_unexpected_exc", lambda: _ErrorChatProvider(RuntimeError("secret stack info")), "error"),
        ("agent_empty", lambda: FakeChatProvider([ModelTurn(text="   ")]), "agent_empty"),
        (
            "agent_max_steps",
            lambda: FakeChatProvider([
                ModelTurn(tool_calls=[ToolCall("get_budget", {})]),
                ModelTurn(tool_calls=[ToolCall("get_budget", {})]),
                ModelTurn(tool_calls=[ToolCall("get_budget", {})]),
            ]),
            "agent_max_steps",
        ),
        (
            "agent_too_many_tool_calls",
            lambda: FakeChatProvider([
                ModelTurn(tool_calls=[ToolCall("get_budget", {}), ToolCall("get_budget", {}), ToolCall("get_budget", {})]),
                ModelTurn(tool_calls=[ToolCall("get_budget", {}), ToolCall("get_budget", {}), ToolCall("get_budget", {})]),
                ModelTurn(tool_calls=[ToolCall("get_budget", {})]),
            ]),
            "agent_too_many_tool_calls",
        ),
        ("filtered_safety_claim", lambda: FakeChatProvider([ModelTurn(text="Chicken Tikka is 100% allergen-free and safe!")]), "filtered"),
        ("filtered_blocked_dish", lambda: FakeChatProvider([ModelTurn(text="You should try Dairy Biryani today.")]), "filtered"),
        ("generate_timeout", lambda: _SimpleGenerateProvider(llm.LLMTimeout("timed out")), "timeout"),
        ("generate_http_503", lambda: _SimpleGenerateProvider(llm.LLMError("bad gateway", code="http_503")), "error:http_503"),
        ("generate_filtered", lambda: _SimpleGenerateProvider("This dish is hypoallergenic!"), "filtered"),
    ],
)
def test_all_fallback_paths_record_exactly_one_sanitized_entry(
    env, monkeypatch, case_name, provider_factory, expected_reason
):
    client, _db = env
    monkeypatch.setattr(service, "ARIA_BUDGET_S", 0.05)
    log_store = InMemoryFallbackLogStore()
    app.dependency_overrides[deps.get_llm_provider] = provider_factory
    app.dependency_overrides[deps.get_fallback_log_store] = lambda: log_store

    secret_msg = "My name is Ali and I have a severe dairy allergy, recommend something"
    r = client.post(
        "/aria/message",
        json={"message": secret_msg, "inputMode": "text", "language": "en"},
        headers=_auth_hdr(),
    )
    assert r.status_code == 200
    body = r.json()
    # Existing ARIA response contract unchanged (no fallback marker, SAFE cards only)
    assert set(body.keys()) == {"reply", "dishCards"}
    assert "fallback" not in body
    assert [c["dishId"] for c in body["dishCards"]] == ["safe_tikka"]

    entries = log_store.entries()
    assert len(entries) == 1, f"{case_name} logged {len(entries)} entries"
    entry = entries[0]
    assert set(entry.keys()) == ALLOWED_RECORD_KEYS
    assert entry == {
        "reason": expected_reason,
        "language": "en",
        "inputMode": "text",
        "timestampUtc": "2026-12-13T08:00:00Z",
    }
    serialized = str(entry).lower()
    for forbidden in ("ali", "dairy", "user-secret-pii-42", "biryani", "tikka", "secret", "rate limit"):
        assert forbidden not in serialized


@pytest.mark.parametrize("language,input_mode", [("en", "text"), ("en", "voice"), ("ur", "text"), ("ur", "voice")])
def test_fallback_logging_preserves_en_ur_language_and_input_mode(env, language, input_mode):
    client, _db = env
    log_store = InMemoryFallbackLogStore()
    app.dependency_overrides[deps.get_llm_provider] = lambda: None
    app.dependency_overrides[deps.get_fallback_log_store] = lambda: log_store

    r = client.post(
        "/aria/message",
        json={"message": "کھانا تجویز کریں" if language == "ur" else "Suggest food", "inputMode": input_mode, "language": language},
        headers=_auth_hdr(),
    )
    assert r.status_code == 200
    assert log_store.entries() == [{
        "reason": "unavailable",
        "language": language,
        "inputMode": input_mode,
        "timestampUtc": "2026-12-13T08:00:00Z",
    }]


# ---- 3. Non-fallback paths do not log fallback records ----

def test_successful_llm_reply_and_blocked_dish_refusal_do_not_log_fallback(env):
    client, _db = env
    log_store = InMemoryFallbackLogStore()
    app.dependency_overrides[deps.get_llm_provider] = lambda: FakeChatProvider([ModelTurn(text="Try Chicken Tikka.")])
    app.dependency_overrides[deps.get_fallback_log_store] = lambda: log_store

    r_ok = client.post(
        "/aria/message",
        json={"message": "What should I eat?", "inputMode": "text", "language": "en"},
        headers=_auth_hdr(),
    )
    assert r_ok.status_code == 200
    assert log_store.entries() == []

    # Blocked-dish fixed refusal is deterministic Guardian safety behavior, not an LLM fallback
    r_blocked = client.post(
        "/aria/message",
        json={"message": "Can I eat Dairy Biryani?", "inputMode": "text", "language": "en"},
        headers=_auth_hdr(),
    )
    assert r_blocked.status_code == 200
    assert "can't recommend Dairy Biryani" in r_blocked.json()["reply"]
    assert log_store.entries() == []


# ---- 4. Missing store & broken store fail-open resilience ----

def test_missing_fallback_log_store_does_not_break_aria(env):
    client, _db = env
    app.dependency_overrides[deps.get_llm_provider] = lambda: None
    app.dependency_overrides[deps.get_fallback_log_store] = lambda: None

    r = client.post(
        "/aria/message",
        json={"message": "Suggest dinner", "inputMode": "text", "language": "en"},
        headers=_auth_hdr(),
    )
    assert r.status_code == 200
    assert set(r.json().keys()) == {"reply", "dishCards"}
    assert [c["dishId"] for c in r.json()["dishCards"]] == ["safe_tikka"]


def test_broken_fallback_log_store_fails_open_without_recursion(env):
    client, _db = env
    attempts = {"count": 0}

    class BrokenLogStore:
        def record(self, entry: dict) -> None:
            attempts["count"] += 1
            raise RuntimeError("mongo write failure with sensitive detail")

    app.dependency_overrides[deps.get_llm_provider] = lambda: None
    app.dependency_overrides[deps.get_fallback_log_store] = lambda: BrokenLogStore()

    r = client.post(
        "/aria/message",
        json={"message": "Suggest dinner", "inputMode": "text", "language": "en"},
        headers=_auth_hdr(),
    )
    assert r.status_code == 200
    assert attempts["count"] == 1  # tried once, never recursed
    assert [c["dishId"] for c in r.json()["dishCards"]] == ["safe_tikka"]


def test_record_fallback_safely_handles_none_and_exceptions():
    entry = build_fallback_record("timeout", "en", "text", NOW_UTC)
    assert record_fallback_safely(None, entry) is False

    class BoomStore:
        def record(self, e):
            raise OSError("disk full")

    assert record_fallback_safely(BoomStore(), entry) is False
