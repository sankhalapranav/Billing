from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class TimestampedBase(Base):
    __abstract__ = True

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class TenantBase(TimestampedBase):
    """Base for every table one business owns (farmers, quotations,
    stock, ...) -- see MULTI_BUSINESS_GUIDE.md for the full table list
    and why a handful of tables (location/crop/scheme reference data,
    users, and pure child rows always reached through a parent's own id)
    are deliberately NOT tenant-scoped.

    Nullable, not NOT NULL: this column is added to tables that may
    already hold rows (an existing single-shop install), and this
    project's schema-upgrade mechanism (app/db.py::run_light_migrations)
    can only ever ADD a column, never retrofit one to NOT NULL on a
    table that already has data -- SQLite rejects a NOT NULL ADD COLUMN
    without a default on a non-empty table, and backfilling first would
    need its own migration step anyway. app/services/tenancy.py's
    `backfill_default_business` runs that backfill once, right after
    this column is added, for exactly this reason. Every application
    code path that creates a new row must still always set it; nullable
    here is a migration-safety concession, not a license to skip it."""

    __abstract__ = True

    business_id: Mapped[int | None] = mapped_column(
        ForeignKey("businesses.id"), nullable=True, index=True
    )
