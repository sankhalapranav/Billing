import logging
import os
from pathlib import Path

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

logger = logging.getLogger(__name__)

DB_PATH = Path(os.environ.get("PUSHKAR_DB_PATH", Path(__file__).resolve().parent.parent / "pushkar.db"))
DATABASE_URL = f"sqlite:///{DB_PATH}"

# Farmer documents, 7/12 PDFs, presanction letters, and (once uploaded) a
# shop's own logo all land here. Every router that saves an upload must
# import this rather than computing its own `Path(__file__)`-relative
# default: in the frozen desktop build, a router module's __file__ lives
# inside PyInstaller's per-launch temp extraction folder, which is wiped
# on every restart -- a file saved there would silently vanish the next
# time the app opens, even though the DB row pointing at it (durably
# stored, see DB_PATH above) survives. desktop_app.py sets
# PUSHKAR_UPLOAD_DIR to a real persistent folder before app.main is ever
# imported, the same way it already does for PUSHKAR_DB_PATH.
UPLOAD_DIR = Path(os.environ.get("PUSHKAR_UPLOAD_DIR", Path(__file__).resolve().parent.parent / "uploads"))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})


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
