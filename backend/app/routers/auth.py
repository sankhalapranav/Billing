from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.schemas import ChangePasswordIn, LoginIn, UserOut
from app.services.auth import (
    SESSION_COOKIE_NAME,
    create_session,
    delete_session,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def current_user(request: Request) -> User:
    """The auth middleware (app/main.py) already resolved and attached the
    user for every protected route before the handler runs -- this just
    hands it back, so a 401 for a missing/expired session is raised in
    exactly one place, not re-implemented per endpoint."""
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(401, "Not authenticated")
    return user


@router.post("/login", response_model=UserOut)
def login(payload: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Incorrect username or password")
    session = create_session(db, user)
    response.set_cookie(
        SESSION_COOKIE_NAME,
        session.token,
        httponly=True,
        samesite="lax",
        max_age=30 * 24 * 3600,
        path="/",
    )
    return user


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        delete_session(db, token)
    response.delete_cookie(SESSION_COOKIE_NAME, path="/")
    return {"ok": True}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@router.put("/change-password")
def change_password(payload: ChangePasswordIn, current: User = Depends(current_user), db: Session = Depends(get_db)):
    # `current` came off the auth middleware's own (already-closed) DB
    # session -- mutating it directly and committing *this* endpoint's
    # session would silently no-op, since db never saw that object. Load
    # it fresh in this session instead.
    user = db.get(User, current.id)
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    if len(payload.new_password) < 6:
        raise HTTPException(400, "New password must be at least 6 characters")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"ok": True}
