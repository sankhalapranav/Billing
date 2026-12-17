"""Regression test for a real bug: every document-number column
(quotation_number, invoice_number, bill_number, challan_number,
file_number, voucher_number, note_number) used to be unique=True on its
own -- one sequence shared by every business on the platform. A second
business using the same (very commonly left-at-default) prefix would
never get its own "0001": inserting it would collide with whatever
number the first business to use that prefix had already reached, which
also leaked that other business's own document volume.

Each model now declares a composite (business_id, <column>) unique
constraint instead (see each model's own __table_args__ comment), and
app/services/tenancy.py's _fix_stale_global_document_number_uniques
drops the old global constraint on an already-deployed database that
still physically carries it -- this is exactly the same shape of fix
as test_migrations.py's own backfill test, and is tested the same way:
build a raw, pre-fix database by hand, run the real migration function
against it, and confirm by inserting rows that the fix actually took
effect (not just that the function ran without raising)."""
import sqlite3

from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import app.db as db_module
from app.services.tenancy import _fix_stale_global_document_number_uniques


def test_migration_lets_two_businesses_share_a_voucher_number(tmp_path):
    db_path = tmp_path / "old_numbering_schema.db"
    raw = sqlite3.connect(str(db_path))
    # The table exactly as it existed before this fix: voucher_number
    # unique on its own, no business_id in the constraint at all.
    raw.execute(
        """
        CREATE TABLE vouchers (
            id INTEGER PRIMARY KEY,
            created_at DATETIME,
            updated_at DATETIME,
            business_id INTEGER,
            voucher_number VARCHAR UNIQUE,
            voucher_type VARCHAR,
            date VARCHAR,
            party_type VARCHAR,
            party_id INTEGER,
            party_name VARCHAR,
            amount_paise INTEGER,
            payment_mode VARCHAR,
            reference_no VARCHAR,
            narration VARCHAR
        )
        """
    )
    raw.commit()
    raw.close()

    temp_engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    original_engine = db_module.engine
    db_module.engine = temp_engine
    try:
        # Creates every other table (businesses included) from the
        # current models; vouchers already exists so this leaves it
        # exactly as the old schema above, same as a real upgrade would.
        db_module.Base.metadata.create_all(temp_engine)

        session = Session(bind=temp_engine)
        try:
            from app.models import Business

            biz_a = Business(name="Numbering Migration Biz A")
            biz_b = Business(name="Numbering Migration Biz B")
            session.add_all([biz_a, biz_b])
            session.commit()
            bid_a, bid_b = biz_a.id, biz_b.id

            # Before the fix: two different businesses can't even both
            # use "RV/2026-27/0001" -- the bare global unique constraint
            # rejects the second insert outright, proving the old bug is
            # faithfully reproduced here before testing the fix.
            insert_sql = db_module.text(
                "INSERT INTO vouchers (created_at, updated_at, business_id, voucher_number, voucher_type, "
                "date, party_type, party_name, amount_paise, payment_mode) VALUES "
                "('2026-09-19 00:00:00', '2026-09-19 00:00:00', :bid, :num, 'receipt', '2026-09-19', "
                "'other', 'Walk-in', 50000, 'Cash')"
            )
            session.execute(insert_sql, {"bid": bid_a, "num": "RV/2026-27/0001"})
            session.commit()
            raised = False
            try:
                session.execute(insert_sql, {"bid": bid_b, "num": "RV/2026-27/0001"})
                session.commit()
            except IntegrityError:
                raised = True
                session.rollback()
            assert raised, "expected the OLD global unique constraint to reject this -- test setup is wrong"

            # Now run the actual migration this test is for.
            _fix_stale_global_document_number_uniques(session)

            # Business B can now use the exact same voucher number as
            # Business A -- each business's own sequence, not shared.
            session.execute(insert_sql, {"bid": bid_b, "num": "RV/2026-27/0001"})
            session.commit()

            # But a genuine duplicate within the SAME business is still
            # rejected -- the composite constraint still does real work,
            # this isn't just "no constraint at all" now.
            dup_rejected = False
            try:
                session.execute(insert_sql, {"bid": bid_a, "num": "RV/2026-27/0001"})
                session.commit()
            except IntegrityError:
                dup_rejected = True
                session.rollback()
            assert dup_rejected

            count = session.execute(db_module.text("SELECT COUNT(*) FROM vouchers")).scalar()
            assert count == 2
        finally:
            session.close()
    finally:
        db_module.engine = original_engine
        temp_engine.dispose()


def test_migration_survives_a_preexisting_business_id_index(tmp_path):
    """Real bug, found by actually running this migration against a
    locally-built dev database rather than only a from-scratch test db:
    on an existing SQLite install that already went through the multi-
    business upgrade (run_light_migrations adds the business_id column
    together with an index on it, ix_<table>_business_id), the SQLite
    rebuild path below renamed the table but SQLite does NOT rename the
    index that was on it -- that index is still sitting there under its
    original name, now attached to "{table}_old". table.create() then
    tried to create the SAME index name for the fresh table and SQLite
    raised "index ... already exists", crashing startup on any such
    database. The previous test above never caught this because its
    hand-built old schema had no index on business_id at all -- this one
    adds exactly that, to reproduce and guard the real shape."""
    db_path = tmp_path / "old_numbering_schema_with_index.db"
    raw = sqlite3.connect(str(db_path))
    raw.execute(
        """
        CREATE TABLE vouchers (
            id INTEGER PRIMARY KEY,
            created_at DATETIME,
            updated_at DATETIME,
            business_id INTEGER,
            voucher_number VARCHAR UNIQUE,
            voucher_type VARCHAR,
            date VARCHAR,
            party_type VARCHAR,
            party_id INTEGER,
            party_name VARCHAR,
            amount_paise INTEGER,
            payment_mode VARCHAR,
            reference_no VARCHAR,
            narration VARCHAR
        )
        """
    )
    # The piece the other test above doesn't have -- exactly what
    # run_light_migrations leaves behind on a real existing install.
    raw.execute("CREATE INDEX ix_vouchers_business_id ON vouchers (business_id)")
    raw.commit()
    raw.close()

    temp_engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    original_engine = db_module.engine
    db_module.engine = temp_engine
    try:
        db_module.Base.metadata.create_all(temp_engine)
        session = Session(bind=temp_engine)
        try:
            from app.models import Business

            biz = Business(name="Numbering Migration Biz With Index")
            session.add(biz)
            session.commit()
            session.execute(
                db_module.text(
                    "INSERT INTO vouchers (created_at, updated_at, business_id, voucher_number, voucher_type, "
                    "date, party_type, party_name, amount_paise, payment_mode) VALUES "
                    "('2026-09-19 00:00:00', '2026-09-19 00:00:00', :bid, 'RV/2026-27/0001', 'receipt', "
                    "'2026-09-19', 'other', 'Walk-in', 50000, 'Cash')"
                ),
                {"bid": biz.id},
            )
            session.commit()

            # This is the line that used to raise
            # sqlite3.OperationalError: index ix_vouchers_business_id
            # already exists.
            _fix_stale_global_document_number_uniques(session)

            rows = session.execute(db_module.text("SELECT business_id, voucher_number FROM vouchers")).fetchall()
            assert rows == [(biz.id, "RV/2026-27/0001")]
        finally:
            session.close()
    finally:
        db_module.engine = original_engine
        temp_engine.dispose()
