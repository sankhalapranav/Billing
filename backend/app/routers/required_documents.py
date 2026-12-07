from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import RequiredDocumentType
from app.schemas import RequiredDocumentTypeIn, RequiredDocumentTypeOut

router = APIRouter(prefix="/api/required-documents", tags=["required-documents"])


@router.get("", response_model=list[RequiredDocumentTypeOut])
def list_required_documents(scheme_id: int | None = None, db: Session = Depends(get_db)):
    q = db.query(RequiredDocumentType)
    if scheme_id is not None:
        # A scheme's own checklist layers its scheme-specific rows on top
        # of the global ones (scheme_id null) -- never one or the other.
        q = q.filter((RequiredDocumentType.scheme_id == scheme_id) | (RequiredDocumentType.scheme_id.is_(None)))
    return q.order_by(RequiredDocumentType.sort_order).all()


@router.post("", response_model=RequiredDocumentTypeOut)
def create_required_document(payload: RequiredDocumentTypeIn, db: Session = Depends(get_db)):
    row = RequiredDocumentType(**payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.delete("/{required_document_id}")
def delete_required_document(required_document_id: int, db: Session = Depends(get_db)):
    row = db.get(RequiredDocumentType, required_document_id)
    if not row:
        raise HTTPException(404, "Required document type not found")
    db.delete(row)
    db.commit()
    return {"ok": True}
