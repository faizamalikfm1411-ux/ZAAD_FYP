"""Run the full unified ZAAD FastAPI backend locally (data-driven, .env-aware).

- Reads configuration from repo-root `.env` or `backend/.env` (GEMINI_API_KEY, LLM_PROVIDER,
  LLM_MODEL, GOOGLE_CLIENT_ID, MONGODB_URI, CORS_ORIGINS).
- If MONGODB_URI is set in `.env`, connects directly to your real MongoDB database.
- Otherwise boots an in-memory MongoDB (`mongomock`) dynamically seeded from
  `backend/seed/dishes.demo.json` (SRS NFR-ARCH-02: dish data stored as data, not hardcoded).

Usage:
    python backend/scripts/run_local_demo.py
"""
from __future__ import annotations

import json
import os
import secrets
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings  # noqa: E402

if not settings.jwt_secret.strip():
    if settings.mongodb_uri.strip():
        raise RuntimeError("Set JWT_SECRET before connecting to live MongoDB.")
    settings.jwt_secret = secrets.token_urlsafe(32)
if "cors_origins" not in settings.model_fields_set:
    settings.cors_origins = "http://localhost:5173,https://localhost:5173,http://127.0.0.1:5173"

import mongomock  # noqa: E402
import uvicorn  # noqa: E402

from app import auth, db, stores  # noqa: E402
from app.main import app  # noqa: E402
from app.schemas import Dish, Profile, User  # noqa: E402


def _seed_in_memory_db() -> None:
    now = datetime.now(timezone.utc)
    client = mongomock.MongoClient()
    local_db = client[settings.mongodb_db or "zaad_local"]
    db._client = client  # type: ignore[attr-defined]
    db.get_db = lambda: local_db  # type: ignore[assignment]
    stores.get_db = lambda: local_db  # type: ignore[assignment]
    stores.ensure_indexes()

    seed_path = BACKEND_DIR / "seed" / "dishes.demo.json"
    rows = json.loads(seed_path.read_text(encoding="utf-8"))
    for row in rows:
        row.setdefault("updated_at", now.isoformat())
        stores.upsert_dish(Dish(**row))

    accounts = [
        ("profile_a@example.com", "DemoPass123!", ["dairy", "gluten"], 1000, "weight_loss", "en"),
        ("profile_b@example.com", "DemoPass123!", ["nuts", "sesame"], 1500, "maintenance", "en"),
        ("demo.customer@example.com", "DemoPass123!", [], 2000, "maintenance", "en"),
    ]
    for email, pw, allergens, goal, diet, lang in accounts:
        uid = uuid.uuid4().hex
        stores.create_user(User(id=uid, email=email, password_hash=auth.hash_password(pw), created_at=now))
        stores.save_profile(Profile(
            user_id=uid,
            allergen_ids=allergens,
            calorie_goal=goal,
            diet_type=diet,
            language=lang,
            profile_complete=True,
            updated_at=now,
        ))


if __name__ == "__main__":
    if settings.mongodb_uri.strip():
        print("Using live MongoDB from MONGODB_URI in .env")
    else:
        _seed_in_memory_db()
        print("No MONGODB_URI set -> running with in-memory mongomock seeded from backend/seed/dishes.demo.json")
        print("Seeded demo accounts (password: DemoPass123!):")
        print("  - demo.customer@example.com (no allergens, 2000 kcal)")
        print("  - profile_a@example.com     (dairy + gluten, 1000 kcal, weight_loss)")
        print("  - profile_b@example.com     (nuts + sesame, 1500 kcal, maintenance)")

    llm_state = (
        f"Gemini ({settings.llm_model})"
        if settings.llm_provider.strip().lower() == "gemini" and settings.gemini_api_key.strip() and settings.llm_model.strip()
        else "Rule-based deterministic fallback (set LLM_PROVIDER=gemini, LLM_MODEL, GEMINI_API_KEY in .env to enable Gemini)"
    )
    google_state = "Configured" if settings.google_client_id.strip() else "Not set (set GOOGLE_CLIENT_ID in .env)"
    print(f"ARIA LLM:      {llm_state}")
    print(f"Google OAuth:  {google_state}")
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(app, host="127.0.0.1", port=port)
