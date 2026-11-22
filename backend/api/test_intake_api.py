H1 = {"x-test-user": "p1"}  # goal 1800, weight_loss


def _today(c, h=H1):
    return c.get("/intake/today", headers=h).json()


def test_evaluate_does_not_change_intake(make_client):
    c = make_client()
    j = c.post("/intake/evaluate", json={"dishId": "d1"}, headers=H1).json()
    assert j["status"] == "FITS" and j["remaining"] == 1800 and j["remainingAfter"] == 1150
    assert _today(c)["consumedTotal"] == 0


def test_confirm_updates_and_is_idempotent(make_client):
    c = make_client()
    a = c.post("/intake/confirm", json={"dishId": "d1", "idempotencyKey": "k1"}, headers=H1).json()
    b = c.post("/intake/confirm", json={"dishId": "d1", "idempotencyKey": "k1"}, headers=H1).json()
    assert a["applied"] is True and b["applied"] is False
    assert b["consumedTotal"] == 650 and b["remaining"] == 1150 and len(b["entries"]) == 1


def test_over_budget_flag_after_confirms(make_client):
    c = make_client()
    c.post("/intake/confirm", json={"dishId": "d4", "idempotencyKey": "a"}, headers=H1)
    c.post("/intake/confirm", json={"dishId": "d1", "idempotencyKey": "b"}, headers=H1)  # 720 + 650 = 1370, 430 left
    j = c.post("/intake/evaluate", json={"dishId": "d4"}, headers=H1).json()
    assert j["status"] == "OVER_BUDGET" and j["remaining"] == 430 and "high_calorie" in j["flags"]


def test_undo(make_client):
    c = make_client()
    c.post("/intake/confirm", json={"dishId": "d1", "idempotencyKey": "k1"}, headers=H1)
    u = c.post("/intake/undo", json={"idempotencyKey": "k1"}, headers=H1).json()
    u2 = c.post("/intake/undo", json={"idempotencyKey": "k1"}, headers=H1).json()
    assert u["applied"] is True and u2["applied"] is False and u2["consumedTotal"] == 0


def test_users_are_separate(make_client):
    c = make_client()
    c.post("/intake/confirm", json={"dishId": "d1", "idempotencyKey": "k1"}, headers=H1)
    assert _today(c, {"x-test-user": "p2"})["consumedTotal"] == 0


def test_missing_goal_is_409_never_defaulted(make_client):
    c = make_client()
    assert c.get("/intake/today", headers={"x-test-user": "nogoal"}).status_code == 409
    assert c.get("/intake/today", headers={"x-test-user": "ghost"}).status_code == 409


def test_unknown_dish_404_and_bad_body_422(make_client):
    c = make_client()
    assert c.post("/intake/evaluate", json={"dishId": "zzz"}, headers=H1).status_code == 404
    assert c.post("/intake/confirm", json={"dishId": "d1"}, headers=H1).status_code == 422
    assert c.post("/intake/confirm", json={"dishId": "d1", "idempotencyKey": ""}, headers=H1).status_code == 422


def test_dish_without_calories_cannot_be_confirmed(make_client, monkeypatch):
    from backend.api import conftest
    monkeypatch.setitem(conftest.DISHES, "d9", {"id": "d9", "ingredients": ["x"], "updatedAt": "2026-11-20T00:00:00Z"})
    c = make_client()
    assert c.post("/intake/confirm", json={"dishId": "d9", "idempotencyKey": "k"}, headers=H1).status_code == 422
    assert c.post("/intake/evaluate", json={"dishId": "d9"}, headers=H1).json()["status"] == "UNAVAILABLE"
