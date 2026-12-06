import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import District, Farmer, FarmerDocument, Invoice, Quotation, Taluka, Village
from app.schemas import FarmerIn, FarmerOut

router = APIRouter(prefix="/api/farmers", tags=["farmers"])

UPLOAD_DIR = Path(__file__).resolve().parent.parent.parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)


@router.get("", response_model=list[FarmerOut])
def list_farmers(search: str | None = None, db: Session = Depends(get_db)):
    q = db.query(Farmer)
    if search:
        like = f"%{search}%"
        q = q.filter(or_(Farmer.name.ilike(like), Farmer.mobile.ilike(like)))
    return q.order_by(Farmer.id.desc()).all()


@router.get("/directory")
def list_farmers_directory(search: str | None = None, db: Session = Depends(get_db)):
    """Farmer-centric list with village/taluka/district names, document
    count, and quotation/invoice status -- the reference app's own
    शेतकरी यादी (Farmer List) screen, which is a different view from
    list_farmers above (that one feeds dropdowns/search and returns the
    bare FarmerOut shape; this one is read-only and purpose-built for
    FarmersDirectory.tsx's table + filter tabs, so neither call site's
    response shape has to compromise for the other)."""
    q = db.query(Farmer)
    if search:
        like = f"%{search}%"
        q = q.filter(
            or_(
                Farmer.name.ilike(like),
                Farmer.mobile.ilike(like),
                Farmer.farmer_identity_number.ilike(like),
                Farmer.aadhaar_number.ilike(like),
            )
        )
    farmers = q.order_by(Farmer.id.desc()).all()
    farmer_ids = [f.id for f in farmers]
    if not farmer_ids:
        return []

    quotation_counts = dict(
        db.query(Quotation.farmer_id, func.count(Quotation.id))
        .filter(Quotation.farmer_id.in_(farmer_ids))
        .group_by(Quotation.farmer_id)
        .all()
    )
    invoice_counts = dict(
        db.query(Invoice.farmer_id, func.count(Invoice.id))
        .filter(Invoice.farmer_id.in_(farmer_ids))
        .group_by(Invoice.farmer_id)
        .all()
    )
    document_counts = dict(
        db.query(FarmerDocument.farmer_id, func.count(FarmerDocument.id))
        .filter(FarmerDocument.farmer_id.in_(farmer_ids))
        .group_by(FarmerDocument.farmer_id)
        .all()
    )
    districts = {d.id: d.name_en for d in db.query(District).all()}
    talukas = {t.id: t.name_en for t in db.query(Taluka).all()}
    villages = {v.id: v.name_en for v in db.query(Village).all()}

    rows = []
    for f in farmers:
        quotations = quotation_counts.get(f.id, 0)
        invoices = invoice_counts.get(f.id, 0)
        rows.append(
            {
                "id": f.id,
                "name": f.name,
                "mobile": f.mobile,
                "farmer_identity_number": f.farmer_identity_number,
                "village": villages.get(f.village_id),
                "taluka": talukas.get(f.taluka_id),
                "district": districts.get(f.district_id),
                "quotation_count": quotations,
                "invoice_count": invoices,
                "document_count": document_counts.get(f.id, 0),
                "has_quotation": quotations > 0,
                "has_invoice": invoices > 0,
            }
        )
    return rows


@router.post("", response_model=FarmerOut)
def create_farmer(payload: FarmerIn, db: Session = Depends(get_db)):
    farmer = Farmer(**payload.model_dump())
    db.add(farmer)
    db.commit()
    db.refresh(farmer)
    return farmer


@router.get("/{farmer_id}", response_model=FarmerOut)
def get_farmer(farmer_id: int, db: Session = Depends(get_db)):
    farmer = db.get(Farmer, farmer_id)
    if not farmer:
        raise HTTPException(404, "Farmer not found")
    return farmer


@router.put("/{farmer_id}", response_model=FarmerOut)
def update_farmer(farmer_id: int, payload: FarmerIn, db: Session = Depends(get_db)):
    farmer = db.get(Farmer, farmer_id)
    if not farmer:
        raise HTTPException(404, "Farmer not found")
    for k, v in payload.model_dump().items():
        setattr(farmer, k, v)
    db.commit()
    db.refresh(farmer)
    return farmer


@router.post("/{farmer_id}/documents")
def upload_document(
    farmer_id: int, doc_type: str, file: UploadFile, scheme_file_id: int | None = None, db: Session = Depends(get_db)
):
    farmer = db.get(Farmer, farmer_id)
    if not farmer:
        raise HTTPException(404, "Farmer not found")
    dest = UPLOAD_DIR / f"farmer_{farmer_id}_{doc_type}_{file.filename}"
    with dest.open("wb") as f:
        shutil.copyfileobj(file.file, f)
    doc = FarmerDocument(
        farmer_id=farmer_id, scheme_file_id=scheme_file_id, doc_type=doc_type, file_path=str(dest), status="uploaded"
    )
    db.add(doc)
    db.commit()
    return {"id": doc.id, "file_path": doc.file_path, "scheme_file_id": doc.scheme_file_id}


@router.get("/{farmer_id}/documents")
def list_documents(farmer_id: int, scheme_file_id: int | None = None, db: Session = Depends(get_db)):
    q = db.query(FarmerDocument).filter(FarmerDocument.farmer_id == farmer_id)
    if scheme_file_id is not None:
        q = q.filter(FarmerDocument.scheme_file_id == scheme_file_id)
    docs = q.all()
    return [
        {"id": d.id, "doc_type": d.doc_type, "file_path": d.file_path, "status": d.status, "scheme_file_id": d.scheme_file_id}
        for d in docs
    ]
