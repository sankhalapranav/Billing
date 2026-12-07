from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.schemas import ChangePasswordIn, LoginIn, MeOut, UserCreateIn, UserOut, UserRegisterIn
from app.services.auth import (
    SECURE_COOKIES,
    SESSION_COOKIE_NAME,
    create_session,
    delete_session,
    has_default_password,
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


def require_owner(user: User = Depends(current_user)) -> User:
    """User management is owner-only -- an operator account can't create
    more accounts or lock anyone out, including itself."""
    if user.role != "owner":
        raise HTTPException(403, "Only an owner account can manage users")
    return user


def _start_session(response: Response, db: Session, user: User) -> str:
    session = create_session(db, user)
    response.set_cookie(
        SESSION_COOKIE_NAME,
        session.token,
        httponly=True,
        samesite="lax",
        secure=SECURE_COOKIES,
        max_age=30 * 24 * 3600,
        path="/",
    )
    return session.token


def _me_out(user: User, token: str | None = None) -> MeOut:
    return MeOut(
        id=user.id,
        username=user.username,
        name=user.name,
        role=user.role,
        is_active=user.is_active,
        has_default_password=has_default_password(user),
        token=token,
    )


@router.post("/login", response_model=MeOut)
def login(payload: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Incorrect username or password")
    if not user.is_active:
        raise HTTPException(401, "Incorrect username or password")
    token = _start_session(response, db, user)
    return _me_out(user, token)


@router.post("/register", response_model=MeOut)
def register(payload: UserRegisterIn, response: Response, db: Session = Depends(get_db)):
    """Public self-signup -- anyone reaching the Login screen can create
    their own account (no session required, see PUBLIC_API_PATHS in
    app/main.py), but only ever as an `operator`: the `role` field simply
    doesn't exist on UserRegisterIn, so there's no way to request
    anything else here. Granting the owner role stays an owner-only
    action via Settings -> Users (POST /auth/users)."""
    if db.query(User).filter(User.username == payload.username).first():
        raise HTTPException(400, "That username is already taken")
    if len(payload.password) < 6:
        raise HTTPException(400, "Password must be at least 6 characters")
    user = User(
        username=payload.username,
        name=payload.name,
        password_hash=hash_password(payload.password),
        role="operator",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = _start_session(response, db, user)
    return _me_out(user, token)


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        delete_session(db, token)
    response.delete_cookie(SESSION_COOKIE_NAME, path="/", secure=SECURE_COOKIES, samesite="lax")
    return {"ok": True}


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(current_user)):
    return _me_out(user)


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


@router.get("/users", response_model=list[UserOut])
def list_users(owner: User = Depends(require_owner), db: Session = Depends(get_db)):
    return db.query(User).order_by(User.id).all()


@router.post("/users", response_model=UserOut)
def create_user(payload: UserCreateIn, owner: User = Depends(require_owner), db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == payload.username).first():
        raise HTTPException(400, "That username is already taken")
    if len(payload.password) < 6:
        raise HTTPException(400, "Password must be at least 6 characters")
    if payload.role not in ("owner", "operator"):
        raise HTTPException(400, "Role must be 'owner' or 'operator'")
    user = User(
        username=payload.username,
        name=payload.name,
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _other_active_owner_exists(db: Session, excluding_user_id: int) -> bool:
    return (
        db.query(User)
        .filter(User.role == "owner", User.is_active == True, User.id != excluding_user_id)  # noqa: E712
        .first()
        is not None
    )


@router.put("/users/{user_id}/deactivate", response_model=UserOut)
def deactivate_user(user_id: int, owner: User = Depends(require_owner), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "User not found")
    if user.id == owner.id:
        raise HTTPException(400, "You can't deactivate your own account")
    if user.role == "owner" and not _other_active_owner_exists(db, excluding_user_id=user.id):
        raise HTTPException(400, "Can't deactivate the last active owner account -- that would lock everyone out")
    user.is_active = False
    db.commit()
    db.refresh(user)
    return user


@router.put("/users/{user_id}/activate", response_model=UserOut)
def activate_user(user_id: int, owner: User = Depends(require_owner), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "User not found")
    user.is_active = True
    db.commit()
    db.refresh(user)
    return user
