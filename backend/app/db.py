import logging
import os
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
