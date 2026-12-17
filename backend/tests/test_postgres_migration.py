"""Real-PostgreSQL regression test for a genuine production incident:

FastAPI's own startup lifespan crashed on every Render deploy with:

    psycopg.errors.DependentObjectsStillExist: cannot drop index
    scheme_settings_scheme_id_key because constraint
    scheme_settings_scheme_id_key on table scheme_settings requires it.

A column-level `unique=True` on Postgres always creates a *named UNIQUE
CONSTRAINT*, and that constraint owns a backing index of the same
default name -- the index is not a separate, independently-droppable
object. `_drop_stale_scheme_settings_index` (and the near-identical
`_drop_stale_single_column_unique` it shares its logic with, used for
the seven document-number columns) used to try `DROP INDEX IF EXISTS`
on that index BEFORE dropping the constraint that owns it, which
Postgres categorically refuses. Fixed by dropping the constraint first
(which removes its backing index as part of the same statement).

None of this is reachable by SQLite at all -- that dialect takes a
completely different code path (rebuild the whole table from the
current model) -- so test_migrations.py's own SQLite coverage proves
nothing about this bug or its fix. This needs a REAL Postgres server.

Skipped automatically wherever no local PostgreSQL test server is
reachable at TEST_PG_URL below (this sandbox has one running locally,
started and owned by this session specifically to test this fix --
see the final report for exactly how; CI/other machines may not have
one, and this module degrades to a clean skip rather than a hard
failure when that's the case)."""
import threading
import time

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from app.services.tenancy import _drop_stale_scheme_settings_index, backfill_default_business

TEST_PG_URL = "postgresql+psycopg://pushkar_test:pushkar_test_pw@localhost:5432/pushkar_test"


def _pg_available() -> bool:
    try:
        engine = create_engine(TEST_PG_URL)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        engine.dispose()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _pg_available(), reason="no local PostgreSQL test server reachable at TEST_PG_URL")


def _fresh_pg_engine():
    """A clean slate for every test -- drops every table this app's own
    models know about (not just scheme_settings/businesses), so no
    leftover row or table from one test can affect the next one sharing
    the same long-lived local database."""
    from app.models import Base

    engine = create_engine(TEST_PG_URL)
    Base.metadata.drop_all(engine)
    return engine


def _create_old_schema(engine, *, full_app_schema: bool = False) -> None:
    """The exact pre-migration production shape: business_id already
    added (an earlier run_light_migrations already ran against this
    database), scheme_id still unique on its own -- Postgres names that
    constraint (and its backing index) scheme_settings_scheme_id_key by
    its own default convention, the exact name in the production error.

    full_app_schema=True additionally creates every OTHER table from
    the CURRENT models first (businesses included, with every column
    it has today) -- for tests that exercise the real call chain
    (backfill_default_business), which touches those other tables too
    and needs them in their current, fully-migrated shape; a real
    production database has them that way, only scheme_settings itself
    is old. The simpler tests below only care about scheme_settings
    itself and a minimal businesses table to satisfy its FK."""
    if full_app_schema:
        from app.models import Base

        Base.metadata.create_all(engine)
        with engine.begin() as conn:
            conn.execute(text("DROP TABLE scheme_settings"))
    else:
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE businesses (id SERIAL PRIMARY KEY, name VARCHAR)"))

    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE scheme_settings (
                    id SERIAL PRIMARY KEY,
                    created_at TIMESTAMP,
                    updated_at TIMESTAMP,
                    business_id INTEGER,
                    scheme_id INTEGER UNIQUE,
                    hsn_no VARCHAR,
                    financial_year VARCHAR,
                    jurisdiction_town VARCHAR,
                    cgst_pct FLOAT,
                    sgst_pct FLOAT
                )
                """
            )
        )


def test_old_unique_constraint_exists_before_migration():
    engine = _fresh_pg_engine()
    try:
        _create_old_schema(engine)
        inspector = inspect(engine)
        names = {c["name"] for c in inspector.get_unique_constraints("scheme_settings")}
        assert "scheme_settings_scheme_id_key" in names
    finally:
        engine.dispose()


def test_migration_replaces_old_constraint_with_composite_and_preserves_rows_and_business_links():
    engine = _fresh_pg_engine()
    try:
        _create_old_schema(engine)
        session = Session(bind=engine)
        try:
            # Seed two real businesses and one scheme_settings row each,
            # exactly the shape production data has.
            b1 = session.execute(text("INSERT INTO businesses (name) VALUES ('Biz One') RETURNING id")).scalar()
            b2 = session.execute(text("INSERT INTO businesses (name) VALUES ('Biz Two') RETURNING id")).scalar()
            session.execute(
                text(
                    "INSERT INTO scheme_settings (created_at, updated_at, business_id, scheme_id, cgst_pct, sgst_pct) "
                    "VALUES (now(), now(), :bid, 1, 2.5, 2.5)"
                ),
                {"bid": b1},
            )
            session.execute(
                text(
                    "INSERT INTO scheme_settings (created_at, updated_at, business_id, scheme_id, cgst_pct, sgst_pct) "
                    "VALUES (now(), now(), :bid, 2, 2.5, 2.5)"
                ),
                {"bid": b2},
            )
            session.commit()

            # This is the exact call that crashed Render's startup
            # (app/main.py's lifespan -> backfill_default_business ->
            # this). Must not raise.
            _drop_stale_scheme_settings_index(session)

            inspector = inspect(engine)
            constraints = {c["name"]: c.get("column_names") for c in inspector.get_unique_constraints("scheme_settings")}
            # The old global constraint (and its backing index, the
            # same object) is gone...
            assert "scheme_settings_scheme_id_key" not in constraints
            # ...replaced by the composite one the current model
            # actually declares (models/schemes.py's own __table_args__).
            assert constraints.get("uq_scheme_settings_business_scheme") == ["business_id", "scheme_id"]

            # Existing rows survived, business links intact -- nothing
            # was deleted or reassigned.
            rows = session.execute(text("SELECT business_id, scheme_id FROM scheme_settings ORDER BY scheme_id")).all()
            assert rows == [(b1, 1), (b2, 2)]

            # The actual point of the fix: a second business can now
            # have its own settings row for the SAME scheme_id, which
            # the old global constraint would have rejected outright.
            session.execute(
                text(
                    "INSERT INTO scheme_settings (created_at, updated_at, business_id, scheme_id, cgst_pct, sgst_pct) "
                    "VALUES (now(), now(), :bid, 1, 2.5, 2.5)"
                ),
                {"bid": b2},
            )
            session.commit()
        finally:
            session.close()
    finally:
        engine.dispose()


def test_migration_is_idempotent_running_twice_succeeds():
    engine = _fresh_pg_engine()
    try:
        _create_old_schema(engine)
        session = Session(bind=engine)
        try:
            _drop_stale_scheme_settings_index(session)
            # Second call against an already-migrated database: a clean
            # no-op, not an error -- and must not create a duplicate
            # composite constraint.
            _drop_stale_scheme_settings_index(session)

            inspector = inspect(engine)
            composite_count = sum(
                1
                for c in inspector.get_unique_constraints("scheme_settings")
                if (c.get("column_names") or []) == ["business_id", "scheme_id"]
            )
            assert composite_count == 1
        finally:
            session.close()
    finally:
        engine.dispose()


def test_migration_on_an_already_migrated_database_is_a_clean_noop():
    """A database that never carried the old constraint at all -- e.g.
    a brand new install, whose scheme_settings table was created fresh
    from the current model -- must not be touched."""
    engine = _fresh_pg_engine()
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE businesses (id SERIAL PRIMARY KEY, name VARCHAR)"))
            conn.execute(
                text(
                    """
                    CREATE TABLE scheme_settings (
                        id SERIAL PRIMARY KEY,
                        created_at TIMESTAMP,
                        updated_at TIMESTAMP,
                        business_id INTEGER,
                        scheme_id INTEGER,
                        hsn_no VARCHAR,
                        financial_year VARCHAR,
                        jurisdiction_town VARCHAR,
                        cgst_pct FLOAT,
                        sgst_pct FLOAT,
                        CONSTRAINT uq_scheme_settings_business_scheme UNIQUE (business_id, scheme_id)
                    )
                    """
                )
            )
        session = Session(bind=engine)
        try:
            _drop_stale_scheme_settings_index(session)  # must not raise, must not duplicate
            inspector = inspect(engine)
            names = [c["name"] for c in inspector.get_unique_constraints("scheme_settings")]
            assert names.count("uq_scheme_settings_business_scheme") == 1
        finally:
            session.close()
    finally:
        engine.dispose()


def test_application_startup_sequence_succeeds_against_the_old_schema():
    """Not just the inner helper in isolation -- the actual call chain
    app/main.py's lifespan makes (backfill_default_business, whose
    first line is the fix this module is testing) against a database
    shaped like a real pre-migration production deploy: every other
    table already exists (as create_all would have made them), but
    scheme_settings/businesses still carry the old, pre-multi-business
    shape."""
    engine = _fresh_pg_engine()
    try:
        _create_old_schema(engine, full_app_schema=True)

        session = Session(bind=engine)
        try:
            backfill_default_business(session)  # must not raise
        finally:
            session.close()

        # Running the whole startup sequence a second time (the next
        # deploy, or a second instance starting around the same time)
        # must also succeed cleanly.
        session2 = Session(bind=engine)
        try:
            backfill_default_business(session2)
        finally:
            session2.close()
    finally:
        engine.dispose()


def test_concurrent_startup_migrations_are_serialized_by_the_advisory_lock(monkeypatch):
    """Two Render instances starting at once against the same database
    -- simulated here as two threads, each on its own real connection,
    both entering app.db.startup_migration_lock() and racing to run
    the same migration. Proven to actually serialize (not just "happen
    not to crash this one time") by recording each thread's enter/exit
    time and asserting the two critical sections never overlap."""
    import app.db as db_module

    engine = _fresh_pg_engine()
    original_engine = db_module.engine
    original_is_sqlite = db_module.IS_SQLITE
    db_module.engine = engine
    db_module.IS_SQLITE = False
    try:
        _create_old_schema(engine)

        intervals: list[tuple[float, float]] = []
        lock = threading.Lock()
        errors: list[Exception] = []

        def worker():
            try:
                with db_module.startup_migration_lock():
                    start = time.monotonic()
                    session = Session(bind=engine)
                    try:
                        _drop_stale_scheme_settings_index(session)
                        # A small deliberate pause while still holding the
                        # lock -- long enough that, without real mutual
                        # exclusion, the other thread's own critical
                        # section would almost certainly start before
                        # this one ends.
                        time.sleep(0.3)
                    finally:
                        session.close()
                    end = time.monotonic()
                with lock:
                    intervals.append((start, end))
            except Exception as exc:  # pragma: no cover - surfaced via errors list
                errors.append(exc)

        threads = [threading.Thread(target=worker) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10)

        assert not errors, f"worker thread(s) raised: {errors}"
        assert len(intervals) == 2
        (s1, e1), (s2, e2) = intervals
        # Non-overlapping, in either order -- the whole point of the lock.
        assert e1 <= s2 or e2 <= s1, f"critical sections overlapped: {intervals}"

        # And the migration itself still only ran its real effect once:
        # exactly one composite constraint, no duplicates from the race.
        inspector = inspect(engine)
        composite_count = sum(
            1
            for c in inspector.get_unique_constraints("scheme_settings")
            if (c.get("column_names") or []) == ["business_id", "scheme_id"]
        )
        assert composite_count == 1
    finally:
        db_module.engine = original_engine
        db_module.IS_SQLITE = original_is_sqlite
        engine.dispose()
