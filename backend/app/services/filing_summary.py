"""The filing-status-at-a-glance view: 7 independent status dimensions
(Quotation/Filing/Documents/Delivery/Invoice/Payment/Subsidy) plus a
consolidated financial summary, for a single SchemeFile.

This is a read-only, computed view over data that already exists
elsewhere -- it never introduces a new source of truth, and in
particular never touches SchemeFile.status (the scheme-specific
government pipeline from status_pipeline.py, with its own manual
advance buttons). That single column becomes the "Filing" dimension
here; the other six are derived from Quotation/Invoice/Payment rows and
the document/delivery reconciliation services that already compute
them for their own panels. Tracking them independently matters because
they genuinely don't move in lockstep -- documents can be verified
long after presanction, delivery can lag far behind invoicing, and a
farmer's payment has nothing to do with whether the subsidy has come in
yet.
"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models import Invoice, Quotation, SchemeFile
from app.services.delivery_reconciliation import reconciliation_for_scheme_file
from app.services.document_checklist import document_checklist
from app.services.status_pipeline import STAGE_LABELS


@dataclass
class FilingStatusSummary:
    quotation_status: str  # not_quoted | open | billed
    filing_status: str  # SchemeFile.status, as-is -- the scheme pipeline from status_pipeline.py
    filing_status_label: str
    documents_status: str  # not_started | pending | rejected | verified
    delivery_status: str  # not_applicable | not_started | partial | complete
    invoice_status: str  # not_invoiced | invoiced
    payment_status: str  # not_applicable | unpaid | partial | paid
    subsidy_status: str  # not_claimed | claimed | received

    quotation_amount_paise: int | None
    tax_invoice_amount_paise: int | None
    farmer_payment_received_paise: int | None
    farmer_balance_paise: int | None
    expected_subsidy_paise: int | None
    subsidy_claimed_paise: int | None
    subsidy_received_paise: int | None
    subsidy_pending_paise: int | None


def _documents_status(db: Session, scheme_file: SchemeFile) -> str:
    items = document_checklist(db, scheme_file)
    if not items:
        return "verified"
    if any(i.verification_status == "rejected" for i in items):
        return "rejected"
    if not any(i.uploaded for i in items):
        return "not_started"
    if all(i.uploaded and i.verification_status == "verified" for i in items):
        return "verified"
    return "pending"


def _delivery_status(db: Session, scheme_file: SchemeFile) -> str:
    lines = reconciliation_for_scheme_file(db, scheme_file.id)
    if not lines:
        return "not_applicable"
    if not any(line.delivered > 0 for line in lines):
        return "not_started"
    if all(line.balance <= 1e-6 for line in lines):
        return "complete"
    return "partial"


def filing_status_summary(db: Session, scheme_file: SchemeFile) -> FilingStatusSummary:
    quotation = (
        db.query(Quotation).filter(Quotation.scheme_file_id == scheme_file.id).order_by(Quotation.id.desc()).first()
    )
    invoice = (
        db.query(Invoice).filter(Invoice.scheme_file_id == scheme_file.id).order_by(Invoice.id.desc()).first()
    )

    claimed = scheme_file.subsidy_claimed_amount_paise
    received = scheme_file.subsidy_received_amount_paise
    subsidy_pending = (claimed - received) if claimed is not None and received is not None else None
    if scheme_file.subsidy_received_date:
        subsidy_status = "received"
    elif scheme_file.subsidy_claimed_date:
        subsidy_status = "claimed"
    else:
        subsidy_status = "not_claimed"

    if invoice:
        payment_status = "paid" if invoice.balance_paise <= 0 else ("partial" if invoice.paid_paise > 0 else "unpaid")
    else:
        payment_status = "not_applicable"

    return FilingStatusSummary(
        quotation_status=quotation.status if quotation else "not_quoted",
        filing_status=scheme_file.status,
        filing_status_label=STAGE_LABELS.get(scheme_file.status, scheme_file.status),
        documents_status=_documents_status(db, scheme_file),
        delivery_status=_delivery_status(db, scheme_file),
        invoice_status="invoiced" if invoice else "not_invoiced",
        payment_status=payment_status,
        subsidy_status=subsidy_status,
        quotation_amount_paise=quotation.grand_total_paise if quotation else None,
        tax_invoice_amount_paise=invoice.total_paise if invoice else None,
        farmer_payment_received_paise=invoice.paid_paise if invoice else None,
        farmer_balance_paise=invoice.balance_paise if invoice else None,
        expected_subsidy_paise=quotation.subsidy_paise if quotation else None,
        subsidy_claimed_paise=claimed,
        subsidy_received_paise=received,
        subsidy_pending_paise=subsidy_pending,
    )
