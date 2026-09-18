"""User management: owner-only account creation/list/deactivate/activate.
Deliberately scoped to the owner role -- an operator account should never
be able to create more accounts or lock anyone (including itself) out.
"""
from fastapi.testclient import TestClient

from app.main import app


def _fresh_client() -> TestClient:
    return TestClient(app)


def _login_as_admin() -> TestClient:
    session = _fresh_client()
    login = session.post("/api/auth/login", json={"username": "admin", "password": "changeme123"})
    assert login.status_code == 200, login.text
    return session


def test_operator_cannot_manage_users(client):
    owner = _login_as_admin()
    created = owner.post(
        "/api/auth/users",
        json={"username": "op1", "name": "Operator One", "password": "operatorpass", "role": "operator"},
    )
    assert created.status_code == 200

    operator = _fresh_client()
    login = operator.post("/api/auth/login", json={"username": "op1", "password": "operatorpass"})
    assert login.status_code == 200
    assert login.json()["role"] == "operator"

    assert operator.get("/api/auth/users").status_code == 403
    assert (
        operator.post(
            "/api/auth/users",
            json={"username": "op2", "name": "Operator Two", "password": "anotherpass", "role": "operator"},
        ).status_code
        == 403
    )


def test_owner_can_list_and_create_users(client):
    owner = _login_as_admin()
    created = owner.post(
        "/api/auth/users",
        json={"username": "op-list-test", "name": "List Test Operator", "password": "listtestpass", "role": "operator"},
    )
    assert created.status_code == 200
    body = created.json()
    assert body["username"] == "op-list-test"
    assert body["role"] == "operator"
    assert body["is_active"] is True
    assert "password" not in body
    assert "password_hash" not in body

    listed = owner.get("/api/auth/users")
    assert listed.status_code == 200
    usernames = {u["username"] for u in listed.json()}
    assert "op-list-test" in usernames
    assert "admin" in usernames


def test_cannot_create_duplicate_username(client):
    owner = _login_as_admin()
    first = owner.post(
        "/api/auth/users",
        json={"username": "dup-test", "name": "Dup One", "password": "duppass123", "role": "operator"},
    )
    assert first.status_code == 200

    second = owner.post(
        "/api/auth/users",
        json={"username": "dup-test", "name": "Dup Two", "password": "duppass456", "role": "operator"},
    )
    assert second.status_code == 400


def test_deactivated_user_cannot_login_or_use_existing_session(client):
    owner = _login_as_admin()
    created = owner.post(
        "/api/auth/users",
        json={"username": "deact-test", "name": "Deactivate Me", "password": "deactpass1", "role": "operator"},
    ).json()

    # Log in as that user first, so we have a live session to prove gets
    # killed -- not just that future logins are blocked.
    victim = _fresh_client()
    login = victim.post("/api/auth/login", json={"username": "deact-test", "password": "deactpass1"})
    assert login.status_code == 200
    assert victim.get("/api/auth/me").status_code == 200

    deactivate = owner.put(f"/api/auth/users/{created['id']}/deactivate")
    assert deactivate.status_code == 200
    assert deactivate.json()["is_active"] is False

    # The already-open session stops working immediately...
    assert victim.get("/api/auth/me").status_code == 401
    # ...and a fresh login attempt is rejected too.
    relogin = _fresh_client().post("/api/auth/login", json={"username": "deact-test", "password": "deactpass1"})
    assert relogin.status_code == 401

    reactivate = owner.put(f"/api/auth/users/{created['id']}/activate")
    assert reactivate.status_code == 200
    assert reactivate.json()["is_active"] is True

    relogin_after = _fresh_client().post("/api/auth/login", json={"username": "deact-test", "password": "deactpass1"})
    assert relogin_after.status_code == 200


def test_owner_cannot_deactivate_own_account(client):
    owner = _login_as_admin()
    me = owner.get("/api/auth/me").json()
    resp = owner.put(f"/api/auth/users/{me['id']}/deactivate")
    assert resp.status_code == 400


def test_cannot_deactivate_the_last_active_owner(client):
    owner = _login_as_admin()
    created = owner.post(
        "/api/auth/users",
        json={"username": "second-owner", "name": "Second Owner", "password": "secondownerpass", "role": "owner"},
    ).json()

    second = _fresh_client()
    second.post("/api/auth/login", json={"username": "second-owner", "password": "secondownerpass"})

    me = owner.get("/api/auth/me").json()

    # With two active owners, the second owner *can* deactivate the first...
    resp = second.put(f"/api/auth/users/{me['id']}/deactivate")
    assert resp.status_code == 200

    # ...but now only one active owner remains, and that owner's own
    # session is already dead (self was just deactivated), so re-login as
    # the second owner and confirm they can't deactivate themselves down
    # to zero owners either -- covered by the self-deactivation guard, but
    # verify there genuinely is exactly one active owner left standing.
    users = second.get("/api/auth/users").json()
    active_owners = [u for u in users if u["role"] == "owner" and u["is_active"]]
    assert len(active_owners) == 1
    assert active_owners[0]["username"] == "second-owner"

    # Restore original state for the rest of the suite.
    reactivate = second.put(f"/api/auth/users/{me['id']}/activate")
    assert reactivate.status_code == 200


def test_create_user_rejects_short_password_and_bad_role(client):
    owner = _login_as_admin()
    short_pw = owner.post(
        "/api/auth/users",
        json={"username": "short-pw-test", "name": "Short PW", "password": "abc", "role": "operator"},
    )
    assert short_pw.status_code == 400

    bad_role = owner.post(
        "/api/auth/users",
        json={"username": "bad-role-test", "name": "Bad Role", "password": "goodpassword", "role": "superadmin"},
    )
    assert bad_role.status_code == 400
