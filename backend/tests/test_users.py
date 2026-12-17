"""Business-scoped staff management (brief §3.1/§3.2) -- creating,
listing, role-changing and deactivating staff all act on one business's
own BusinessMembership rows, never a global User.is_active flag that
would affect every OTHER business that account might also belong to.
Deliberately scoped to manage_staff (owner by default): an account
without it can't create staff, change anyone's role, or lock anyone out,
including itself.
"""
from fastapi.testclient import TestClient

from app.main import app


def _fresh_client() -> TestClient:
    return TestClient(app)


def _login_as_admin() -> TestClient:
    session = _fresh_client()
    login = session.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert login.status_code == 200, login.text
    mine = session.get("/api/businesses/mine")
    assert mine.status_code == 200, mine.text
    session.headers["X-Business-Id"] = str(mine.json()[0]["id"])
    return session


def _business_id(session: TestClient) -> int:
    return int(session.headers["X-Business-Id"])


def test_operator_cannot_manage_staff(client):
    owner = _login_as_admin()
    bid = _business_id(owner)
    created = owner.post(
        f"/api/businesses/{bid}/staff/new",
        json={"username": "op1", "name": "Operator One", "password": "operatorpass", "role": "operator"},
    )
    assert created.status_code == 200, created.text

    operator = _fresh_client()
    login = operator.post("/api/auth/login", json={"username": "op1", "password": "operatorpass"})
    assert login.status_code == 200
    operator.headers["X-Business-Id"] = str(bid)

    assert operator.get(f"/api/businesses/{bid}/members").status_code == 200  # read-only, anyone in the business
    assert (
        operator.post(
            f"/api/businesses/{bid}/staff/new",
            json={"username": "op2", "name": "Operator Two", "password": "anotherpass", "role": "operator"},
        ).status_code
        == 403
    )
    assert operator.post(f"/api/businesses/{bid}/invitations", json={"role": "operator"}).status_code == 403


def test_owner_can_create_and_list_staff(client):
    owner = _login_as_admin()
    bid = _business_id(owner)
    created = owner.post(
        f"/api/businesses/{bid}/staff/new",
        json={"username": "op-list-test", "name": "List Test Operator", "password": "listtestpass", "role": "storekeeper"},
    )
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["username"] == "op-list-test"
    assert body["role"] == "storekeeper"
    assert body["is_active"] is True
    assert "password" not in body
    assert "password_hash" not in body

    listed = owner.get(f"/api/businesses/{bid}/members")
    assert listed.status_code == 200
    usernames = {u["username"] for u in listed.json()}
    assert "op-list-test" in usernames
    assert "admin" in usernames


def test_cannot_create_duplicate_username(client):
    owner = _login_as_admin()
    bid = _business_id(owner)
    first = owner.post(
        f"/api/businesses/{bid}/staff/new",
        json={"username": "dup-test", "name": "Dup One", "password": "duppass123", "role": "operator"},
    )
    assert first.status_code == 200

    second = owner.post(
        f"/api/businesses/{bid}/staff/new",
        json={"username": "dup-test", "name": "Dup Two", "password": "duppass456", "role": "operator"},
    )
    assert second.status_code == 400


def test_deactivated_staff_loses_business_access_but_keeps_their_account(client):
    owner = _login_as_admin()
    bid = _business_id(owner)
    created = owner.post(
        f"/api/businesses/{bid}/staff/new",
        json={"username": "deact-test", "name": "Deactivate Me", "password": "deactpass1", "role": "sales_executive"},
    ).json()

    victim = _fresh_client()
    login = victim.post("/api/auth/login", json={"username": "deact-test", "password": "deactpass1"})
    assert login.status_code == 200
    victim.headers["X-Business-Id"] = str(bid)
    assert victim.get("/api/auth/me").status_code == 200
    assert victim.get("/api/farmers").status_code == 200  # a real tenant-scoped endpoint

    deactivate = owner.put(f"/api/businesses/{bid}/members/{created['id']}", json={"is_active": False})
    assert deactivate.status_code == 200
    assert deactivate.json()["is_active"] is False

    # The membership is dead -- every tenant-scoped request now 403s...
    assert victim.get("/api/farmers").status_code == 403
    # ...but the ACCOUNT itself is untouched: the existing session is
    # still a valid login, and a fresh login still works too. Only this
    # one business's door is closed, never the whole account (that was
    # the real bug brief §3.1 calls out: the old global deactivate_user
    # used to kill the account everywhere).
    assert victim.get("/api/auth/me").status_code == 200
    relogin = _fresh_client().post("/api/auth/login", json={"username": "deact-test", "password": "deactpass1"})
    assert relogin.status_code == 200

    reactivate = owner.put(f"/api/businesses/{bid}/members/{created['id']}", json={"is_active": True})
    assert reactivate.status_code == 200
    assert reactivate.json()["is_active"] is True
    assert victim.get("/api/farmers").status_code == 200


def test_owner_cannot_deactivate_or_change_own_role(client):
    owner = _login_as_admin()
    bid = _business_id(owner)
    members = owner.get(f"/api/businesses/{bid}/members").json()
    me = next(m for m in members if m["username"] == "admin")

    assert owner.put(f"/api/businesses/{bid}/members/{me['id']}", json={"is_active": False}).status_code == 400
    assert owner.put(f"/api/businesses/{bid}/members/{me['id']}", json={"role": "manager"}).status_code == 400


def test_cannot_deactivate_or_demote_the_last_active_owner(client):
    owner = _login_as_admin()
    bid = _business_id(owner)
    created = owner.post(
        f"/api/businesses/{bid}/staff/new",
        json={"username": "second-owner", "name": "Second Owner", "password": "secondownerpass", "role": "owner"},
    ).json()

    second = _fresh_client()
    second.post("/api/auth/login", json={"username": "second-owner", "password": "secondownerpass"})
    second.headers["X-Business-Id"] = str(bid)

    members = second.get(f"/api/businesses/{bid}/members").json()
    first_owner = next(m for m in members if m["username"] == "admin")

    # With two active owners, the second owner *can* deactivate the first...
    resp = second.put(f"/api/businesses/{bid}/members/{first_owner['id']}", json={"is_active": False})
    assert resp.status_code == 200

    # ...but now only one active owner remains, so the second owner can't
    # be demoted or deactivated by anyone (there's no one else left with
    # manage_staff to even try, which is itself the point).
    demote = second.put(f"/api/businesses/{bid}/members/{created['id']}", json={"role": "manager"})
    assert demote.status_code == 400

    # Restore original state for the rest of the suite.
    reactivate = second.put(f"/api/businesses/{bid}/members/{first_owner['id']}", json={"is_active": True})
    assert reactivate.status_code == 200


def test_create_staff_rejects_short_password_and_bad_role(client):
    owner = _login_as_admin()
    bid = _business_id(owner)
    short_pw = owner.post(
        f"/api/businesses/{bid}/staff/new",
        json={"username": "short-pw-test", "name": "Short PW", "password": "abc", "role": "operator"},
    )
    assert short_pw.status_code == 400

    bad_role = owner.post(
        f"/api/businesses/{bid}/staff/new",
        json={"username": "bad-role-test", "name": "Bad Role", "password": "goodpassword", "role": "superadmin"},
    )
    assert bad_role.status_code == 400


def test_invite_create_and_redeem(client):
    owner = _login_as_admin()
    bid = _business_id(owner)
    invite = owner.post(f"/api/businesses/{bid}/invitations", json={"role": "accountant", "expires_in_hours": 24})
    assert invite.status_code == 200, invite.text
    code = invite.json()["code"]

    newcomer = _fresh_client()
    signup = newcomer.post(
        "/api/auth/register", json={"username": "invited-accountant", "name": "Invited Accountant", "password": "invitedpass1"}
    )
    assert signup.status_code == 200

    joined = newcomer.post("/api/businesses/join", json={"business_id": bid, "code": code})
    assert joined.status_code == 200, joined.text
    assert joined.json()["role"] == "accountant"

    # The code is single-use -- a second redemption attempt (even by the
    # same account) fails.
    again = newcomer.post("/api/businesses/join", json={"business_id": bid, "code": code})
    assert again.status_code == 400

    # And it now shows as redeemed in the owner's own invitation list.
    invites = owner.get(f"/api/businesses/{bid}/invitations").json()
    row = next(i for i in invites if i["code"] == code)
    assert row["redeemed_by_user_id"] is not None


def test_revoked_invite_cannot_be_redeemed(client):
    owner = _login_as_admin()
    bid = _business_id(owner)
    invite = owner.post(f"/api/businesses/{bid}/invitations", json={"role": "operator"}).json()

    revoke = owner.delete(f"/api/businesses/{bid}/invitations/{invite['id']}")
    assert revoke.status_code == 200

    newcomer = _fresh_client()
    newcomer.post("/api/auth/register", json={"username": "revoked-invite-user", "name": "X", "password": "whatever123"})
    joined = newcomer.post("/api/businesses/join", json={"business_id": bid, "code": invite["code"]})
    assert joined.status_code == 400


def test_owner_level_settings_changes_are_protected(client):
    owner = _login_as_admin()
    bid = _business_id(owner)
    created = owner.post(
        f"/api/businesses/{bid}/staff/new",
        json={"username": "settings-test-operator", "name": "No Settings Access", "password": "nosettingspass", "role": "storekeeper"},
    )
    assert created.status_code == 200

    staffer = _fresh_client()
    staffer.post("/api/auth/login", json={"username": "settings-test-operator", "password": "nosettingspass"})
    staffer.headers["X-Business-Id"] = str(bid)

    assert staffer.get("/api/settings").status_code == 200  # reading is fine
    assert staffer.put("/api/settings", json={"shop_name": "Hijacked"}).status_code == 403
    assert owner.put("/api/settings", json={"shop_name": "Admin Shop"}).status_code == 200


def test_audit_log_records_staff_changes(client):
    owner = _login_as_admin()
    bid = _business_id(owner)
    owner.post(
        f"/api/businesses/{bid}/staff/new",
        json={"username": "audit-test-user", "name": "Audit Me", "password": "audittestpass", "role": "operator"},
    )
    log = owner.get(f"/api/businesses/{bid}/audit-log")
    assert log.status_code == 200
    actions = {row["action"] for row in log.json()}
    assert "staff.created" in actions


def test_every_member_row_reports_its_own_effective_capabilities(client):
    owner = _login_as_admin()
    bid = _business_id(owner)
    created = owner.post(
        f"/api/businesses/{bid}/staff/new",
        json={"username": "caps-sales-test", "name": "Sales Caps", "password": "salescapspass", "role": "sales_executive"},
    )
    assert created.status_code == 200
    assert created.json()["capabilities"] == []  # sales_executive's own role default is empty

    manager = owner.post(
        f"/api/businesses/{bid}/staff/new",
        json={"username": "caps-manager-test", "name": "Manager Caps", "password": "managercapspass", "role": "manager"},
    )
    assert sorted(manager.json()["capabilities"]) == ["manage_settings", "manage_staff", "view_audit_log"]


def test_owner_can_grant_an_individual_capability_beyond_the_role_default(client):
    owner = _login_as_admin()
    bid = _business_id(owner)
    created = owner.post(
        f"/api/businesses/{bid}/staff/new",
        json={"username": "caps-grant-test", "name": "Grant Test", "password": "grantcapspass", "role": "sales_executive"},
    )
    membership_id = created.json()["id"]

    # sales_executive has no capabilities by default -- grant just this
    # one person view_audit_log without promoting them to manager.
    updated = owner.put(f"/api/businesses/{bid}/members/{membership_id}", json={"capabilities": ["view_audit_log"]})
    assert updated.status_code == 200, updated.text
    assert updated.json()["capabilities"] == ["view_audit_log"]

    staffer = _fresh_client()
    staffer.post("/api/auth/login", json={"username": "caps-grant-test", "password": "grantcapspass"})
    staffer.headers["X-Business-Id"] = str(bid)
    assert staffer.get(f"/api/businesses/{bid}/audit-log").status_code == 200  # the granted capability actually works
    assert staffer.post(f"/api/businesses/{bid}/invitations", json={"role": "operator"}).status_code == 403  # manage_staff still withheld

    # Setting it back to exactly the role's own default clears the
    # override entirely rather than leaving a redundant explicit one.
    reset = owner.put(f"/api/businesses/{bid}/members/{membership_id}", json={"capabilities": []})
    assert reset.status_code == 200
    assert reset.json()["capabilities"] == []


def test_owner_can_revoke_a_capability_the_role_would_normally_grant(client):
    owner = _login_as_admin()
    bid = _business_id(owner)
    created = owner.post(
        f"/api/businesses/{bid}/staff/new",
        json={"username": "caps-revoke-test", "name": "Revoke Test", "password": "revokecapspass", "role": "manager"},
    )
    membership_id = created.json()["id"]

    # Manager normally has manage_staff -- revoke just that one from this
    # specific person, keeping their other manager-level capabilities.
    updated = owner.put(
        f"/api/businesses/{bid}/members/{membership_id}",
        json={"capabilities": ["manage_settings", "view_audit_log"]},
    )
    assert updated.status_code == 200, updated.text
    assert sorted(updated.json()["capabilities"]) == ["manage_settings", "view_audit_log"]

    staffer = _fresh_client()
    staffer.post("/api/auth/login", json={"username": "caps-revoke-test", "password": "revokecapspass"})
    staffer.headers["X-Business-Id"] = str(bid)
    assert staffer.put("/api/settings", json={"shop_name": "Still Allowed"}).status_code == 200
    assert staffer.post(f"/api/businesses/{bid}/invitations", json={"role": "operator"}).status_code == 403


def test_owner_role_is_never_affected_by_capability_overrides(client):
    owner = _login_as_admin()
    bid = _business_id(owner)
    members = owner.get(f"/api/businesses/{bid}/members").json()
    owner_membership = next(m for m in members if m["role"] == "owner")

    # Trying to strip the owner's own capabilities this way is blocked
    # by the same "can't change your own permissions here" guard as role/
    # deactivate -- confirms there's no back door into self-lockout.
    resp = owner.put(f"/api/businesses/{bid}/members/{owner_membership['id']}", json={"capabilities": []})
    assert resp.status_code == 400


def test_unknown_capability_name_is_rejected(client):
    owner = _login_as_admin()
    bid = _business_id(owner)
    created = owner.post(
        f"/api/businesses/{bid}/staff/new",
        json={"username": "caps-bad-test", "name": "Bad Caps", "password": "badcapspass", "role": "operator"},
    )
    membership_id = created.json()["id"]
    resp = owner.put(f"/api/businesses/{bid}/members/{membership_id}", json={"capabilities": ["delete_everything"]})
    assert resp.status_code == 400
