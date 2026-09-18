"""File / quotation / invoice number sequences.

Formats validated against the reference recording (REFERENCE_ANALYSIS.md):
scheme file  -> {SchemeCode}/{Year}/{seq:03d}         e.g. POCRA/2026/001
quotation    -> {Prefix}/{FYshort}/{seq:04d}          e.g. PSH/2026-27/0001
invoice      -> {Prefix}/{FYshort}/{seq:04d}
"""
from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session


def financial_year_label(year: int, start_month: int = 4) -> str:
    return f"{year}-{str(year + 1)[-2:]}"


def next_scheme_file_number(db: Session, scheme_code: str, year: int) -> str:
    from app.models import SchemeFile

    prefix = f"{scheme_code}/{year}/"
    count = (
        db.query(func.count(SchemeFile.id))
        .filter(SchemeFile.file_number.like(f"{prefix}%"))
        .scalar()
        or 0
    )
    return f"{prefix}{count + 1:03d}"


def next_quotation_number(db: Session, prefix: str, fy_label: str) -> str:
    from app.models import Quotation

    stub = f"{prefix}/{fy_label}/"
    count = (
        db.query(func.count(Quotation.id))
        .filter(Quotation.quotation_number.like(f"{stub}%"))
        .scalar()
        or 0
    )
    return f"{stub}{count + 1:04d}"


def next_invoice_number(db: Session, prefix: str, fy_label: str) -> str:
    from app.models import Invoice

    stub = f"{prefix}/{fy_label}/"
    count = (
        db.query(func.count(Invoice.id)).filter(Invoice.invoice_number.like(f"{stub}%")).scalar() or 0
    )
    return f"{stub}{count + 1:04d}"
