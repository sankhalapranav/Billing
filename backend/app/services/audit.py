"""One place that writes AuditLog rows (brief §3.2's "audit logs for
important changes") -- callers never construct the model directly, so
every entry goes through the same shape and every call site stays a
one-liner."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.models import AuditLog


def log_action(db: Session, business_id: int | None, user_id: int | None, action: str, detail: str | None = None) -> None:
    db.add(
        AuditLog(
            business_id=business_id,
            user_id=user_id,
            action=action,
            detail=detail,
            occurred_at=datetime.utcnow(),
        )
    )
