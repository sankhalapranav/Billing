"""Multi-business foundation: resolving which business a request acts
on, and the one-time migration that gives every pre-existing row (from
back when this was a single-shop install) a real business to belong to.

See MULTI_BUSINESS_GUIDE.md for the full picture -- this module is the
two load-bearing pieces: `backfill_default_business` (run once, at
startup, by app/db.py) and `get_active_business` (the per-request
dependency every tenant-scoped router uses).
"""
from __future__ import annotations

import logging

from fastapi import Depends, HTTPException, Request
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Business, BusinessMembership, User

logger = logging.getLogger(__name__)

ACTIVE_BUSINESS_HEADER = "x-business-id"

# Every table that opted into tenant scoping (app/models/base.py's
# TenantBase) carries a `business_id` column -- found by inspecting the
# live schema rather than hand-maintaining a table list here, so a model
# that switches to/from TenantBase later can't silently fall out of sync
# with this migration.
def _tenant_table_names(db: Session) -> list[str]:
    inspector = inspect(db.get_bind())
    names = []
    for table_name in inspector.get_table_names():
        if table_name in ("businesses", "business_memberships"):
            continue
        columns = {col["name"] for col in inspector.get_columns(table_name)}
        if "business_id" in columns:
            names.append(table_name)
    return names


def _has_stale_single_column_unique(inspector, table_name: str, column_name: str) -> bool:
    for index in inspector.get_indexes(table_name):
        if index.get("unique") and (index.get("column_names") or []) == [column_name]:
            return True
    for constraint in inspector.get_unique_constraints(table_name):
        if (constraint.get("column_names") or []) == [column_name]:
            return True
    return False


def _drop_stale_single_column_unique(
    db: Session,
    model,
    column_name: str,
    composite_columns: tuple[str, ...] | None = None,
    composite_name: str | None = None,
) -> None:
    """Several columns across this app (scheme_settings.scheme_id, and
    the seven document-number columns -- quotation_number,
    invoice_number, bill_number, challan_number, file_number,
    voucher_number, note_number) used to be unique=True on their own --
    one row/sequence shared GLOBALLY across every business -- and now
    have a composite (business_id, <column>) unique constraint instead
    (see each model's own __table_args__ comment for why: a second
    business hitting the old constraint was rejected outright, or had
    its own document numbering silently continue another business's
    sequence). An already-deployed database still physically carries
    the old single-column constraint until this runs; it's a no-op on
    one that never had it (a fresh install) or has already been
    migrated, so this is checked and done unconditionally every
    startup, not gated behind any one-time flag.

    PRODUCTION INCIDENT this fixed: on Postgres, a column-level
    unique=True always creates a *named UNIQUE CONSTRAINT*, and that
    constraint OWNS a backing index of the same default name (Postgres's
    own "<table>_<column>_key" convention) -- the index is not a
    separate, independently-droppable object. An earlier version of
    this function tried `DROP INDEX IF EXISTS` on that index BEFORE
    dropping the constraint, which Postgres categorically refuses
    (psycopg.errors.DependentObjectsStillExist: "constraint ... requires
    it") -- the index can only go away by dropping the constraint that
    owns it, and the constraint always has to go first. That crashed
    FastAPI's own startup lifespan on every Render deploy, since this
    runs unconditionally before the app can serve a single request.
    Fixed by reordering: constraints are dropped first (which removes
    their backing index as part of the same statement), and only then
    does a defensive, freshly-re-inspected pass look for any genuinely
    *standalone* unique index with no backing constraint -- a shape this
    project's own DDL has never actually produced for this situation on
    Postgres, but cheap to also handle safely rather than assume away."""
    table_name = model.__tablename__
    composite_columns = composite_columns or ("business_id", column_name)
    composite_name = composite_name or f"uq_{table_name}_business_number"

    inspector = inspect(db.get_bind())
    if table_name not in inspector.get_table_names():
        return
    if not _has_stale_single_column_unique(inspector, table_name, column_name):
        return

    if db.get_bind().dialect.name == "sqlite":
        # SQLite has no ALTER TABLE ... DROP CONSTRAINT/INDEX for a
        # column-level UNIQUE baked into the table definition itself --
        # the only way to actually remove it is the documented "rebuild"
        # procedure: create a new table from the model's current (already
        # correct, composite-constraint) definition, copy every row
        # across, then swap it in.
        table = model.__table__
        conn = db.connection()
        db.execute(text(f"ALTER TABLE {table_name} RENAME TO {table_name}_old"))
        # SQLite carries every index on the table over unchanged across
        # the rename above -- it does NOT rename the index itself, only
        # what it points at. Any index the model's own table.create()
        # below would (re)create under the same name -- e.g.
        # ix_<table>_business_id, added by run_light_migrations alongside
        # the business_id column itself on any existing desktop/SQLite
        # install upgrading into multi-business support -- is therefore
        # still sitting on {table_name}_old under that exact name right
        # now, and table.create() would collide with it
        # (sqlite3.OperationalError: index ... already exists). Reproduced
        # and confirmed against a real pre-migration SQLite file: dropping
        # these by name first is safe, since {table_name}_old itself is
        # dropped a few lines below anyway.
        for index in table.indexes:
            db.execute(text(f'DROP INDEX IF EXISTS "{index.name}"'))
        table.create(conn)
        columns = ", ".join(c.name for c in table.columns)
        db.execute(text(f"INSERT INTO {table_name} ({columns}) SELECT {columns} FROM {table_name}_old"))
        db.execute(text(f"DROP TABLE {table_name}_old"))
        db.commit()
        logger.info("rebuilt %s (SQLite) to drop its stale single-column unique constraint on %s", table_name, column_name)
        return

    # Postgres from here on. Constraints FIRST -- see this function's own
    # docstring for exactly why the order matters. `IF EXISTS` makes a
    # second, concurrent, or re-run call a safe no-op rather than an
    # error (app/main.py's own lifespan also wraps the whole startup
    # migration sequence in a Postgres advisory lock -- belt and braces
    # against two Render instances racing here, not a substitute for it).
    for constraint in inspector.get_unique_constraints(table_name):
        cols = constraint.get("column_names") or []
        name = constraint.get("name")
        if cols == [column_name] and name:
            db.execute(text(f'ALTER TABLE {table_name} DROP CONSTRAINT IF EXISTS "{name}"'))
            logger.info("dropped stale single-column unique constraint %s on %s", name, table_name)

    # Re-inspected fresh, after the constraint drop above, so an index
    # that drop already removed reads back as gone -- this never
    # re-attempts the same DependentObjectsStillExist failure on what's
    # actually the same object the loop above just handled. Only a
    # genuinely freestanding unique index with no backing constraint
    # (not a shape this project's own models have ever produced here)
    # would still show up at this point.
    fresh_inspector = inspect(db.get_bind())
    for index in fresh_inspector.get_indexes(table_name):
        cols = index.get("column_names") or []
        name = index.get("name")
        if index.get("unique") and cols == [column_name] and name:
            db.execute(text(f'DROP INDEX IF EXISTS "{name}"'))
            logger.info("dropped stale standalone unique index %s on %s", name, table_name)

    composite_cols_sql = ", ".join(composite_columns)
    already_has_composite = any(
        (c.get("column_names") or []) == list(composite_columns)
        for c in inspect(db.get_bind()).get_unique_constraints(table_name)
    )
    if not already_has_composite:
        db.execute(
            text(f'ALTER TABLE {table_name} ADD CONSTRAINT "{composite_name}" UNIQUE ({composite_cols_sql})')
        )
        logger.info("added composite unique constraint %s on %s(%s)", composite_name, table_name, composite_cols_sql)
    db.commit()


def _drop_stale_scheme_settings_index(db: Session) -> None:
    from app.models import SchemeSettings

    _drop_stale_single_column_unique(
        db,
        SchemeSettings,
        "scheme_id",
        composite_columns=("business_id", "scheme_id"),
        composite_name="uq_scheme_settings_business_scheme",
    )


def _fix_stale_global_document_number_uniques(db: Session) -> None:
    from app.models import CashSale, CreditDebitNote, DeliveryChallan, Invoice, Quotation, SchemeFile, Voucher

    for model, column_name in [
        (Quotation, "quotation_number"),
        (Invoice, "invoice_number"),
        (CashSale, "bill_number"),
        (DeliveryChallan, "challan_number"),
        (SchemeFile, "file_number"),
        (Voucher, "voucher_number"),
        (CreditDebitNote, "note_number"),
    ]:
        _drop_stale_single_column_unique(db, model, column_name)


def backfill_default_business(db: Session) -> None:
    """Runs every startup, right after run_light_migrations() adds the
    new (nullable) business_id columns and the businesses/
    business_memberships tables.

    The schema fix (_drop_stale_scheme_settings_index) runs every time,
    unconditionally -- it's a pure, idempotent schema check with nothing
    to lose by re-checking it, and gating it behind "no Business exists
    yet" would mean a database that already has its one business (from
    an earlier run, before this fix existed) could never have it
    retried. The actual data backfill below stays one-time only: if a
    Business already exists, it's a no-op that never touches business_id
    on a row that might already belong to a real, deliberately-chosen
    business. Only a database with ZERO businesses (an upgrade from the
    single-tenant version of this app) gets the "Pushkar Irrigation"
    business created and every existing row handed to it, exactly
    once."""
    _drop_stale_scheme_settings_index(db)
    _fix_stale_global_document_number_uniques(db)

    if db.query(Business).first():
        return

    from app.models import Settings

    existing_settings = db.query(Settings).first()
    business = Business(
        name=(existing_settings.shop_name if existing_settings and existing_settings.shop_name else "Pushkar Irrigation"),
        mobile=existing_settings.mobile if existing_settings else None,
        address=existing_settings.address if existing_settings else None,
        gstin=existing_settings.gstin if existing_settings else None,
    )
    db.add(business)
    db.flush()  # need business.id below, before commit

    for user in db.query(User).all():
        db.add(BusinessMembership(business_id=business.id, user_id=user.id, role=user.role, is_active=user.is_active))

    for table_name in _tenant_table_names(db):
        db.execute(
            text(f'UPDATE "{table_name}" SET business_id = :bid WHERE business_id IS NULL'),
            {"bid": business.id},
        )

    db.commit()
    logger.info("multi-business backfill: created %r (id=%s), assigned all existing data to it", business.name, business.id)


def get_owned_company(db: Session, company_id: int, business: Business):
    """Raises 404 (never 403, so probing another business's company id
    doesn't even confirm existence) unless the given ManufacturingCompany
    belongs to the active business. Every router that hands a bare
    company_id into app/services/ledger.py's functions calls this first:
    ledger.py's own queries filter only by company_id, which is safe once
    the id is verified here (a ManufacturingCompany row belongs to
    exactly one business)."""
    from app.models import ManufacturingCompany

    company = db.get(ManufacturingCompany, company_id)
    if not company or company.business_id != business.id:
        raise HTTPException(404, "Company not found")
    return company


def get_active_business(request: Request, db: Session = Depends(get_db)) -> Business:
    """The business this request acts on. A client sends which one via
    the X-Business-Id header (set from whichever business the Business
    Switcher has active -- see frontend's BusinessContext); a client
    that hasn't been updated yet (an older Android/desktop build) sends
    none, so this falls back to the user's own single/first active
    membership, which is exactly correct for every install that only
    ever had the one business anyway. Always re-verifies membership
    against the DB -- never trusts a business id the frontend supplies
    without checking the user actually belongs to it (brief §3's own
    rule), so one business's data can never be reached by sending
    another's id."""
    user: User = request.state.user

    # Mirrors app/main.py's own token query-param fallback for the exact
    # same reason: a plain top-level navigation (window.open, an <img
    # src>, a print/PDF/CSV export link) can't attach a custom header,
    # only a cookie/URL -- those links append ?business_id=... instead.
    header_value = request.headers.get(ACTIVE_BUSINESS_HEADER) or request.query_params.get("business_id")
    membership_query = db.query(BusinessMembership).filter(
        BusinessMembership.user_id == user.id,
        BusinessMembership.is_active == True,  # noqa: E712
    )

    if header_value is not None:
        try:
            business_id = int(header_value)
        except ValueError:
            raise HTTPException(400, "Invalid X-Business-Id header")
        membership = membership_query.filter(BusinessMembership.business_id == business_id).first()
        if not membership:
            raise HTTPException(403, "You are not a member of this business")
    else:
        membership = membership_query.order_by(BusinessMembership.id).first()
        if not membership:
            raise HTTPException(403, "Your account doesn't belong to any business yet")

    business = db.get(Business, membership.business_id)
    if not business or not business.is_active:
        raise HTTPException(403, "This business is no longer active")
    request.state.business = business
    request.state.business_role = membership.role
    # Exposed so app.services.permissions.require_permission can read
    # this membership's own overrides without a second DB round trip.
    request.state.business_membership = membership
    return business
