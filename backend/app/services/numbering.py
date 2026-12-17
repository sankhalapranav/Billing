"""File / quotation / invoice / delivery challan number sequences.

Formats validated against the reference recording (REFERENCE_ANALYSIS.md):
scheme file       -> {SchemeCode}/{Year}/{seq:03d}         e.g. POCRA/2026/001
quotation         -> {Prefix}/{FYshort}/{seq:04d}          e.g. QUO/2026-27/0001
invoice           -> {Prefix}/{FYshort}/{seq:04d}          e.g. PSH/2026-27/0001
delivery challan  -> {Prefix}/{FYshort}/{seq:04d}          e.g. DC/2026-27/0001

Quotation, Invoice and Delivery Challan each have their own configurable
prefix (Settings.quotation_prefix / invoice_prefix / delivery_challan_prefix)
-- never shared, so a dealer printing a quotation that happens to carry the
invoice series' own prefix doesn't read as a typo to a farmer comparing the
two papers side by side.

Every function below takes a `business_id` and filters its count by it --
each business's own document numbering is its own sequence, never shared
with (or leaked to) any other business. Each of the corresponding model
columns now carries a composite (business_id, <column>) unique constraint
rather than a bare global one (see each model's own __table_args__
comment, and app/services/tenancy.py's _fix_stale_global_document_number_uniques
for the migration that drops the old global constraint on an
already-deployed database) -- so two businesses sharing the same default
prefix both correctly start at 0001, and neither can see how many
documents the other has created.
"""
from __future__ import annotations

import random
import time
from typing import Callable, TypeVar

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

T = TypeVar("T")


def next_scheme_file_number(db: Session, business_id: int, scheme_code: str, year: int) -> str:
    from app.models import SchemeFile

    prefix = f"{scheme_code}/{year}/"
    count = (
        db.query(func.count(SchemeFile.id))
        .filter(SchemeFile.business_id == business_id, SchemeFile.file_number.like(f"{prefix}%"))
        .scalar()
        or 0
    )
    return f"{prefix}{count + 1:03d}"


def next_quotation_number(db: Session, business_id: int, prefix: str, fy_label: str) -> str:
    from app.models import Quotation

    stub = f"{prefix}/{fy_label}/"
    count = (
        db.query(func.count(Quotation.id))
        .filter(Quotation.business_id == business_id, Quotation.quotation_number.like(f"{stub}%"))
        .scalar()
        or 0
    )
    return f"{stub}{count + 1:04d}"


def next_invoice_number(db: Session, business_id: int, prefix: str, fy_label: str) -> str:
    from app.models import Invoice

    stub = f"{prefix}/{fy_label}/"
    count = (
        db.query(func.count(Invoice.id))
        .filter(Invoice.business_id == business_id, Invoice.invoice_number.like(f"{stub}%"))
        .scalar()
        or 0
    )
    return f"{stub}{count + 1:04d}"


def next_delivery_challan_number(db: Session, business_id: int, fy_label: str, prefix: str = "DC") -> str:
    from app.models import DeliveryChallan

    stub = f"{prefix}/{fy_label}/"
    count = (
        db.query(func.count(DeliveryChallan.id))
        .filter(DeliveryChallan.business_id == business_id, DeliveryChallan.challan_number.like(f"{stub}%"))
        .scalar()
        or 0
    )
    return f"{stub}{count + 1:04d}"


def next_cash_sale_number(db: Session, business_id: int, prefix: str, fy_label: str) -> str:
    from app.models import CashSale

    stub = f"{prefix}/{fy_label}/"
    count = (
        db.query(func.count(CashSale.id))
        .filter(CashSale.business_id == business_id, CashSale.bill_number.like(f"{stub}%"))
        .scalar()
        or 0
    )
    return f"{stub}{count + 1:04d}"


def next_voucher_number(db: Session, business_id: int, voucher_type: str, fy_label: str) -> str:
    from app.models import Voucher

    prefix = "RV" if voucher_type == "receipt" else "PV"
    stub = f"{prefix}/{fy_label}/"
    count = (
        db.query(func.count(Voucher.id))
        .filter(Voucher.business_id == business_id, Voucher.voucher_number.like(f"{stub}%"))
        .scalar()
        or 0
    )
    return f"{stub}{count + 1:04d}"


def next_credit_debit_note_number(db: Session, business_id: int, note_type: str, fy_label: str) -> str:
    from app.models import CreditDebitNote

    prefix = "CN" if note_type == "credit" else "DN"
    stub = f"{prefix}/{fy_label}/"
    count = (
        db.query(func.count(CreditDebitNote.id))
        .filter(CreditDebitNote.business_id == business_id, CreditDebitNote.note_number.like(f"{stub}%"))
        .scalar()
        or 0
    )
    return f"{stub}{count + 1:04d}"


def allocate_numbered_row(
    db: Session,
    compute_number: Callable[[Session], str],
    build_row: Callable[[str], T],
    max_attempts: int = 10,
) -> T:
    """Every next_*_number above is a plain "count existing rows for this
    business, use count+1" read -- correct for one request at a time, but
    two requests racing for the same business/financial-year/prefix can
    both read the same count and both try to insert the same number.
    The unique constraint on every number column (quotation_number,
    invoice_number, file_number, challan_number, bill_number,
    voucher_number, note_number) -- composite with business_id, see each
    model's own __table_args__ -- means this can never silently duplicate
    a number within one business, only fail one of the two requests
    outright -- confirmed for real, not assumed, by
    tests/test_concurrent_numbering.py, which fires several genuinely
    simultaneous creates and reproduces exactly this collision.

    This recomputes a fresh number and retries, rather than letting
    that collision reach the caller as an opaque 500 -- safe to call
    here specifically because every call site below does this as its
    very first database write in the request, before any other row is
    added: a retry's `db.rollback()` has nothing else pending to lose.
    `build_row` must only construct and `db.add()` the one row (not
    perform other writes) -- everything after a successful allocation
    (line items, stock postings, status changes) stays in the caller,
    unchanged.
    """
    for attempt in range(max_attempts):
        number = compute_number(db)
        row = build_row(number)
        try:
            db.flush()
            return row
        except IntegrityError:
            db.rollback()
            if attempt == max_attempts - 1:
                raise
            # A short, randomised pause before retrying -- several
            # requests racing for the same number tend to retry in
            # lockstep with no pause at all, each recomputing the exact
            # same stale count because none of them has reached its own
            # commit yet; jittering spreads retries out enough that
            # whichever request is going to finish first actually gets
            # the chance to, so the next one's recount reflects it.
            time.sleep(random.uniform(0.01, 0.05))
    raise AssertionError("unreachable")  # pragma: no cover
