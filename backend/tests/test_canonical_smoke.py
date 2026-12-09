"""End-to-end canonical backend smoke test (mongomock only).

Covers: register -> log in -> save profile -> list menu -> get dish ->
check allergy -> evaluate intake -> confirm intake.
"""
from datetime import datetime, timezone
from pathlib import Path

from app.api import deps
from app.main import app
from scripts.seed_dishes import seed

STAGING_SEED_FILE = Path(__file__).resolve().parents[1] / "seed" / "dishes.staging-test.json"
NOW = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)


def test_canonical_backend_end_to_end_smoke(api):
    seed(STAGING_SEED_FILE)
    app.dependency_overrides[deps.get_now] = lambda: NOW
    try:
        # 1. Register
        reg = api.post(
            "/auth/register",
            json={"email": "smoke@example.com", "password": "smoke-test-password"},
        )
        assert reg.status_code == 201
        assert reg.json()["profileComplete"] is False

        # 2. Log in
        login = api.post(
            "/auth/login",
            json={"email": "smoke@example.com", "password": "smoke-test-password"},
        )
        assert login.status_code == 200
        token = login.json()["token"]
        assert token
        headers = {"Authorization": f"Bearer {token}"}

        # 3. Save profile
        prof = api.put(
            "/profile",
            json={
                "allergenIds": ["dairy"],
                "calorieGoal": 1800,
                "dietType": "maintenance",
                "language": "en",
            },
            headers=headers,
        )
        assert prof.status_code == 200
        assert prof.json()["profileComplete"] is True

        # 4. List menu
        menu = api.get("/menu", headers=headers)
        assert menu.status_code == 200
        dish_ids = [d["id"] for d in menu.json()["dishes"]]
        assert "test-slice-rice-bowl" in dish_ids
        assert "test-slice-yogurt-curry" in dish_ids

        # 5. Get dish
        dish = api.get("/dishes/test-slice-rice-bowl", headers=headers)
        assert dish.status_code == 200
        assert dish.json()["nutrition"]["caloriesKcal"] == 450

        # 6. Check allergy (SAFE dish and DANGER dish)
        safe = api.post(
            "/allergy/check",
            json={"dishId": "test-slice-rice-bowl"},
            headers=headers,
        )
        assert safe.status_code == 200
        assert safe.json()["status"] == "SAFE"

        danger = api.post(
            "/allergy/check",
            json={"dishId": "test-slice-yogurt-curry"},
            headers=headers,
        )
        assert danger.status_code == 200
        assert danger.json()["status"] == "DANGER"
        assert danger.json()["blocked"] is True

        # 7. Evaluate intake
        ev = api.post(
            "/intake/evaluate",
            json={"dishId": "test-slice-rice-bowl"},
            headers=headers,
        )
        assert ev.status_code == 200
        assert ev.json()["status"] == "FITS"
        assert ev.json()["remaining"] == 1800
        assert ev.json()["remainingAfter"] == 1350

        # 8. Confirm intake (and verify idempotency)
        confirm = api.post(
            "/intake/confirm",
            json={"dishId": "test-slice-rice-bowl", "idempotencyKey": "smoke-k1"},
            headers=headers,
        )
        assert confirm.status_code == 200
        assert confirm.json()["applied"] is True
        assert confirm.json()["consumedTotal"] == 450
        assert confirm.json()["remaining"] == 1350

        confirm_dup = api.post(
            "/intake/confirm",
            json={"dishId": "test-slice-rice-bowl", "idempotencyKey": "smoke-k1"},
            headers=headers,
        )
        assert confirm_dup.status_code == 200
        assert confirm_dup.json()["applied"] is False
        assert confirm_dup.json()["consumedTotal"] == 450
    finally:
        app.dependency_overrides.clear()
