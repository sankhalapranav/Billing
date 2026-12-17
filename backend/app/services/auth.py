"""Password hashing and session management -- stdlib only (no bcrypt/
passlib dependency). PBKDF2-HMAC-SHA256 with a random salt and 260,000
iterations (OWASP's current minimum recommendation for PBKDF2-SHA256) is
a legitimate, secure choice when a dedicated password-hashing library
isn't available, not a shortcut.

Sessions are DB-backed (UserSession), not in-memory, so a server restart
doesn't silently sign everyone out and a session survives across the
uvicorn reload used in development.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Request
from sqlalchemy.orm import Session

from app.models import User, UserSession

PBKDF2_ITERATIONS = 260_000
SESSION_COOKIE_NAME = "session_token"
SESSION_LIFETIME_DAYS = 30

# The one starter account (app/seed.py::_seed_admin_user) so the app is
# usable immediately after install -- a published, guessable credential
# since it's sitting in this project's own public source/README, so
# `has_default_password` below (surfaced to the frontend via
# GET /api/auth/me) drives a persistent nudge to change it, the same
# pattern as the blank shop_name banner.
SEEDED_ADMIN_USERNAME = "admin"
SEEDED_ADMIN_PASSWORD = "admin123"

# Off by default -- this app is set up to run over plain HTTP on a local
# network (see README "Running it"), and a cookie marked Secure is
# silently dropped by the browser over HTTP, which would make login
# impossible. Set PUSHKAR_SECURE_COOKIES=1 once this is actually served
# over HTTPS (a real domain + TLS, e.g. behind a reverse proxy) so the
# session cookie only ever travels encrypted.
SECURE_COOKIES = os.environ.get("PUSHKAR_SECURE_COOKIES", "").lower() in ("1", "true", "yes")


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ITERATIONS)
    return f"{salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, hex_digest = stored.split("$", 1)
    except ValueError:
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ITERATIONS)
    return hmac.compare_digest(candidate.hex(), hex_digest)


def has_default_password(user: User) -> bool:
    return user.username == SEEDED_ADMIN_USERNAME and verify_password(SEEDED_ADMIN_PASSWORD, user.password_hash)


def create_session(db: Session, user: User) -> UserSession:
    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=SESSION_LIFETIME_DAYS)
    session = UserSession(token=token, user_id=user.id, expires_at=expires_at)
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def get_user_for_token(db: Session, token: str) -> User | None:
    session = db.query(UserSession).filter(UserSession.token == token).first()
    if not session:
        return None
    if session.expires_at < datetime.now(timezone.utc).replace(tzinfo=None):
        db.delete(session)
        db.commit()
        return None
    user = db.get(User, session.user_id)
    # A deactivated account's existing sessions stop working immediately,
    # not just future logins -- otherwise "deactivate" would only block
    # the front door while every tab already open stays signed in.
    if user and not user.is_active:
        return None
    return user


def delete_session(db: Session, token: str) -> None:
    db.query(UserSession).filter(UserSession.token == token).delete()
    db.commit()


def resolve_session_token(request: Request) -> str | None:
    """The one place either a session's own owner should ever be looked
    up from a request -- shared by app/main.py's auth middleware and
    this module's own /api/auth/logout handler, which used to resolve
    the token itself but only ever checked the cookie. That silently
    broke logout on the Android app: it authenticates with
    `Authorization: Bearer <token>` (see main.py's own comment on why --
    no same-origin cookie to carry cross-origin over a plain-HTTP LAN
    connection), which the cookie-only check never looked at, so
    "logging out" on Android never actually deleted the session row --
    the same token kept working against every endpoint for the rest of
    its 30-day lifetime. Checked in the same order (cookie, then
    header, then query param) everywhere this is called, so a session
    always resolves the same way regardless of which endpoint asks."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        auth_header = request.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
    if not token:
        token = request.query_params.get("token")
    return token
