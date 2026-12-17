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


def test_spa_index_html_is_never_cached_but_hashed_assets_are(client):
    """A stale copy of index.html in a long-lived browser profile (the
    Windows desktop app's own --user-data-dir, see desktop_app.py) is
    exactly the "can't see the latest changes" bug this exists to
    prevent -- it must always be revalidated. The hashed /assets/*
    files are the opposite: Vite names each one after its own content,
    so the same filename can safely be cached forever."""
    anon = _fresh_client()
    index_resp = anon.get("/")
    assert index_resp.status_code == 200
    assert index_resp.headers.get("cache-control") == "no-cache"

    import re

    match = re.search(r'src="/assets/(index-[\w.]+\.js)"', index_resp.text)
    assert match, "expected a hashed /assets/index-*.js reference in index.html"
    asset_resp = anon.get(f"/assets/{match.group(1)}")
    assert asset_resp.status_code == 200
    assert asset_resp.headers.get("cache-control") == "public, max-age=31536000, immutable"


def test_version_endpoint_needs_no_session_and_exposes_no_secrets(client):
    anon = _fresh_client()
    resp = anon.get("/api/version")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body.keys()) == {"version", "git_commit", "build_timestamp"}
    assert isinstance(body["version"], str) and body["version"]
    # No DATABASE_URL, no secret, nothing from a blanket os.environ dump --
    # just the three named, non-sensitive fields above.
    serialized = str(body)
    assert "postgres" not in serialized.lower()
    assert "secret" not in serialized.lower()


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


def test_login_response_includes_a_bearer_token(client):
    # The Android app has no browser-managed cookie jar to rely on (see
    # app/main.py's require_session) -- login must hand back the raw
    # session token in the response body so it has something to store and
    # send itself as Authorization: Bearer.
    session = _fresh_client()
    login = session.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert login.status_code == 200
    token = login.json()["token"]
    assert token and isinstance(token, str)

    # And /auth/me -- which never issues a new session -- doesn't echo one.
    assert session.get("/api/auth/me").json()["token"] is None


def test_bearer_token_authenticates_without_any_cookie(client):
    login = _fresh_client().post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    token = login.json()["token"]

    # A client that never saw the Set-Cookie header at all (exactly the
    # Android app's situation) can still authenticate using only the
    # token from the login body.
    anon = _fresh_client()
    resp = anon.get("/api/farmers", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert anon.cookies.get("session_token") is None


def test_bearer_token_is_case_insensitive_and_rejects_garbage(client):
    login = _fresh_client().post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    token = login.json()["token"]

    anon = _fresh_client()
    # "bearer" (lowercase scheme) must work the same as "Bearer".
    resp = anon.get("/api/farmers", headers={"Authorization": f"bearer {token}"})
    assert resp.status_code == 200

    bad = _fresh_client().get("/api/farmers", headers={"Authorization": "Bearer not-a-real-token"})
    assert bad.status_code == 401


def test_token_query_param_authenticates_a_plain_navigation(client):
    # Print/export links (window.open, see frontend's api.printUrl) can't
    # attach an Authorization header -- the Android app authenticates
    # those the same way a cookie-bearing one does, with ?token= instead.
    login = _fresh_client().post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    token = login.json()["token"]

    resp = _fresh_client().get(f"/api/farmers?token={token}")
    assert resp.status_code == 200

    bad = _fresh_client().get("/api/farmers?token=not-a-real-token")
    assert bad.status_code == 401


def test_logging_out_a_bearer_session_revokes_the_token(client):
    # Logged in through the normal cookie-bearing path (so the client's
    # own cookie jar holds the very token also returned in the body) --
    # logging out through that same client deletes the session row
    # server-side, which must kill the token everywhere, not just clear
    # the one browser's cookie.
    cookie_session = _fresh_client()
    login = cookie_session.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    token = login.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert _fresh_client().get("/api/farmers", headers=headers).status_code == 200

    cookie_session.post("/api/auth/logout")

    assert _fresh_client().get("/api/farmers", headers=headers).status_code == 401


def test_logging_out_with_only_a_bearer_header_revokes_the_token(client):
    # The real Android scenario, which the test above doesn't actually
    # cover: that one calls /api/auth/logout through the SAME client
    # that just logged in, so its cookie jar silently carries the token
    # too, and the old (buggy) cookie-only logout handler happened to
    # find it that way. A real Android client never has a cookie at all
    # -- it authenticates with nothing but Authorization: Bearer (see
    # app/main.py's require_session). Calling /api/auth/logout with
    # ONLY that header, from a client whose cookie jar has never seen
    # this token, must still actually delete the session server-side.
    login = _fresh_client().post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    token = login.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    bearer_only = _fresh_client()
    assert bearer_only.get("/api/farmers", headers=headers).status_code == 200

    logout = bearer_only.post("/api/auth/logout", headers=headers)
    assert logout.status_code == 200

    # The same token must now be dead everywhere, not just for this one
    # client -- a fresh client presenting it gets 401 too.
    assert _fresh_client().get("/api/farmers", headers=headers).status_code == 401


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
