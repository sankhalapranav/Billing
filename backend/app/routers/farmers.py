import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Farmer, FarmerDocument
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
