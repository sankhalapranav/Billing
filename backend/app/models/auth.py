from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import TimestampedBase


class User(TimestampedBase):
    __tablename__ = "users"

    username: Mapped[str] = mapped_column(String, unique=True)
    name: Mapped[str] = mapped_column(String)
    password_hash: Mapped[str] = mapped_column(String)
    role: Mapped[str] = mapped_column(String, default="operator")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # App-wide, cross-business reviewer for the manufacturer master
    # (app/routers/manufacturer_requests.py) -- deliberately separate from
    # any BusinessMembership role, which only ever grants access within
    # one business. Never settable through any API; only ever set here,
    # in the database, by whoever operates this installation.
    is_superadmin: Mapped[bool] = mapped_column(Boolean, default=False)
    # The signed-in user's own profile photo -- same "bytes in the
    # database, not a file on disk" pattern as Settings.logo_data (see
    # its own comment for why: the cloud deployment's filesystem is wiped
    # on every restart/redeploy). Shown in the header/profile dropdown;
    # falls back to the user's initials when absent, never a broken
    # image or someone else's photo.
    photo_path: Mapped[str | None] = mapped_column(String, nullable=True)
    photo_data: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    photo_content_type: Mapped[str | None] = mapped_column(String, nullable=True)


class UserSession(TimestampedBase):
    """A logged-in browser session -- DB-backed (not in-memory) so a
    restart doesn't silently sign everyone out. token is the opaque
    value the session cookie carries; expires_at is checked on every
    request, never trusted from the cookie alone."""

    __tablename__ = "user_sessions"

    token: Mapped[str] = mapped_column(String, unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[datetime] = mapped_column(DateTime)
