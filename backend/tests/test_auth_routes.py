from pymongo.errors import DuplicateKeyError

from app import stores

EMAIL = "sara@example.com"
PASSWORD = "correct-horse-battery"
GOOD_PROFILE = {
    "allergenIds": ["dairy", "nuts"],
    "calorieGoal": 2000,
    "dietType": "maintenance",
    "language": "en",
}


def register(api, email=EMAIL, password=PASSWORD):
    return api.post("/auth/register", json={"email": email, "password": password})


def field_codes(response):
    return {e["field"]: e["code"] for e in response.json()["fieldErrors"]}


def test_register_returns_201_token_and_incomplete_profile(api):
    r = register(api)
    assert r.status_code == 201
    assert r.json()["token"]
    assert r.json()["profileComplete"] is False


def test_register_duplicate_email_is_409_even_with_different_case(api):
    assert register(api).status_code == 201
    r = register(api, email="Sara@Example.com")
    assert r.status_code == 409
    assert r.json() == {
        "code": "email_taken",
        "message": "An account with this email already exists",
        "fieldErrors": [],
    }


def test_register_short_password_gives_field_error(api):
    r = register(api, password="short")
    assert r.status_code == 422
    assert field_codes(r) == {"password": "too_short"}


def test_register_bad_email_gives_field_error(api):
    r = register(api, email="not-an-email")
    assert r.status_code == 422
    assert field_codes(r) == {"email": "invalid_format"}


def test_password_is_stored_hashed(api, db):
    register(api)
    doc = db.users.find_one({"email": EMAIL})
    assert doc["password_hash"] != PASSWORD
    assert PASSWORD not in doc["password_hash"]
    assert "$" in doc["password_hash"]


def test_login_returns_token_and_incomplete_profile(api):
    register(api)
    r = api.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert r.status_code == 200
    assert r.json()["token"]
    assert r.json()["profileComplete"] is False


def test_login_wrong_password_and_unknown_email_look_the_same(api):
    register(api)
    wrong = api.post("/auth/login", json={"email": EMAIL, "password": "wrong-password"})
    unknown = api.post(
        "/auth/login", json={"email": "nobody@example.com", "password": PASSWORD}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert wrong.json()["code"] == "invalid_credentials"


def test_login_ignores_email_case(api):
    register(api)
    r = api.post("/auth/login", json={"email": "SARA@EXAMPLE.COM", "password": PASSWORD})
    assert r.status_code == 200


def test_login_reports_profile_complete_after_profile_saved(api):
    token = register(api).json()["token"]
    api.put("/profile", json=GOOD_PROFILE, headers={"Authorization": f"Bearer {token}"})
    r = api.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert r.json()["profileComplete"] is True


def test_google_login_503_when_client_id_not_configured(api, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "google_client_id", "")
    r = api.post("/auth/google", json={"credential": "x" * 30})
    assert r.status_code == 503
    assert r.json()["code"] == "google_auth_not_configured"


def test_google_login_creates_and_reuses_account(api, monkeypatch):
    from app import routes_auth
    from app.config import settings

    monkeypatch.setattr(settings, "google_client_id", "test-google-client.apps.googleusercontent.com")
    monkeypatch.setattr(
        routes_auth,
        "verify_google_id_token",
        lambda cred, cid: {"email": "google.diner@example.com", "name": "Google Diner"},
    )
    first = api.post("/auth/google", json={"credential": "valid-google-id-token-12345"})
    assert first.status_code == 200
    body = first.json()
    assert body["token"]
    assert body["profileComplete"] is False
    assert body["email"] == "google.diner@example.com"

    # Complete profile and verify subsequent Google login reports profileComplete=True
    api.put("/profile", json=GOOD_PROFILE, headers={"Authorization": f"Bearer {body['token']}"})
    second = api.post("/auth/google", json={"credential": "valid-google-id-token-12345"})
    assert second.status_code == 200
    assert second.json()["profileComplete"] is True


def test_register_handles_duplicate_key_race(api, monkeypatch):
    def boom(user):
        raise DuplicateKeyError("duplicate")

    monkeypatch.setattr(stores, "create_user", boom)
    r = register(api)
    assert r.status_code == 409
    assert r.json()["code"] == "email_taken"
