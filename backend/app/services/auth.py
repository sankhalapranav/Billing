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

from sqlalchemy.orm import Session

from app.models import User, UserSession

PBKDF2_ITERATIONS = 260_000
SESSION_COOKIE_NAME = "session_token"
SESSION_LIFETIME_DAYS = 30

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
