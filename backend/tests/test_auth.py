"""Every /api/* route requires a session cookie (app/main.py's
require_session middleware) except /api/health, /api/auth/login and
/api/auth/logout. These tests use a fresh, never-logged-in TestClient
(not the shared `client` fixture, which logs in once for the rest of the
suite) specifically to exercise the unauthenticated paths.
"""
from fastapi.testclient import TestClient

from app.main import app


def _fresh_client() -> TestClient:
    return TestClient(app)


def test_unauthenticated_request_is_rejected(client):
    anon = _fresh_client()
    resp = anon.get("/api/farmers")
    assert resp.status_code == 401


def test_session_cookie_is_not_secure_by_default(client):
    """This app is set up to run over plain HTTP locally (README "Running
    it") -- a cookie marked Secure is silently dropped by the browser
    over HTTP, which would make login impossible. PUSHKAR_SECURE_COOKIES
    turns it on for a real HTTPS deployment; unset (the default here),
    the cookie must not carry the Secure attribute."""
    anon = _fresh_client()
    resp = anon.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    set_cookie = resp.headers.get("set-cookie", "")
    assert "session_token=" in set_cookie
    assert "Secure" not in set_cookie


def test_health_check_needs_no_session(client):
    anon = _fresh_client()
    resp = anon.get("/api/health")
    assert resp.status_code == 200


def test_login_with_wrong_password_is_rejected(client):
    anon = _fresh_client()
    resp = anon.post("/api/auth/login", json={"username": "admin", "password": "wrong-password"})
    assert resp.status_code == 401
    # And no session cookie should have been granted for the failed attempt.
    assert anon.get("/api/farmers").status_code == 401


def test_login_then_me_then_logout(client):
    session = _fresh_client()
    login = session.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert login.status_code == 200
    assert login.json()["username"] == "admin"

    me = session.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["role"] == "owner"

    # Now authenticated, ordinary routes work too.
    assert session.get("/api/farmers").status_code == 200

    logout = session.post("/api/auth/logout")
    assert logout.status_code == 200

    # And the session is genuinely gone -- not just the cookie cleared client-side.
    assert session.get("/api/farmers").status_code == 401


def test_change_password_requires_correct_current_password(client):
    session = _fresh_client()
    session.post("/api/auth/login", json={"username": "admin", "password": "admin123"})

    wrong = session.put("/api/auth/change-password", json={"current_password": "not-it", "new_password": "newpass123"})
    assert wrong.status_code == 400

    ok = session.put("/api/auth/change-password", json={"current_password": "admin123", "new_password": "newpass123"})
    assert ok.status_code == 200

    # Old password no longer works from a fresh login attempt...
    stale = _fresh_client().post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert stale.status_code == 401
    # ...but the new one does.
    fresh = _fresh_client().post("/api/auth/login", json={"username": "admin", "password": "newpass123"})
    assert fresh.status_code == 200

    # Restore the well-known password so the rest of the suite (and any
    # other test file re-logging in) isn't affected by this test's change.
    session.put("/api/auth/change-password", json={"current_password": "newpass123", "new_password": "admin123"})


def test_default_admin_password_is_flagged_until_changed(client):
    # The seeded "admin123" is public (it's in this project's own README
    # on a public repo) -- login/register/me all surface whether the
    # signed-in account still uses it, so the frontend can nudge a real
    # customer to change it (see layout/SetupBanner.tsx).
    session = _fresh_client()
    login = session.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert login.json()["has_default_password"] is True
    assert session.get("/api/auth/me").json()["has_default_password"] is True

    session.put("/api/auth/change-password", json={"current_password": "admin123", "new_password": "a-real-password"})
    assert session.get("/api/auth/me").json()["has_default_password"] is False

    # Restore it so the rest of the suite isn't affected.
    session.put("/api/auth/change-password", json={"current_password": "a-real-password", "new_password": "admin123"})


def test_a_freshly_registered_account_is_never_flagged(client):
    # Only the seeded "admin" username is ever checked against the known
    # default -- a brand new self-signup account picked its own password,
    # so there's nothing to compare it against.
    session = _fresh_client()
    resp = session.post(
        "/api/auth/register", json={"username": "not-the-default-admin", "name": "Someone", "password": "admin123"}
    )
    assert resp.status_code == 200
    assert resp.json()["has_default_password"] is False
