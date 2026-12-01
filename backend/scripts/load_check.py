"""Small load check for the staging API: several users at once, service already awake.

Run from the backend folder with the virtual environment active. The login details
come from environment variables, so they never appear in a file:

    API_BASE=https://zaad-api.onrender.com
    LOAD_EMAIL=<a test account>
    LOAD_PASSWORD=<its password>
    python scripts/load_check.py

Optional: LOAD_USERS (default 5) and LOAD_ROUNDS (default 20).
"""
import os
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

BASE = os.environ.get("API_BASE", "").rstrip("/")
EMAIL = os.environ.get("LOAD_EMAIL", "")
PASSWORD = os.environ.get("LOAD_PASSWORD", "")
USERS = int(os.environ.get("LOAD_USERS", "5"))
ROUNDS = int(os.environ.get("LOAD_ROUNDS", "20"))
PATHS = ("/health", "/menu", "/profile")


def one_user(_):
    times = {p: [] for p in PATHS}
    errors = 0
    with httpx.Client(timeout=30) as client:
        start = time.perf_counter()
        r = client.post(BASE + "/auth/login", json={"email": EMAIL, "password": PASSWORD})
        login_secs = time.perf_counter() - start
        if r.status_code != 200:
            return login_secs, times, 1
        headers = {"Authorization": f"Bearer {r.json()['token']}"}
        for _round in range(ROUNDS):
            for path in PATHS:
                start = time.perf_counter()
                try:
                    ok = client.get(BASE + path, headers=headers).status_code < 400
                except httpx.HTTPError:
                    ok = False
                times[path].append(time.perf_counter() - start)
                errors += 0 if ok else 1
    return login_secs, times, errors


def percentile(values, fraction):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * fraction))]


def main() -> int:
    if not (BASE and EMAIL and PASSWORD):
        print("Set API_BASE, LOAD_EMAIL and LOAD_PASSWORD first.")
        return 2
    start = time.perf_counter()
    httpx.get(BASE + "/health", timeout=120)
    print(f"warm-up request: {time.perf_counter() - start:.2f}s")
    with ThreadPoolExecutor(max_workers=USERS) as pool:
        outcomes = list(pool.map(one_user, range(USERS)))
    logins = [o[0] for o in outcomes]
    print(f"users at once: {USERS}, rounds each: {ROUNDS}")
    print(f"login      n={len(logins):4} median={statistics.median(logins):.3f}s max={max(logins):.3f}s")
    for path in PATHS:
        values = [s for o in outcomes for s in o[1][path]]
        if values:
            print(f"{path:10} n={len(values):4} median={statistics.median(values):.3f}s "
                  f"p95={percentile(values, 0.95):.3f}s max={max(values):.3f}s")
    errors = sum(o[2] for o in outcomes)
    print(f"errors: {errors}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
