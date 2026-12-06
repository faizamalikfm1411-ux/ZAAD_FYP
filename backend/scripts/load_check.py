"""Five-user concurrency load check for ZAAD API (S4-FM-26, S4-FM-28, NFR-PERF-08).

Run from the backend folder with the virtual environment active. Credentials come only from
environment variables, never from files:

    API_BASE=https://zaad-api.onrender.com
    LOAD_EMAIL=<a test account>
    LOAD_PASSWORD=<its password>
    python -m scripts.load_check

Optional environment variables:
    LOAD_USERS                   Simultaneous users (default 5; NFR-PERF-08 target=5, min=3)
    LOAD_ROUNDS                  Rounds per user (default 20)
    LOAD_DISH_ID                 When set, also posts POST /allergy/check with {"dishId": ...}
    LOAD_ARIA_MESSAGE            When set, also posts POST /aria/message (checked against 3.0 s budget)
    LOAD_LANGUAGE                "en" or "ur" for ARIA message (default "en")
    LOAD_INCLUDE_RECOMMENDATIONS "1" to also query GET /recommendations
    LOAD_INCLUDE_INTAKE          "1" to also query GET /intake/today
    LOAD_SKIP_WARMUP             "1" to skip the initial /health warm-up request
"""
from __future__ import annotations

import os
import statistics
import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any

import httpx

BASE = os.environ.get("API_BASE", "").rstrip("/")
EMAIL = os.environ.get("LOAD_EMAIL", "")
PASSWORD = os.environ.get("LOAD_PASSWORD", "")
USERS = int(os.environ.get("LOAD_USERS", "5"))
ROUNDS = int(os.environ.get("LOAD_ROUNDS", "20"))
PATHS = ("/health", "/menu", "/profile")
ARIA_BUDGET_SECONDS = 3.0  # SRS NFR-PERF-04 / FR-FBK-03


@dataclass(frozen=True)
class Step:
    name: str
    method: str
    path: str
    json_body: dict[str, Any] | None = None
    budget_s: float | None = None


@dataclass(frozen=True)
class LoadConfig:
    base_url: str
    email: str
    password: str
    users: int = 5
    rounds: int = 20
    steps: tuple[Step, ...] = field(default_factory=tuple)
    skip_warmup: bool = False
    timeout_s: float = 30.0


def build_steps(
    *,
    dish_id: str = "",
    aria_message: str = "",
    language: str = "en",
    include_recommendations: bool = False,
    include_intake: bool = False,
) -> tuple[Step, ...]:
    steps: list[Step] = [Step(p, "GET", p) for p in PATHS]
    if dish_id.strip():
        steps.append(Step("POST /allergy/check", "POST", "/allergy/check", {"dishId": dish_id.strip()}))
    if include_intake:
        steps.append(Step("GET /intake/today", "GET", "/intake/today"))
    if include_recommendations:
        steps.append(Step("GET /recommendations", "GET", "/recommendations"))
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
    steps = build_steps(
        dish_id=source.get("LOAD_DISH_ID", ""),
        aria_message=source.get("LOAD_ARIA_MESSAGE", ""),
        language=source.get("LOAD_LANGUAGE", "en"),
        include_recommendations=source.get("LOAD_INCLUDE_RECOMMENDATIONS") == "1",
        include_intake=source.get("LOAD_INCLUDE_INTAKE") == "1",
    )
    return LoadConfig(
        base_url=source.get("API_BASE", "").rstrip("/"),
        email=source.get("LOAD_EMAIL", ""),
        password=source.get("LOAD_PASSWORD", ""),
        users=int(source.get("LOAD_USERS", "5")),
        rounds=int(source.get("LOAD_ROUNDS", "20")),
        steps=steps,
        skip_warmup=source.get("LOAD_SKIP_WARMUP") == "1",
    )


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * fraction))]


def run_one_user(
    config: LoadConfig,
    client_factory: Callable[[], httpx.Client],
) -> tuple[float, dict[str, list[float]], int]:
    times: dict[str, list[float]] = {step.name: [] for step in config.steps}
    errors = 0
    with client_factory() as client:
        start = time.perf_counter()
        try:
            r = client.post(config.base_url + "/auth/login", json={"email": config.email, "password": config.password})
            login_secs = time.perf_counter() - start
        except httpx.HTTPError:
            return time.perf_counter() - start, times, 1
        if r.status_code != 200 or "token" not in r.json():
            return login_secs, times, 1
        headers = {"Authorization": f"Bearer {r.json()['token']}"}
        for _round in range(config.rounds):
            for step in config.steps:
                start = time.perf_counter()
                try:
                    if step.method == "POST":
                        resp = client.post(config.base_url + step.path, json=step.json_body, headers=headers)
                    else:
                        resp = client.get(config.base_url + step.path, headers=headers)
                    ok = resp.status_code < 400
                except httpx.HTTPError:
                    ok = False
                times[step.name].append(time.perf_counter() - start)
                errors += 0 if ok else 1
    return login_secs, times, errors


def run_load_check(
    config: LoadConfig,
    *,
    client_factory: Callable[[], httpx.Client] | None = None,
) -> dict[str, Any]:
    if not (config.base_url and config.email and config.password):
        raise ValueError("Set API_BASE, LOAD_EMAIL and LOAD_PASSWORD first.")
    if config.users < 1 or config.rounds < 1:
        raise ValueError("LOAD_USERS and LOAD_ROUNDS must be positive integers.")

    factory = client_factory or (lambda: httpx.Client(timeout=config.timeout_s))
    warmup_s = None
    if not config.skip_warmup:
        start = time.perf_counter()
        with factory() as client:
            client.get(config.base_url + "/health", timeout=120)
        warmup_s = time.perf_counter() - start

    with ThreadPoolExecutor(max_workers=config.users) as pool:
        outcomes = list(pool.map(lambda _: run_one_user(config, factory), range(config.users)))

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


def main(env: dict[str, str] | None = None) -> int:
    try:
        config = config_from_env(env)
        summary = run_load_check(config)
    except ValueError as exc:
        print(str(exc))
        return 2

    if summary["warmup_s"] is not None:
        print(f"warm-up request: {summary['warmup_s']:.2f}s")
    print(f"users at once: {summary['users']}, rounds each: {summary['rounds']}")
    login = summary["login"]
    print(f"login                 n={login['n']:4} median={login['median']:.3f}s max={login['max']:.3f}s")
    for name, m in summary["steps"].items():
        print(f"{name:21} n={m['n']:4} median={m['median']:.3f}s p95={m['p95']:.3f}s max={m['max']:.3f}s")
    print(f"errors: {summary['errors']}")
    if summary["budget_violations"]:
        print("budget violations: " + "; ".join(summary["budget_violations"]))
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
