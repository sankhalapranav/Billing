from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.schemas import ChangePasswordIn, LoginIn, MeOut, UserRegisterIn
from app.services.auth import (
    SECURE_COOKIES,
    SESSION_COOKIE_NAME,
    create_session,
    delete_session,
    has_default_password,
    hash_password,
    resolve_session_token,
    verify_password,
)
from app.services.image_validation import validate_and_read_image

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
        photo_path=user.photo_path,
        has_default_password=has_default_password(user),
        is_superadmin=user.is_superadmin,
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
    # Was cookie-only -- silently never deleted the session row for the
    # Android app, which authenticates with Authorization: Bearer, not a
    # cookie (see resolve_session_token's own docstring). Every such
    # "logout" left that same token valid against every endpoint for the
    # rest of its 30-day lifetime.
    token = resolve_session_token(request)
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


@router.get("/me/photo")
def get_my_photo(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Serves the signed-in user's own profile photo bytes -- same
    stored-in-the-database pattern as Settings.logo_data (see that
    model's comment for why), used by the header/profile dropdown."""
    current = db.get(User, user.id)
    if not current.photo_data:
        raise HTTPException(404, "No photo uploaded")
    return Response(content=current.photo_data, media_type=current.photo_content_type or "application/octet-stream")


@router.post("/me/photo", response_model=MeOut)
def upload_my_photo(file: UploadFile, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Replaces the signed-in user's own profile photo -- a user only
    ever has one, just like a shop's logo (app/routers/settings.py)."""
    suffix = "." + file.filename.rsplit(".", 1)[-1].lower() if file.filename and "." in file.filename else ""
    data = validate_and_read_image(file, what="Photo")

    current = db.get(User, user.id)
    current.photo_path = f"user_photo{suffix}"
    current.photo_data = data
    current.photo_content_type = file.content_type
    db.commit()
    db.refresh(current)
    return _me_out(current)


@router.delete("/me/photo", response_model=MeOut)
def remove_my_photo(user: User = Depends(current_user), db: Session = Depends(get_db)):
    current = db.get(User, user.id)
    current.photo_path = None
    current.photo_data = None
    current.photo_content_type = None
    db.commit()
    db.refresh(current)
    return _me_out(current)


#  Staff management (create account, list, activate/deactivate) used to
#  live here as a flat, owner-only, system-WIDE operation -- GET
#  /auth/users returned literally every User row with no business
#  filter at all, and deactivate/activate flipped a global User.is_active
#  that would just as well have locked someone out of every OTHER
#  business they belonged to. Brief §3.1 ("resolve the global Settings
#  -> Users issue: creating a user must establish the appropriate
#  BusinessMembership") is exactly this bug. The business-scoped
#  replacements now live in app/routers/businesses.py: POST
#  .../staff/new (create account + membership together), POST
#  .../staff (attach an existing account), PUT .../members/{id} (role
#  change / activate / deactivate -- a membership, never the account),
#  GET .../members, plus the invitation endpoints for someone who isn't
#  onboarded yet at all.
