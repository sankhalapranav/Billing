"""Public self-signup (POST /api/auth/register): a brand-new user can
create their own account straight from the Login screen -- no existing
session needed -- but only ever as an `operator`. Granting the owner
role stays an owner-only action (POST /auth/users, see test_users.py);
the signup form has no `role` field to request anything else with.
"""
from fastapi.testclient import TestClient

from app.main import app


def _fresh_client() -> TestClient:
    return TestClient(app)


def test_register_creates_account_and_logs_in_immediately(client):
    anon = _fresh_client()
    resp = anon.post(
        "/api/auth/register",
        json={"username": "new-walkup-user", "name": "New Walkup User", "password": "walkuppass1"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["username"] == "new-walkup-user"
    assert body["role"] == "operator"
    assert body["is_active"] is True

    # Registering also starts a real session -- no separate login step
    # needed, same as the contract POST /auth/login has.
    me = anon.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["username"] == "new-walkup-user"

    # And a fresh login with those same credentials works afterward too.
    relogin = _fresh_client().post(
        "/api/auth/login", json={"username": "new-walkup-user", "password": "walkuppass1"}
    )
    assert relogin.status_code == 200


def test_register_needs_no_existing_session(client):
    """Registration is reachable from the Login screen itself, before
    anyone is signed in -- it must not require an existing session, the
    same as /auth/login."""
    anon = _fresh_client()
    resp = anon.post(
        "/api/auth/register",
        json={"username": "no-session-signup", "name": "No Session Signup", "password": "nosessionpass"},
    )
    assert resp.status_code == 200


def test_register_cannot_grant_owner_role(client):
    """The signup payload has no `role` field at all -- confirms a
    self-registered account can never come out as anything but an
    operator, whatever extra fields a request tries to smuggle in."""
    anon = _fresh_client()
    resp = anon.post(
        "/api/auth/register",
        json={
            "username": "sneaky-owner-attempt",
            "name": "Sneaky",
            "password": "sneakypass1",
            "role": "owner",  # ignored -- UserRegisterIn has no such field
        },
    )
    assert resp.status_code == 200
    assert resp.json()["role"] == "operator"


def test_register_rejects_duplicate_username(client):
    anon = _fresh_client()
    first = anon.post(
        "/api/auth/register", json={"username": "dup-signup", "name": "First", "password": "duppassword1"}
    )
    assert first.status_code == 200

    second = _fresh_client().post(
        "/api/auth/register", json={"username": "dup-signup", "name": "Second", "password": "duppassword2"}
    )
    assert second.status_code == 400

    # And "admin" (the seeded account) can't be squatted on either.
    admin_squat = _fresh_client().post(
        "/api/auth/register", json={"username": "admin", "name": "Impersonator", "password": "whatever123"}
    )
    assert admin_squat.status_code == 400


def test_register_rejects_short_password(client):
    anon = _fresh_client()
    resp = anon.post(
        "/api/auth/register", json={"username": "short-pw-signup", "name": "Short", "password": "abc"}
    )
    assert resp.status_code == 400
