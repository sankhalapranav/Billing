"""Regression test for a real bug: `run_light_migrations()` (app/db.py)
adds a column with `ALTER TABLE ADD COLUMN` and no DEFAULT (SQLite
rejects a NOT NULL column added without one to a table that already has
rows), so every pre-existing row -- including the seeded `admin` user --
got SQL NULL for `is_active` the moment that column was introduced.
`if not user.is_active` in the login endpoint then treated that NULL as
falsy and rejected a correct password with "Incorrect username or
password", locking every existing account out of an app they were
already signed into before this shipped.
"""
import sqlite3

from sqlalchemy import create_engine

import app.db as db_module
from app.services.auth import hash_password


def test_migration_backfills_default_instead_of_leaving_null(tmp_path):
    db_path = tmp_path / "old_schema.db"
    raw = sqlite3.connect(str(db_path))
    raw.execute(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY,
            created_at DATETIME,
            updated_at DATETIME,
            username VARCHAR UNIQUE,
            name VARCHAR,
            password_hash VARCHAR,
            role VARCHAR
        )
        """
    )
    raw.execute(
        "INSERT INTO users (username, name, password_hash, role) VALUES (?, ?, ?, ?)",
        ("admin", "Shop Owner", hash_password("changeme123"), "owner"),
    )
    raw.commit()
    raw.close()

    temp_engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    original_engine = db_module.engine
    db_module.engine = temp_engine
    try:
        db_module.Base.metadata.create_all(temp_engine)
        db_module.run_light_migrations()
    finally:
        db_module.engine = original_engine
        temp_engine.dispose()

    raw = sqlite3.connect(str(db_path))
    is_active = raw.execute("SELECT is_active FROM users WHERE username = 'admin'").fetchone()[0]
    raw.close()

    # Not NULL/None -- the pre-existing admin row must read back as
    # genuinely active, the same as a freshly-created user would.
    assert is_active == 1
