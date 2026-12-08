"""Seed the five-session defense demo customer profile (S4-FM-27, FR-PROF-10/11, FR-MEM-07).

Safe to run multiple times (idempotent upserts). Never stores a password in JSON: when writing to
MongoDB, supply DEMO_USER_PASSWORD in the environment or --password on the CLI (min 8 chars).

Run from the backend folder:
    python -m scripts.seed_demo_profile --dry-run
    python -m scripts.seed_demo_profile --file seed/demo_profile.test.json --dry-run
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app import stores
from app.auth import hash_password
from app.db import get_db
from app.rule_ids import allergen_ids
from app.schemas import Profile, User
from scripts.seed_dishes import SeedError, load_dishes

DEFAULT_FILE = Path(__file__).resolve().parents[1] / "seed" / "demo_profile.test.json"
DEFAULT_DISHES_FILE = Path(__file__).resolve().parents[1] / "seed" / "dishes.staging-test.json"
DIET_TYPES = {"weight_loss", "muscle_gain", "maintenance", "diabetic_friendly", "heart_healthy"}
LANGUAGES = {"en", "ur"}
EVENT_TYPES = {"viewed", "selected", "rejected", "consumed"}
REQUIRED_SESSIONS = 5


def _parse_iso(value: Any, label: str, problems: list[str]) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        problems.append(f"{label}: must be an ISO-8601 timestamp string")
        return None
    try:
        ts = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        problems.append(f"{label}: invalid ISO-8601 timestamp {value!r}")
        return None
    return ts if ts.tzinfo is not None else ts.replace(tzinfo=timezone.utc)


def load_demo_profile(path=DEFAULT_FILE, dishes_path=DEFAULT_DISHES_FILE) -> dict[str, Any]:
    """Validate the entire demo-profile fixture before writing anything."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise SeedError("demo profile file must contain a JSON object")

    problems: list[str] = []
    known_allergens = allergen_ids()

    dishes_by_id = {}
    if dishes_path is not None:
        dishes_by_id = {d.id: d for d in load_dishes(dishes_path)}

    user_raw = raw.get("user")
    if not isinstance(user_raw, dict):
        problems.append("user: required object")
        user_raw = {}
    user_id = str(user_raw.get("id", "")).strip()
    email = str(user_raw.get("email", "")).strip().lower()
    if not user_id:
        problems.append("user.id: required non-empty string")
    if "@" not in email or "." not in email.split("@")[-1]:
        problems.append(f"user.email: invalid email {email!r}")

    prof_raw = raw.get("profile")
    if not isinstance(prof_raw, dict):
        problems.append("profile: required object")
        prof_raw = {}

    prof_allergens = prof_raw.get("allergen_ids")
    if not isinstance(prof_allergens, list):
        problems.append("profile.allergen_ids: must be a list")
        prof_allergens = []
    else:
        for aid in prof_allergens:
            if aid not in known_allergens:
                problems.append(f"profile.allergen_ids: unknown allergen id {aid!r}")

    goal = prof_raw.get("calorie_goal")
    if isinstance(goal, bool) or not isinstance(goal, int) or goal <= 0:
        problems.append("profile.calorie_goal: must be a positive integer")

    diet = prof_raw.get("diet_type")
    if diet not in DIET_TYPES:
        problems.append(f"profile.diet_type: unknown diet type {diet!r}")

    lang = prof_raw.get("language")
    if lang not in LANGUAGES:
        problems.append(f"profile.language: must be one of {sorted(LANGUAGES)}")

    sessions = raw.get("sessions")
    if not isinstance(sessions, list):
        problems.append("sessions: must be a list")
        sessions = []
    elif len(sessions) < REQUIRED_SESSIONS:
        problems.append(f"sessions: must contain at least {REQUIRED_SESSIONS} simulated prior sessions (FR-PROF-10)")

    seen_sessions: set[str] = set()
    seen_keys: set[str] = set()
    flat_events: list[dict[str, Any]] = []
    allergen_set = set(prof_allergens)

    for s_idx, sess in enumerate(sessions, start=1):
        if not isinstance(sess, dict):
            problems.append(f"sessions[{s_idx}]: must be an object")
            continue
        sid = str(sess.get("session_id", "")).strip()
        if not sid:
            problems.append(f"sessions[{s_idx}].session_id: required")
        elif sid in seen_sessions:
            problems.append(f"sessions[{s_idx}].session_id: duplicate {sid!r}")
        else:
            seen_sessions.add(sid)

        events = sess.get("events")
        if not isinstance(events, list) or not events:
            problems.append(f"sessions[{s_idx}].events: must be a non-empty list")
            continue

        for e_idx, ev in enumerate(events, start=1):
            label = f"sessions[{s_idx}].events[{e_idx}]"
            if not isinstance(ev, dict):
                problems.append(f"{label}: must be an object")
                continue
            etype = ev.get("type")
            if etype not in EVENT_TYPES:
                problems.append(f"{label}.type: unknown event type {etype!r}")
            dish_id = str(ev.get("dish_id", "")).strip()
            if not dish_id:
                problems.append(f"{label}.dish_id: required")
            elif dishes_by_id and dish_id not in dishes_by_id:
                problems.append(f"{label}.dish_id: {dish_id!r} not found in {dishes_path}")
            elif etype == "consumed" and dish_id in dishes_by_id:
                overlap = sorted(set(dishes_by_id[dish_id].allergen_ids) & allergen_set)
                if overlap:
                    problems.append(
                        f"{label}: consumed dish {dish_id!r} conflicts with profile allergens {overlap}"
                    )
            key = str(ev.get("idempotency_key", "")).strip()
            if len(key) < 8:
                problems.append(f"{label}.idempotency_key: must be at least 8 characters")
            elif key in seen_keys:
                problems.append(f"{label}.idempotency_key: duplicate {key!r}")
            else:
                seen_keys.add(key)

            occurred_at = _parse_iso(ev.get("occurred_at"), f"{label}.occurred_at", problems)
            if occurred_at is not None:
                flat_events.append(
                    {
                        "user_id": user_id,
                        "type": etype,
                        "dish_id": dish_id,
                        "occurred_at": occurred_at,
                        "idempotency_key": key,
                    }
                )

    if problems:
        raise SeedError("\n".join(problems))

    return {
        "test_data": bool(raw.get("test_data", True)),
        "user": {"id": user_id, "email": email},
        "profile": {
            "user_id": user_id,
            "allergen_ids": list(dict.fromkeys(prof_allergens)),
            "calorie_goal": goal,
            "diet_type": diet,
            "language": lang,
        },
        "session_count": len(sessions),
        "events": flat_events,
    }


def seed_demo_profile(
    path=DEFAULT_FILE,
    *,
    password: str,
    dishes_path=DEFAULT_DISHES_FILE,
) -> dict[str, Any]:
    """Idempotently load demo user, complete profile (FR-PROF-11), and 5-session events."""
    if not isinstance(password, str) or len(password) < 8:
        raise SeedError("A demo password of at least 8 characters is required via --password or DEMO_USER_PASSWORD")

    parsed = load_demo_profile(path, dishes_path=dishes_path)
    now = datetime.now(timezone.utc)
    db = get_db()
    stores.ensure_indexes()
    db.events.create_index([("user_id", 1), ("idempotency_key", 1)], unique=True)
    db.events.create_index([("user_id", 1), ("occurred_at", 1)])

    user_info = parsed["user"]
    existing = stores.get_user_by_email(user_info["email"])
    if existing is None:
        user = User(
            id=user_info["id"],
            email=user_info["email"],
            password_hash=hash_password(password),
            created_at=now,
        )
        stores.create_user(user)
        target_user_id = user.id
    else:
        target_user_id = existing.id

    prof_info = parsed["profile"]
    profile = Profile(
        user_id=target_user_id,
        allergen_ids=prof_info["allergen_ids"],
        calorie_goal=prof_info["calorie_goal"],
        diet_type=prof_info["diet_type"],
        language=prof_info["language"],
        profile_complete=True,
        updated_at=now,
    )
    stores.save_profile(profile)

    inserted = 0
    for ev in parsed["events"]:
        doc = {
            "user_id": target_user_id,
            "type": ev["type"],
            "dish_id": ev["dish_id"],
            "occurred_at": ev["occurred_at"],
            "received_at": now,
            "idempotency_key": ev["idempotency_key"],
        }
        res = db.events.update_one(
            {"user_id": target_user_id, "idempotency_key": ev["idempotency_key"]},
            {"$setOnInsert": doc},
            upsert=True,
        )
        if res.upserted_id is not None:
            inserted += 1

    return {
        "user_id": target_user_id,
        "email": user_info["email"],
        "sessions": parsed["session_count"],
        "events_total": len(parsed["events"]),
        "events_inserted": inserted,
        "test_data": parsed["test_data"],
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Seed ZAAD five-session demo profile (TEST DATA)")
    parser.add_argument("--file", default=str(DEFAULT_FILE))
    parser.add_argument("--dishes-file", default=str(DEFAULT_DISHES_FILE))
    parser.add_argument("--password", default=os.environ.get("DEMO_USER_PASSWORD", ""))
    parser.add_argument("--dry-run", action="store_true", help="validate the file, write nothing")
    args = parser.parse_args(argv)

    try:
        if args.dry_run:
            parsed = load_demo_profile(args.file, dishes_path=args.dishes_file)
            print(
                f"DRY RUN OK (TEST DATA): user={parsed['user']['email']} "
                f"sessions={parsed['session_count']} events={len(parsed['events'])}, nothing written"
            )
            return 0
        summary = seed_demo_profile(args.file, password=args.password, dishes_path=args.dishes_file)
    except (OSError, json.JSONDecodeError, SeedError) as exc:
        print(f"DEMO SEED FAILED:\n{exc}", file=sys.stderr)
        return 1

    print(
        f"Seeded demo profile (TEST DATA): user={summary['email']} "
        f"sessions={summary['sessions']} events={summary['events_total']} "
        f"(newly inserted={summary['events_inserted']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
