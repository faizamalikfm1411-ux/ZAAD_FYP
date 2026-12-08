"""Offline unit tests for S4-FM-28 five-user load check (NFR-PERF-08).

Uses httpx.MockTransport exclusively — never contacts Render or Atlas.
"""
from __future__ import annotations

import json
import threading

import httpx
import pytest

from scripts.load_check import (
    LoadConfig,
    Step,
    build_steps,
    config_from_env,
    main,
    run_load_check,
)


def make_transport(fail_path: str | None = None):
    lock = threading.Lock()
    counts: dict[str, int] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        key = f"{request.method} {request.url.path}"
        with lock:
            counts[key] = counts.get(key, 0) + 1
        if request.url.path == "/auth/login":
            return httpx.Response(200, json={"token": "fake-jwt", "profileComplete": True})
        if fail_path and request.url.path == fail_path:
            return httpx.Response(500, json={"code": "error"})
        if request.url.path == "/health":
            return httpx.Response(200, json={"status": "ok"})
        if request.headers.get("Authorization") != "Bearer fake-jwt":
            return httpx.Response(401, json={"code": "unauthorized"})
        if request.url.path == "/allergy/check":
            body = json.loads(request.content.decode("utf-8"))
            assert body == {"dishId": "chicken-biryani"}
            return httpx.Response(200, json={"status": "SAFE"})
        if request.url.path == "/aria/message":
            body = json.loads(request.content.decode("utf-8"))
            assert body["inputMode"] == "text" and body["language"] == "ur"
            return httpx.Response(200, json={"reply": "ok", "dishCards": []})
        return httpx.Response(200, json={"ok": True})

    return httpx.MockTransport(handler), counts


def test_default_steps_match_s2_baseline_and_optional_steps_extend_for_nfr_perf_08():
    default = build_steps()
    assert [s.path for s in default] == ["/health", "/menu", "/profile"]

    extended = build_steps(
        dish_id="chicken-biryani",
        aria_message="something light",
        language="ur",
        include_recommendations=True,
        include_intake=True,
    )
    assert [s.name for s in extended] == [
        "/health",
        "/menu",
        "/profile",
        "POST /allergy/check",
        "GET /intake/today",
        "GET /recommendations",
        "POST /aria/message",
    ]
    assert extended[-1].budget_s == 3.0


def test_five_concurrent_users_complete_all_extended_steps_with_zero_errors():
    transport, counts = make_transport()
    cfg = LoadConfig(
        base_url="http://mock.local",
        email="tester@example.com",
        password="test-password",
        users=5,
        rounds=4,
        steps=build_steps(
            dish_id="chicken-biryani",
            aria_message="ہلکی ڈش",
            language="ur",
            include_recommendations=True,
            include_intake=True,
        ),
    )
    summary = run_load_check(cfg, client_factory=lambda: httpx.Client(transport=transport))
    assert summary["passed"] is True
    assert summary["errors"] == 0
    assert summary["users"] == 5
    assert summary["login"]["n"] == 5
    assert counts["GET /health"] == 1 + 20  # 1 warm-up + 5 users * 4 rounds
    assert counts["POST /allergy/check"] == 20
    assert counts["POST /aria/message"] == 20
    assert counts["GET /recommendations"] == 20
    assert counts["GET /intake/today"] == 20


def test_http_errors_mark_load_check_failed():
    transport, _ = make_transport(fail_path="/menu")
    cfg = LoadConfig(
        base_url="http://mock.local",
        email="tester@example.com",
        password="test-password",
        users=3,
        rounds=2,
        steps=build_steps(),
        skip_warmup=True,
    )
    summary = run_load_check(cfg, client_factory=lambda: httpx.Client(transport=transport))
    assert summary["passed"] is False
    assert summary["errors"] == 6


def test_budget_violation_marks_run_failed():
    transport, _ = make_transport()
    cfg = LoadConfig(
        base_url="http://mock.local",
        email="tester@example.com",
        password="test-password",
        users=2,
        rounds=1,
        steps=(Step("POST /aria/message", "POST", "/aria/message", {"message": "hi", "inputMode": "text", "language": "ur"}, budget_s=0.0),),
        skip_warmup=True,
    )
    summary = run_load_check(cfg, client_factory=lambda: httpx.Client(transport=transport))
    assert summary["passed"] is False
    assert summary["budget_violations"]


def test_missing_env_returns_exit_code_2(capsys):
    assert main({}) == 2
    assert "Set API_BASE" in capsys.readouterr().out


def test_config_from_env_parses_options():
    cfg = config_from_env(
        {
            "API_BASE": "https://example.invalid/",
            "LOAD_EMAIL": "a@example.com",
            "LOAD_PASSWORD": "password123",
            "LOAD_USERS": "5",
            "LOAD_ROUNDS": "10",
            "LOAD_DISH_ID": "chicken-biryani",
            "LOAD_INCLUDE_RECOMMENDATIONS": "1",
            "LOAD_SKIP_WARMUP": "1",
        }
    )
    assert cfg.base_url == "https://example.invalid"
    assert cfg.users == 5 and cfg.rounds == 10 and cfg.skip_warmup is True
    assert "POST /allergy/check" in [s.name for s in cfg.steps]
    assert "GET /recommendations" in [s.name for s in cfg.steps]
