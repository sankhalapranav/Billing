"""Whether a filing's required documents are actually verified -- shared
between the checklist display (GET .../document-checklist) and the
Delivery Challan creation gate, so the two can never disagree about what
"ready" means.
"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models import FarmerDocument, RequiredDocumentType, SchemeFile


@dataclass
class ChecklistItem:
    doc_type: str
    label: str
    gates_delivery: bool
    uploaded: bool
    verification_status: str | None
    verification_date: str | None
    rejection_reason: str | None
    document_id: int | None


def document_checklist(db: Session, scheme_file: SchemeFile) -> list[ChecklistItem]:
    required = (
        db.query(RequiredDocumentType)
        .filter(
            RequiredDocumentType.business_id == scheme_file.business_id,
            (RequiredDocumentType.scheme_id == scheme_file.scheme_id) | (RequiredDocumentType.scheme_id.is_(None)),
        )
        .order_by(RequiredDocumentType.sort_order)
        .all()
    )
    docs = (
        db.query(FarmerDocument)
        .filter(FarmerDocument.farmer_id == scheme_file.farmer_id)
        .order_by(FarmerDocument.id.desc())
        .all()
    )
    # Most recent upload per type wins -- a rejected document re-uploaded
    # under the same doc_type should clear the checklist, not leave a
    # stale rejection showing forever.
    latest_by_type: dict[str, FarmerDocument] = {}
    for d in docs:
        latest_by_type.setdefault(d.doc_type, d)

    items = []
    for req in required:
        doc = latest_by_type.get(req.doc_type)
        items.append(
            ChecklistItem(
                doc_type=req.doc_type,
                label=req.label,
                gates_delivery=req.gates_delivery,
                uploaded=doc is not None,
                verification_status=doc.verification_status if doc else None,
                verification_date=doc.verification_date if doc else None,
                rejection_reason=doc.rejection_reason if doc else None,
                document_id=doc.id if doc else None,
            )
        )
    return items


def pending_gating_documents(db: Session, scheme_file: SchemeFile) -> list[ChecklistItem]:
    """Required-and-gating documents that aren't verified yet -- empty
    means Delivery Challan creation is allowed."""
    return [
        item
        for item in document_checklist(db, scheme_file)
        if item.gates_delivery and item.verification_status != "verified"
    ]
