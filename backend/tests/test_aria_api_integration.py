"""Bounded real-app API integration tests for POST /aria/message.

Exercises the real production FastAPI application (`app.main.app`), real JWT
authentication (`app.auth.get_current_user_id`), real `deps.get_llm_provider()`
when LLM_PROVIDER is disabled, and real `mongomock`-backed production store
adapters (`StoreDishes`, `StoreProfiles`, `MongoIntakeStore`).

Runs completely offline with zero live Gemini, Atlas, or external network calls.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone

import jwt
import mongomock
import pytest
from fastapi.testclient import TestClient

from app import auth, db as db_mod, stores
from app.api import deps
from app.api.allergy import guardian_result
from app.aria import service
from app.config import settings
from app.main import app
from app.schemas import Dish, LocalizedText, Nutrition, Profile

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)
FRESH = NOW - timedelta(days=1)
STALE = NOW - timedelta(days=90)
TEST_JWT_SECRET = "test-aria-api-integration-secret-at-least-32-bytes"
BODY_EN = {"message": "What can I eat for lunch?", "inputMode": "text", "language": "en"}
BODY_UR = {"message": "دوپہر کے کھانے میں کیا کھا سکتا ہوں؟", "inputMode": "text", "language": "ur"}


def _make_dish(
    dish_id: str,
    name_en: str,
    name_ur: str,
    category: str,
    calories: float,
    ingredients: list[str],
    allergen_ids: list[str] | None = None,
    trace_flags: list[str] | None = None,
    updated_at: datetime = FRESH,
) -> Dish:
    return Dish(
        id=dish_id,
        name=LocalizedText(en=name_en, ur=name_ur),
        description=LocalizedText(en=f"{name_en} description", ur=f"{name_ur} تفصیل"),
        ingredients=ingredients,
        allergen_ids=list(allergen_ids or []),
        trace_flags=list(trace_flags or []),
        nutrition=Nutrition(
            calories_kcal=calories,
            protein_g=20.0,
            carbs_g=30.0,
            fat_g=10.0,
            sugar_g=4.0,
        ),
        category=category,
        thumbnail_url=f"/img/{dish_id}.png",
        poster_url=f"/img/{dish_id}-poster.png",
        glb_url=f"/models/{dish_id}.glb",
        updated_at=updated_at,
    )


def _seed_dishes() -> None:
    for dish in (
        # SAFE for both dairy and nuts profiles
        _make_dish(
            "tikka", "Chicken Tikka", "چکن تکہ", "Pakistani Food", 290,
            ["chicken", "lemon", "cumin", "salt"],
        ),
        # DANGER for dairy; SAFE for nuts
        _make_dish(
            "biryani", "Chicken Biryani", "چکن بریانی", "Pakistani Food", 650,
            ["basmati rice", "chicken", "yogurt", "ghee"],
            allergen_ids=["dairy"],
        ),
        # DANGER for dairy and nuts
        _make_dish(
            "kheer", "Pistachio Kheer", "پستہ کھیر", "Desserts", 350,
            ["milk", "rice", "pistachio", "sugar"],
            allergen_ids=["dairy", "nuts"],
        ),
        # CAUTION for any profile with declared allergens (flat trace flag)
        _make_dish(
            "kebab_trace", "Shared Kitchen Kebab", "شیئرڈ کچن کباب", "Pakistani Food", 320,
            ["beef mince", "onion", "spices"],
            trace_flags=["shared_kitchen"],
        ),
        # UNAVAILABLE (stale updated_at > 30 days)
        _make_dish(
            "stale_chaat", "Stale Fruit Chaat", "پرانی فروٹ چاٹ", "Desserts", 150,
            ["apple", "banana", "lemon"],
            updated_at=STALE,
        ),
    ):
        stores.upsert_dish(dish)


def _seed_profile(
    user_id: str,
    allergen_ids: list[str],
    *,
    profile_complete: bool = True,
    calorie_goal: int = 1800,
    diet_type: str = "weight_loss",
    language: str = "en",
) -> None:
    stores.save_profile(
        Profile(
            user_id=user_id,
            allergen_ids=allergen_ids,
            calorie_goal=calorie_goal,
            diet_type=diet_type,
            language=language,
            profile_complete=profile_complete,
            updated_at=FRESH,
        )
    )


def _auth_header(user_id: str) -> dict[str, str]:
    token = auth.create_access_token(user_id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def api_client(monkeypatch):
    """Real `app.main.app` wired to an isolated per-test mongomock DB.

    Does NOT override `deps.get_user_id`, `deps.get_llm_provider`,
    `deps.get_dish_store`, `deps.get_profile_store`, or `deps.get_intake_store`.
    Only `deps.get_now` is pinned to `NOW` for deterministic staleness checks.
    """
    client_db = mongomock.MongoClient().zaad
    monkeypatch.setattr(stores, "get_db", lambda: client_db)
    monkeypatch.setattr(db_mod, "get_db", lambda: client_db)
    stores.ensure_indexes()

    monkeypatch.setattr(settings, "jwt_secret", TEST_JWT_SECRET)
    monkeypatch.setattr(settings, "llm_provider", "none")
    monkeypatch.setattr(settings, "gemini_api_key", "")

    _seed_dishes()

    prev_overrides = dict(app.dependency_overrides)
    app.dependency_overrides.clear()
    app.dependency_overrides[deps.get_now] = lambda: NOW
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(prev_overrides)


# ---- 1. Production JWT authentication ----

def test_aria_message_rejects_missing_bearer_token(api_client):
    r = api_client.post("/aria/message", json=BODY_EN)
    assert r.status_code == 401
    assert r.json()["detail"] == "Not authenticated"


@pytest.mark.parametrize(
    "bad_token",
    [
        "not-a-jwt-token",
        jwt.encode(
            {"sub": "user-dairy", "iat": int(time.time()), "exp": int(time.time()) + 3600},
            "wrong-signing-secret-that-is-32-bytes-long",
            algorithm=auth.ALGORITHM,
        ),
        jwt.encode(
            {"iat": int(time.time()), "exp": int(time.time()) + 3600},
            TEST_JWT_SECRET,
            algorithm=auth.ALGORITHM,
        ),
        jwt.encode(
            {"sub": "user-dairy", "iat": int(time.time()) - 7200, "exp": int(time.time()) - 3600},
            TEST_JWT_SECRET,
            algorithm=auth.ALGORITHM,
        ),
    ],
)
def test_aria_message_rejects_invalid_and_expired_bearer_tokens(api_client, bad_token):
    r = api_client.post(
        "/aria/message",
        json=BODY_EN,
        headers={"Authorization": f"Bearer {bad_token}"},
    )
    assert r.status_code == 401


def test_aria_message_valid_jwt_resolves_and_isolates_two_users(api_client):
    _seed_profile("user-dairy", ["dairy"])
    _seed_profile("user-nuts", ["nuts"], calorie_goal=2200, diet_type="maintenance")

    r_dairy = api_client.post("/aria/message", json=BODY_EN, headers=_auth_header("user-dairy"))
    r_nuts = api_client.post("/aria/message", json=BODY_EN, headers=_auth_header("user-nuts"))

    assert r_dairy.status_code == 200
    assert r_nuts.status_code == 200

    dairy_ids = [c["dishId"] for c in r_dairy.json()["dishCards"]]
    nuts_ids = [c["dishId"] for c in r_nuts.json()["dishCards"]]

    assert dairy_ids == ["tikka"]
    assert sorted(nuts_ids) == ["biryani", "tikka"]
    for forbidden in ("kheer", "kebab_trace", "stale_chaat"):
        assert forbidden not in dairy_ids
        assert forbidden not in nuts_ids


# ---- 2. Real provider-disabled fallback (deps.get_llm_provider unmocked) ----

@pytest.mark.parametrize("provider_setting", ["none", "", "unknown_provider"])
@pytest.mark.parametrize("language,body", [("en", BODY_EN), ("ur", BODY_UR)])
def test_aria_message_real_provider_disabled_returns_deterministic_fallback(
    api_client, monkeypatch, caplog, provider_setting, language, body
):
    _seed_profile("user-dairy", ["dairy"], language=language)
    monkeypatch.setattr(settings, "llm_provider", provider_setting)

    with caplog.at_level(logging.INFO, logger="zaad.aria.fallback"):
        r = api_client.post("/aria/message", json=body, headers=_auth_header("user-dairy"))

    assert r.status_code == 200
    payload = r.json()
    assert set(payload.keys()) == {"reply", "dishCards"}
    assert payload["reply"] == service.T.REPLY[language]["with_dishes"]

    card_ids = [c["dishId"] for c in payload["dishCards"]]
    assert card_ids == ["tikka"]

    # Independently confirm every returned card is Guardian SAFE via real StoreDishes
    rules = deps.get_rules()
    engine_profile = {"allergens": ["dairy"]}
    for cid in card_ids:
        dish = deps.StoreDishes().get(cid)
        assert dish is not None
        assert guardian_result(dish, engine_profile, rules, NOW)["status"] == "SAFE"

    log_text = " ".join(rec.getMessage() for rec in caplog.records)
    assert "reason=unavailable" in log_text
    assert "user-dairy" not in log_text
    assert body["message"] not in log_text


# ---- 3. Production profile/store wiring (profile_complete=False & missing profile) ----

@pytest.mark.parametrize("language,body", [("en", BODY_EN), ("ur", BODY_UR)])
def test_aria_message_incomplete_profile_fails_closed_through_real_stores(api_client, language, body):
    _seed_profile("user-incomplete", ["dairy"], profile_complete=False, language=language)

    r = api_client.post("/aria/message", json=body, headers=_auth_header("user-incomplete"))

    assert r.status_code == 200
    assert r.json() == {
        "reply": service.T.REPLY[language]["no_dishes"],
        "dishCards": [],
    }


def test_aria_message_missing_profile_fails_closed_through_real_stores(api_client):
    r = api_client.post("/aria/message", json=BODY_EN, headers=_auth_header("user-no-profile"))

    assert r.status_code == 200
    assert r.json() == {
        "reply": service.T.REPLY["en"]["no_dishes"],
        "dishCards": [],
    }
