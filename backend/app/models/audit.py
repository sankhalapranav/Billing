from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import TimestampedBase


class AuditLog(TimestampedBase):
    """A plain, append-only trail of who-did-what-when for the handful of
    actions brief §3.2 actually calls out as needing one -- staff/role/
    membership changes, invitations, and owner-level configuration (GST
    registration, Settings). Never used for routine reads, and never
    relied on for anything functional (nothing re-derives state from
    it) -- purely so an owner can answer "who changed this" later.
    business_id is nullable only for the one action that happens before
    a business exists at all (registering it); every other row is
    scoped and only ever queried scoped (see businesses.py's own
    audit-log endpoint). created_at (from TimestampedBase) already
    records when the row was written; occurred_at exists separately only
    so a caller could backdate an entry if that's ever needed, and
    defaults to the same moment."""

    __tablename__ = "audit_logs"

    business_id: Mapped[int | None] = mapped_column(ForeignKey("businesses.id"), nullable=True, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String)
    detail: Mapped[str | None] = mapped_column(String, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
