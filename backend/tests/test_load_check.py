"""Offline unit tests for S4-FM-28 five-user load check & S4-FM-26 baseline (NFR-PERF-08).

Uses httpx.MockTransport exclusively — never contacts Render or Atlas.
"""
from __future__ import annotations

import json
import tempfile
import threading
from pathlib import Path

import httpx
import pytest

from scripts.load_check import (
    MAX_USERS,
    LoadConfig,
    Step,
    build_steps,
    config_from_env,
    default_report_path,
    format_results_sheet,
    main,
    run_load_check,
    validate_staging_url,
)


def make_transport(fail_path: str | None = None):
    lock = threading.Lock()
    counts: dict[str, int] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        key = f"{request.method} {request.url.path}"
        with lock:
            counts[key] = counts.get(key, 0) + 1
        if request.url.path == "/auth/login":
            return httpx.Response(200, json={"token": "secret-jwt-should-never-print", "profileComplete": True})
        if fail_path and request.url.path == fail_path:
            return httpx.Response(500, json={"code": "error"})
        if request.url.path == "/health":
            return httpx.Response(200, json={"status": "ok"})
        if request.url.path == "/models/biryani.glb":
            assert "authorization" not in {k.lower() for k in request.headers.keys()}
            return httpx.Response(200, content=b"glb-bytes")
        if request.headers.get("Authorization") != "Bearer secret-jwt-should-never-print":
            return httpx.Response(401, json={"detail": "Not authenticated"})
        if request.url.path == "/allergy/check":
            body = json.loads(request.content.decode("utf-8"))
            assert body == {"dishId": "test-slice-yogurt-curry"}
            return httpx.Response(200, json={"status": "SAFE"})
        if request.url.path == "/aria/message":
            body = json.loads(request.content.decode("utf-8"))
            assert body["inputMode"] == "text" and body["language"] == "ur"
            return httpx.Response(200, json={"reply": "ok", "dishCards": []})
        return httpx.Response(200, json={"ok": True})

    return httpx.MockTransport(handler), counts


def test_validate_staging_url_requires_allowlisted_https_without_credentials():
    assert validate_staging_url("https://zaad-api.onrender.com/") == "https://zaad-api.onrender.com"
    for bad in (
        "",
        "http://zaad-api.onrender.com",
        "http://localhost:8000",
        "https://localhost:8000",
        "https://127.0.0.1:8000",
        "zaad-api.onrender.com",
        "https://prod.example.com",
        "https://zaad-api.onrender.com.evil.com",
        "https://evil-zaad-api.onrender.com",
        "https://user:pass@zaad-api.onrender.com",
        "https://token@zaad-api.onrender.com",
        "https://zaad-api.onrender.com:8443",
        "https://zaad-api.onrender.com:443",
        "https://zaad-api.onrender.com/api",
        "https://zaad-api.onrender.com/v1/",
        "https://zaad-api.onrender.com?x=1",
        "https://zaad-api.onrender.com#frag",
    ):
        with pytest.raises(ValueError):
            validate_staging_url(bad)


def test_default_steps_cover_canonical_routes_and_optional_budgets():
    default = build_steps()
    assert [s.path for s in default] == ["/health", "/menu", "/profile"]
    menu_step = next(s for s in default if s.path == "/menu")
    assert menu_step.budget_s == 3.0

    extended = build_steps(
        dish_id="test-slice-yogurt-curry",
        model_url="https://cdn.example.invalid/models/biryani.glb",
        aria_message="something light",
        language="ur",
        include_intake=True,
    )
    assert [s.name for s in extended] == [
        "/health",
        "/menu",
        "/profile",
        "GET /dishes/{dish_id}",
        "POST /allergy/check",
        "GET /intake/today",
        "GET model",
        "POST /aria/message",
    ]
    assert extended[3].path == "/dishes/test-slice-yogurt-curry"
    assert extended[3].budget_s == 3.0
    assert extended[6].budget_s == 2.0
    assert extended[7].budget_s == 3.0


def test_five_concurrent_users_complete_all_extended_steps_with_zero_errors_and_no_leaked_tokens(tmp_path):
    transport, counts = make_transport()
    report_file = tmp_path / "perf-sheet.md"
    cfg = LoadConfig(
        base_url="https://zaad-api.onrender.com",
        email="tester@example.invalid",
        password="test-password",
        users=5,
        rounds=4,
        steps=build_steps(
            dish_id="test-slice-yogurt-curry",
            model_url="https://cdn.example.invalid/models/biryani.glb",
            aria_message="ہلکی ڈش",
            language="ur",
            include_intake=True,
        ),
        build_version="abc1234",
        dataset="synthetic-staging-test",
        report_path=report_file,
    )
    summary = run_load_check(cfg, client_factory=lambda: httpx.Client(transport=transport))
    assert summary["passed"] is True
    assert summary["errors"] == 0
    assert summary["users"] == 5
    assert summary["login"]["n"] == 5
    assert counts["GET /health"] == 1 + 20
    assert counts["GET /dishes/test-slice-yogurt-curry"] == 20
    assert counts["POST /allergy/check"] == 20
    assert counts["GET /intake/today"] == 20
    assert counts["GET /models/biryani.glb"] == 20
    assert counts["POST /aria/message"] == 20

    sheet = format_results_sheet(summary)
    assert "abc1234" in sheet
    assert "synthetic-staging-test" in sheet
    assert "3.0 s" in sheet
    assert "2.0 s" in sheet
    assert "secret-jwt-should-never-print" not in sheet


def test_concurrency_capped_at_five_users():
    assert MAX_USERS == 5
    cfg = LoadConfig(
        base_url="https://zaad-api.onrender.com",
        email="tester@example.invalid",
        password="test-password",
        users=6,
        rounds=1,
        steps=build_steps(),
        skip_warmup=True,
    )
    with pytest.raises(ValueError, match="between 1 and 5"):
        run_load_check(cfg)


def test_http_errors_mark_load_check_failed():
    transport, _ = make_transport(fail_path="/menu")
    cfg = LoadConfig(
        base_url="https://zaad-api.onrender.com",
        email="tester@example.invalid",
        password="test-password",
        users=3,
        rounds=2,
        steps=build_steps(),
        skip_warmup=True,
    )
    summary = run_load_check(cfg, client_factory=lambda: httpx.Client(transport=transport))
    assert summary["passed"] is False
    assert summary["errors"] == 6


def test_redirect_to_unapproved_api_host_is_rejected():
    def redirect_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/auth/login":
            return httpx.Response(200, json={"token": "secret-jwt", "profileComplete": True})
        if request.url.path == "/menu":
            return httpx.Response(302, headers={"Location": "https://unapproved.example.com/menu"})
        return httpx.Response(200, json={"ok": True})

    transport = httpx.MockTransport(redirect_handler)
    cfg = LoadConfig(
        base_url="https://zaad-api.onrender.com",
        email="tester@example.invalid",
        password="test-password",
        users=1,
        rounds=1,
        steps=build_steps(),
        skip_warmup=True,
    )
    summary = run_load_check(cfg, client_factory=lambda: httpx.Client(transport=transport))
    assert summary["passed"] is False
    assert summary["errors"] >= 1


def test_budget_violation_marks_run_failed():
    transport, _ = make_transport()
    cfg = LoadConfig(
        base_url="https://zaad-api.onrender.com",
        email="tester@example.invalid",
        password="test-password",
        users=2,
        rounds=1,
        steps=(Step("GET /menu", "GET", "/menu", budget_s=0.0),),
        skip_warmup=True,
    )
    summary = run_load_check(cfg, client_factory=lambda: httpx.Client(transport=transport))
    assert summary["passed"] is False
    assert summary["budget_violations"]


def test_missing_env_returns_exit_code_2(capsys):
    assert main({}) == 2
    assert "Set API_BASE" in capsys.readouterr().out


def test_default_report_path_is_outside_repo():
    p = default_report_path()
    assert Path(tempfile.gettempdir()).resolve() in p.resolve().parents


def test_config_from_env_parses_options():
    cfg = config_from_env(
        {
            "API_BASE": "https://zaad-api.onrender.com/",
            "LOAD_EMAIL": "a@example.invalid",
            "LOAD_PASSWORD": "password123",
            "LOAD_USERS": "5",
            "LOAD_ROUNDS": "10",
            "LOAD_DISH_ID": "test-slice-yogurt-curry",
            "LOAD_BUILD_VERSION": "992cb76",
            "LOAD_DATASET": "synthetic-staging-test",
            "LOAD_SKIP_WARMUP": "1",
        }
    )
    assert cfg.base_url == "https://zaad-api.onrender.com"
    assert cfg.users == 5 and cfg.rounds == 10 and cfg.skip_warmup is True
    assert cfg.build_version == "992cb76"
    assert cfg.dataset == "synthetic-staging-test"
    assert "GET /dishes/{dish_id}" in [s.name for s in cfg.steps]
    assert "POST /allergy/check" in [s.name for s in cfg.steps]


def test_model_url_rejects_embedded_credentials_and_never_receives_auth_header():
    with pytest.raises(ValueError):
        build_steps(model_url="https://user:pass@cdn.example.invalid/model.glb")
    transport, counts = make_transport()
    cfg = LoadConfig(
        base_url="https://zaad-api.onrender.com",
        email="tester@example.invalid",
        password="test-password",
        users=1,
        rounds=1,
        steps=build_steps(model_url="https://cdn.example.invalid/models/biryani.glb"),
        skip_warmup=True,
    )
    summary = run_load_check(cfg, client_factory=lambda: httpx.Client(transport=transport))
    assert summary["passed"] is True
    assert counts["GET /models/biryani.glb"] == 1


def test_login_redirect_rejected_even_when_api_client_enables_redirects():
    visited_hosts: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        visited_hosts.append(request.url.host)
        if request.url.path == "/auth/login" and request.url.host == "zaad-api.onrender.com":
            return httpx.Response(302, headers={"Location": "https://evil.example.com/auth/login"})
        if request.url.host == "evil.example.com":
            return httpx.Response(200, json={"token": "stolen-token", "profileComplete": True})
        return httpx.Response(200, json={"ok": True})

    transport = httpx.MockTransport(handler)
    cfg = LoadConfig(
        base_url="https://zaad-api.onrender.com",
        email="tester@example.invalid",
        password="test-password",
        users=1,
        rounds=1,
        steps=build_steps(),
        skip_warmup=True,
    )
    summary = run_load_check(
        cfg,
        client_factory=lambda: httpx.Client(transport=transport, follow_redirects=True),
    )
    assert summary["passed"] is False
    assert summary["errors"] >= 1
    assert "evil.example.com" not in visited_hosts


def test_external_model_request_cannot_inherit_default_authorization_header():
    seen_model_auth: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/auth/login":
            return httpx.Response(200, json={"token": "secret-jwt", "profileComplete": True})
        if request.url.path == "/models/biryani.glb":
            seen_model_auth.append(request.headers.get("Authorization"))
            return httpx.Response(200, content=b"glb-bytes")
        return httpx.Response(200, json={"ok": True})

    transport = httpx.MockTransport(handler)
    cfg = LoadConfig(
        base_url="https://zaad-api.onrender.com",
        email="tester@example.invalid",
        password="test-password",
        users=1,
        rounds=1,
        steps=build_steps(model_url="https://cdn.example.invalid/models/biryani.glb"),
        skip_warmup=True,
    )
    summary = run_load_check(
        cfg,
        client_factory=lambda: httpx.Client(
            transport=transport,
            headers={"Authorization": "Bearer default-client-secret"},
        ),
    )
    assert summary["passed"] is True
    assert seen_model_auth == [None]


def test_asset_client_is_independently_mockable():
    api_transport, api_counts = make_transport()
    asset_calls = []

    def asset_handler(request: httpx.Request) -> httpx.Response:
        asset_calls.append((request.url.host, request.headers.get("Authorization")))
        return httpx.Response(200, content=b"glb-bytes")

    cfg = LoadConfig(
        base_url="https://zaad-api.onrender.com",
        email="tester@example.invalid",
        password="test-password",
        users=1,
        rounds=1,
        steps=build_steps(model_url="https://cdn.example.invalid/models/biryani.glb"),
        skip_warmup=True,
    )
    summary = run_load_check(
        cfg,
        client_factory=lambda: httpx.Client(transport=api_transport),
        asset_client_factory=lambda: httpx.Client(transport=httpx.MockTransport(asset_handler)),
    )
    assert summary["passed"] is True
    assert "GET /models/biryani.glb" not in api_counts
    assert asset_calls == [("cdn.example.invalid", None)]
