"""Five-user concurrency load check and performance baseline for ZAAD API (S4-FM-26, S4-FM-28, NFR-PERF-08).

Run from the backend folder with the virtual environment active. Credentials come only from
environment variables, never from files:

    API_BASE=https://zaad-api.onrender.com
    LOAD_EMAIL=<a test account>
    LOAD_PASSWORD=<its password>
    python -m scripts.load_check

Optional environment variables:
    LOAD_USERS             Simultaneous users (1..5; default 5; NFR-PERF-08 target=5)
    LOAD_ROUNDS            Rounds per user (default 20)
    LOAD_DISH_ID           When set, also tests GET /dishes/{dish_id} (<3.0 s) and POST /allergy/check
    LOAD_MODEL_URL         When set, also tests GET <https://...glb> (<2.0 s)
    LOAD_ARIA_MESSAGE      When set, also posts POST /aria/message (<3.0 s)
    LOAD_LANGUAGE          "en" or "ur" for ARIA message (default "en")
    LOAD_INCLUDE_INTAKE    "1" to also query GET /intake/today
    LOAD_BUILD_VERSION     Build SHA or version recorded in the results sheet
    LOAD_DATASET           Dataset identifier recorded in the results sheet
    LOAD_REPORT_PATH       Output file path (default: outside repo in system temp directory)
    LOAD_SKIP_WARMUP       "1" to skip the initial /health warm-up request
"""
from __future__ import annotations

import os
import statistics
import sys
import tempfile
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

MAX_USERS = 5
MENU_BUDGET_SECONDS = 3.0
MODEL_BUDGET_SECONDS = 2.0
ARIA_BUDGET_SECONDS = 3.0  # SRS NFR-PERF-04 / FR-FBK-03
PATHS = ("/health", "/menu", "/profile")
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}
# Intentional staging safeguard: only explicitly allowlisted staging API hosts may be targeted.
ALLOWED_STAGING_HOSTS = frozenset({"zaad-api.onrender.com"})


@dataclass(frozen=True)
class Step:
    name: str
    method: str
    path: str
    json_body: dict[str, Any] | None = None
    budget_s: float | None = None
    absolute_url: str | None = None


@dataclass(frozen=True)
class LoadConfig:
    base_url: str
    email: str
    password: str
    users: int = MAX_USERS
    rounds: int = 20
    steps: tuple[Step, ...] = field(default_factory=tuple)
    skip_warmup: bool = False
    timeout_s: float = 30.0
    build_version: str = "unknown"
    dataset: str = "synthetic-staging-test"
    report_path: Path | None = None


def default_report_path() -> Path:
    return Path(tempfile.gettempdir()) / "zaad-perf-baseline.md"


def validate_asset_url(url: str) -> str:
    """Require an explicit non-local https:// URL without embedded credentials for model assets."""
    cleaned = url.strip().rstrip("/")
    parsed = urlparse(cleaned)
    host = (parsed.hostname or "").lower()
    if (
        parsed.scheme != "https"
        or not host
        or host in _LOCAL_HOSTS
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise ValueError("LOAD_MODEL_URL must be an explicit non-local https:// URL without embedded credentials.")
    return cleaned


def validate_staging_url(url: str) -> str:
    """Require an allowlisted https:// staging API URL without ports, base paths, or credentials."""
    cleaned = url.strip().rstrip("/")
    parsed = urlparse(cleaned)
    host = (parsed.hostname or "").lower()
    if (
        parsed.scheme != "https"
        or not host
        or host not in ALLOWED_STAGING_HOSTS
        or parsed.port is not None
        or parsed.path not in ("", "/")
        or parsed.params
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        allowed = ", ".join(sorted(ALLOWED_STAGING_HOSTS))
        raise ValueError(
            f"API_BASE must be an allowlisted https:// staging origin ({allowed}) "
            "without ports, base paths, or embedded credentials."
        )
    return cleaned


def _is_approved_api_response(resp: httpx.Response) -> bool:
    return (
        200 <= resp.status_code < 300
        and (resp.url.scheme or "").lower() == "https"
        and (resp.url.host or "").lower() in ALLOWED_STAGING_HOSTS
        and resp.url.port is None
    )


def build_steps(
    *,
    dish_id: str = "",
    model_url: str = "",
    aria_message: str = "",
    language: str = "en",
    include_intake: bool = False,
) -> tuple[Step, ...]:
    steps: list[Step] = []
    for path in PATHS:
        budget = MENU_BUDGET_SECONDS if path == "/menu" else None
        steps.append(Step(path, "GET", path, budget_s=budget))
    if dish_id.strip():
        clean_dish = dish_id.strip()
        steps.append(Step("GET /dishes/{dish_id}", "GET", f"/dishes/{clean_dish}", budget_s=MENU_BUDGET_SECONDS))
        steps.append(Step("POST /allergy/check", "POST", "/allergy/check", {"dishId": clean_dish}))
    if include_intake:
        steps.append(Step("GET /intake/today", "GET", "/intake/today"))
    if model_url.strip():
        clean_model = validate_asset_url(model_url)
        steps.append(Step("GET model", "GET", "", budget_s=MODEL_BUDGET_SECONDS, absolute_url=clean_model))
    if aria_message.strip():
        lang = language if language in ("en", "ur") else "en"
        steps.append(
            Step(
                "POST /aria/message",
                "POST",
                "/aria/message",
                {"message": aria_message.strip(), "inputMode": "text", "language": lang},
                budget_s=ARIA_BUDGET_SECONDS,
            )
        )
    return tuple(steps)


def config_from_env(env: dict[str, str] | None = None) -> LoadConfig:
    source = os.environ if env is None else env
    raw_base = source.get("API_BASE", "").strip()
    base_url = validate_staging_url(raw_base) if raw_base else ""
    steps = build_steps(
        dish_id=source.get("LOAD_DISH_ID", ""),
        model_url=source.get("LOAD_MODEL_URL", ""),
        aria_message=source.get("LOAD_ARIA_MESSAGE", ""),
        language=source.get("LOAD_LANGUAGE", "en"),
        include_intake=source.get("LOAD_INCLUDE_INTAKE") == "1",
    )
    report_raw = source.get("LOAD_REPORT_PATH", "").strip()
    return LoadConfig(
        base_url=base_url,
        email=source.get("LOAD_EMAIL", ""),
        password=source.get("LOAD_PASSWORD", ""),
        users=int(source.get("LOAD_USERS", str(MAX_USERS))),
        rounds=int(source.get("LOAD_ROUNDS", "20")),
        steps=steps,
        skip_warmup=source.get("LOAD_SKIP_WARMUP") == "1",
        build_version=source.get("LOAD_BUILD_VERSION", "unknown").strip() or "unknown",
        dataset=source.get("LOAD_DATASET", "synthetic-staging-test").strip() or "synthetic-staging-test",
        report_path=Path(report_raw) if report_raw else default_report_path(),
    )


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * fraction))]


def run_one_user(
    config: LoadConfig,
    client_factory: Callable[[], httpx.Client],
    asset_client_factory: Callable[[], httpx.Client] | None = None,
) -> tuple[float, dict[str, list[float]], int]:
    times: dict[str, list[float]] = {step.name: [] for step in config.steps}
    errors = 0
    with client_factory() as client:
        start = time.perf_counter()
        try:
            r = client.post(
                config.base_url + "/auth/login",
                json={"email": config.email, "password": config.password},
                follow_redirects=False,
            )
            login_secs = time.perf_counter() - start
        except httpx.HTTPError:
            return time.perf_counter() - start, times, 1
        if not _is_approved_api_response(r) or "token" not in r.json():
            return login_secs, times, 1
        headers = {"Authorization": f"Bearer {r.json()['token']}"}

        def _make_asset_client() -> httpx.Client:
            if asset_client_factory is not None:
                return asset_client_factory()
            return httpx.Client(transport=client._transport, timeout=config.timeout_s, follow_redirects=False)

        has_asset_step = any(step.absolute_url for step in config.steps)
        asset_cm = _make_asset_client() if has_asset_step else None
        asset_client = asset_cm.__enter__() if asset_cm is not None else None
        try:
            for _round in range(config.rounds):
                for step in config.steps:
                    start = time.perf_counter()
                    try:
                        if step.absolute_url:
                            assert asset_client is not None
                            resp = asset_client.get(step.absolute_url, follow_redirects=False)
                            ok = 200 <= resp.status_code < 300
                        else:
                            target = config.base_url + step.path
                            if step.method == "POST":
                                resp = client.post(target, json=step.json_body, headers=headers, follow_redirects=False)
                            else:
                                resp = client.get(target, headers=headers, follow_redirects=False)
                            ok = _is_approved_api_response(resp)
                    except httpx.HTTPError:
                        ok = False
                    times[step.name].append(time.perf_counter() - start)
                    errors += 0 if ok else 1
        finally:
            if asset_cm is not None:
                asset_cm.__exit__(None, None, None)
    return login_secs, times, errors


def run_load_check(
    config: LoadConfig,
    *,
    client_factory: Callable[[], httpx.Client] | None = None,
    asset_client_factory: Callable[[], httpx.Client] | None = None,
) -> dict[str, Any]:
    if not (config.base_url and config.email and config.password):
        raise ValueError("Set API_BASE, LOAD_EMAIL and LOAD_PASSWORD first.")
    validate_staging_url(config.base_url)
    if config.users < 1 or config.users > MAX_USERS:
        raise ValueError(f"LOAD_USERS must be between 1 and {MAX_USERS}.")
    if config.rounds < 1:
        raise ValueError("LOAD_ROUNDS must be a positive integer.")

    factory = client_factory or (lambda: httpx.Client(timeout=config.timeout_s, follow_redirects=False))
    asset_factory = asset_client_factory or (
        None if client_factory is not None else (lambda: httpx.Client(timeout=config.timeout_s, follow_redirects=False))
    )
    warmup_s = None
    if not config.skip_warmup:
        start = time.perf_counter()
        with factory() as client:
            wresp = client.get(config.base_url + "/health", timeout=120, follow_redirects=False)
            if not _is_approved_api_response(wresp):
                raise ValueError("Warm-up /health failed or redirected to an unapproved host.")
        warmup_s = time.perf_counter() - start

    with ThreadPoolExecutor(max_workers=config.users) as pool:
        outcomes = list(pool.map(lambda _: run_one_user(config, factory, asset_factory), range(config.users)))

    logins = [o[0] for o in outcomes]
    step_metrics: dict[str, dict[str, Any]] = {}
    budget_violations: list[str] = []

    for step in config.steps:
        values = [s for o in outcomes for s in o[1][step.name]]
        if not values:
            continue
        p95 = percentile(values, 0.95)
        metric = {
            "n": len(values),
            "median": statistics.median(values),
            "p95": p95,
            "max": max(values),
            "budget_s": step.budget_s,
        }
        step_metrics[step.name] = metric
        if step.budget_s is not None and p95 > step.budget_s:
            budget_violations.append(f"{step.name} p95={p95:.3f}s > {step.budget_s:.1f}s")

    errors = sum(o[2] for o in outcomes)
    return {
        "recorded_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "base_url": config.base_url,
        "build_version": config.build_version,
        "dataset": config.dataset,
        "users": config.users,
        "rounds": config.rounds,
        "warmup_s": warmup_s,
        "login": {
            "n": len(logins),
            "median": statistics.median(logins),
            "max": max(logins),
        },
        "steps": step_metrics,
        "errors": errors,
        "budget_violations": budget_violations,
        "passed": errors == 0 and not budget_violations,
    }


def format_results_sheet(summary: dict[str, Any]) -> str:
    """Format the S4-FM-26 / S4-FM-28 markdown performance results sheet (no tokens/secrets)."""
    lines = [
        "# ZAAD Staging Performance Results Sheet",
        "",
        f"- **Recorded at (UTC):** {summary['recorded_at']}",
        f"- **Staging URL:** {summary['base_url']}",
        f"- **Build version:** {summary['build_version']}",
        f"- **Dataset:** {summary['dataset']}",
        f"- **Concurrent users:** {summary['users']} (max {MAX_USERS})",
        f"- **Rounds per user:** {summary['rounds']}",
        f"- **Warm-up (/health):** {summary['warmup_s']:.3f} s" if summary["warmup_s"] is not None else "- **Warm-up (/health):** skipped",
        f"- **Login (/auth/login):** n={summary['login']['n']}, median={summary['login']['median']:.3f} s, max={summary['login']['max']:.3f} s",
        "",
        "| Endpoint / Step | n | Median (s) | p95 (s) | Max (s) | Budget | Status |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for name, m in summary["steps"].items():
        budget_str = f"<= {m['budget_s']:.1f} s" if m["budget_s"] is not None else "n/a"
        status = "FAIL" if (m["budget_s"] is not None and m["p95"] > m["budget_s"]) else "PASS"
        lines.append(
            f"| `{name}` | {m['n']} | {m['median']:.3f} | {m['p95']:.3f} | {m['max']:.3f} | {budget_str} | {status} |"
        )
    lines.extend(["", f"- **Errors:** {summary['errors']}", f"- **Overall:** {'PASS' if summary['passed'] else 'FAIL'}"])
    return "\n".join(lines) + "\n"


def main(env: dict[str, str] | None = None) -> int:
    try:
        config = config_from_env(env)
        summary = run_load_check(config)
    except ValueError as exc:
        print(str(exc))
        return 2

    sheet = format_results_sheet(summary)
    report_path = config.report_path or default_report_path()
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(sheet, encoding="utf-8")

    print(sheet)
    print(f"results sheet saved: {report_path}")
    if summary["budget_violations"]:
        print("budget violations: " + "; ".join(summary["budget_violations"]))
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
