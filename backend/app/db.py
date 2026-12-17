import logging
import os
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

logger = logging.getLogger(__name__)

DB_PATH = Path(os.environ.get("PUSHKAR_DB_PATH", Path(__file__).resolve().parent.parent / "pushkar.db"))

# DATABASE_URL (set by Render, pointing at a Neon Postgres database) takes
# over entirely when present -- this is the one shared cloud database both
# the desktop app and the Android app now talk to, replacing the earlier
# "a SQLite file on the shop's own PC" design. Nothing here changes for
# local dev/tests, which never set this and keep using the SQLite file
# exactly as before.
#
# Normalized to the psycopg (v3) driver regardless of which scheme the
# provider's own dashboard hands out (postgres:// is a common older short
# form; some tools still write plain postgresql://, which SQLAlchemy would
# otherwise try to open with psycopg2 -- not installed here, see
# requirements.txt) -- this project only ever installs psycopg, so every
# Postgres URL has to resolve to that same driver.
_raw_database_url = os.environ.get("DATABASE_URL")
if _raw_database_url:
    DATABASE_URL = _raw_database_url.replace("postgres://", "postgresql+psycopg://", 1).replace(
        "postgresql://", "postgresql+psycopg://", 1
    )
    IS_SQLITE = False
else:
    DATABASE_URL = f"sqlite:///{DB_PATH}"
    IS_SQLITE = True


engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if IS_SQLITE else {})


if IS_SQLITE:
    # Postgres enforces foreign keys by default already -- this pragma is
    # specifically a SQLite quirk (off by default per-connection) with no
    # equivalent needed, or valid, on the cloud database.
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# A fixed, arbitrary bigint key for this app's own startup-migration
# critical section -- pg_advisory_lock() accepts any bigint; this one
# carries no other meaning beyond "nobody else in this database should
# be running the schema-mutating parts of startup at the same time,
# wait your turn." Render can start more than one instance against the
# same Neon/Postgres database at once (a redeploy overlapping with the
# previous instance still shutting down, or more than one web
# instance/worker) -- without this, two processes running
# run_light_migrations()/backfill_default_business() concurrently could
# race on the same ALTER TABLE/DROP CONSTRAINT/ADD COLUMN statements
# (one finding a column or constraint "missing", starting to add it,
# while the other -- having inspected the schema a moment earlier, also
# before the first one's change was visible -- tries the exact same
# thing and gets a real, transient "already exists"/"does not exist"
# error instead of the clean no-op idempotency these migrations are
# otherwise designed to guarantee).
_STARTUP_MIGRATION_LOCK_KEY = 872341001


@contextmanager
def startup_migration_lock():
    """Serializes the schema-mutating part of FastAPI's own startup
    lifespan (app/main.py) across however many processes/instances are
    starting up against the same database at once. A no-op on SQLite --
    that's always exactly one local file read by one process in this
    app's own desktop/test usage, never actually raced the way a shared
    cloud Postgres database can be.

    Uses the SESSION-level pg_advisory_lock()/pg_advisory_unlock() pair
    (not the transaction-scoped pg_advisory_xact_lock()), held on a
    connection kept open for this whole context manager's body and
    explicitly released in `finally` -- the lock has to span every
    statement in the startup sequence, including several separate
    commits, not just one transaction. A crashed/killed process still
    releases it (Postgres drops session-level advisory locks when the
    owning backend connection itself closes), so a startup that fails
    partway through can never leave the lock held forever."""
    if IS_SQLITE:
        yield
        return
    conn = engine.connect()
    try:
        conn.execute(text("SELECT pg_advisory_lock(:key)"), {"key": _STARTUP_MIGRATION_LOCK_KEY})
        conn.commit()
        yield
    finally:
        conn.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": _STARTUP_MIGRATION_LOCK_KEY})
        conn.commit()
        conn.close()


def run_light_migrations() -> None:
    """Add columns that exist on the ORM models but not yet in an existing
    database file. There is no Alembic in this project - a DB created by an
    older version of the code is brought up to date here instead, since
    Base.metadata.create_all() only creates missing tables, never alters
    existing ones.

    `ALTER TABLE ADD COLUMN` never carries a DEFAULT here (SQLite would
    reject a NOT NULL column added without one to a table that already has
    rows), so every pre-existing row gets SQL NULL in the new column --
    regardless of whatever Python-side `default=` the model declares. A
    model default is normally only applied by SQLAlchemy when *inserting*
    a new row through the ORM, never to rows that already existed before
    the column did. Left alone, that NULL silently reads back as `None`,
    which is a real, previously-shipped bug for `User.is_active` (falsy,
    so `if not user.is_active` on a NULL locked out every pre-existing
    account, including the seeded admin, the moment this migration first
    ran against their database) -- so any column with a plain scalar
    default is explicitly backfilled on the existing rows right after
    it's added.
    """
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if table.name not in existing_tables:
                continue
            existing_columns = {col["name"] for col in inspector.get_columns(table.name)}
            for column in table.columns:
                if column.name in existing_columns:
                    continue
                ddl_type = column.type.compile(dialect=engine.dialect)
                conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{column.name}" {ddl_type}'))
                logger.info("migrated: added column %s.%s", table.name, column.name)

                default = column.default
                if default is not None and not default.is_callable and not default.is_sequence:
                    conn.execute(
                        text(f'UPDATE "{table.name}" SET "{column.name}" = :default WHERE "{column.name}" IS NULL'),
                        {"default": default.arg},
                    )
                    logger.info(
                        "migrated: backfilled %s.%s = %r on existing rows", table.name, column.name, default.arg
                    )
