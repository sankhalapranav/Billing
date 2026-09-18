import shutil
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Farmer, FarmerDocument, LandParcel, Scheme, SchemeFile, SchemeSubsidyRate, User
from app.routers.auth import current_user
from app.schemas import SchemeFileIn, SchemeFileOut
from app.services.numbering import next_scheme_file_number

router = APIRouter(prefix="/api/scheme-files", tags=["scheme-files"])

UPLOAD_DIR = Path(__file__).resolve().parent.parent.parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)


@router.get("", response_model=list[SchemeFileOut])
def list_scheme_files(
    scheme_id: int | None = None,
    status: str | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
):
    q = db.query(SchemeFile)
    if scheme_id:
        q = q.filter(SchemeFile.scheme_id == scheme_id)
    if status:
        q = q.filter(SchemeFile.status == status)
    if search:
        like = f"%{search}%"
        q = q.join(Farmer, Farmer.id == SchemeFile.farmer_id).filter(
            or_(Farmer.name.ilike(like), Farmer.mobile.ilike(like), SchemeFile.file_number.ilike(like))
        )
    return q.order_by(SchemeFile.id.desc()).all()


@router.post("", response_model=SchemeFileOut)
def create_scheme_file(payload: SchemeFileIn, db: Session = Depends(get_db)):
    farmer = db.get(Farmer, payload.farmer_id)
    scheme = db.get(Scheme, payload.scheme_id)
    if not farmer or not scheme:
        raise HTTPException(404, "Farmer or scheme not found")

    year = datetime.now().year
    file_number = next_scheme_file_number(db, scheme.code, year)
    active_rate = (
        db.query(SchemeSubsidyRate)
        .filter(SchemeSubsidyRate.scheme_id == scheme.id, SchemeSubsidyRate.is_active.is_(True))
        .order_by(SchemeSubsidyRate.effective_from.desc())
        .first()
    )

    data = payload.model_dump()
    scheme_file = SchemeFile(
        **data,
        file_number=file_number,
        financial_year=f"{year}-{str(year + 1)[-2:]}",
        subsidy_rate_id=active_rate.id if active_rate else None,
        last_saved_at=datetime.now(timezone.utc).isoformat(),
    )
    db.add(scheme_file)
    db.commit()
    db.refresh(scheme_file)
    return scheme_file


@router.get("/{file_id}", response_model=SchemeFileOut)
def get_scheme_file(file_id: int, db: Session = Depends(get_db)):
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")
    return sf


@router.put("/{file_id}", response_model=SchemeFileOut)
def update_scheme_file(file_id: int, payload: SchemeFileIn, db: Session = Depends(get_db)):
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")
    for k, v in payload.model_dump().items():
        setattr(sf, k, v)
    sf.last_saved_at = datetime.now(timezone.utc).isoformat()
    db.commit()
    db.refresh(sf)
    return sf


@router.delete("/{file_id}")
def delete_scheme_file(file_id: int, db: Session = Depends(get_db)):
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")
    db.delete(sf)
    db.commit()
    return {"ok": True}


@router.get("/{file_id}/checklist")
def checklist(file_id: int, db: Session = Depends(get_db)):
    """Returns translation *keys*, not display text -- the frontend looks
    each one up via `t("checklist." + key)` so this list reads correctly
    in whichever language the operator has selected. Sending English
    strings straight from the backend, as this endpoint used to, could
    never be translated no matter how complete the frontend's own i18n
    coverage got."""
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")
    farmer = db.get(Farmer, sf.farmer_id)
    parcel = db.get(LandParcel, sf.land_parcel_id) if sf.land_parcel_id else None

    items: list[str] = []
    if not (farmer and farmer.farmer_identity_number):
        items.append("farmer_identity_number")
    if not sf.pump_capacity_hp:
        items.append("pump_capacity")
    if not sf.manufacturing_company_id:
        items.append("manufacturing_company")
    if not parcel or len(parcel.corners) < 4:
        items.append("field_corners")
    return {"items": items}


@router.post("/{file_id}/presanction", response_model=SchemeFileOut)
def record_presanction(
    file_id: int,
    presanction_number: str = Form(...),
    presanction_date: str = Form(...),
    file: UploadFile | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """Records that the pre-sanction letter has actually arrived for this
    filing -- the real trigger for the department's approval, not just a
    typed date. Moves the file into the "presanction_received" pipeline
    stage (already a recognised STATUS_STAGES value in schemes.py, but
    nothing set it before this endpoint existed)."""
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")

    sf.presanction_number = presanction_number
    sf.presanction_date = presanction_date
    sf.status = "presanction_received"
    sf.presanction_recorded_by_user_id = user.id
    sf.last_saved_at = datetime.now(timezone.utc).isoformat()

    if file is not None:
        dest = UPLOAD_DIR / f"scheme_file_{file_id}_presanction_letter_{file.filename}"
        with dest.open("wb") as f:
            shutil.copyfileobj(file.file, f)
        db.add(
            FarmerDocument(
                farmer_id=sf.farmer_id,
                scheme_file_id=file_id,
                doc_type="presanction_letter",
                file_path=str(dest),
                status="uploaded",
            )
        )

    db.commit()
    db.refresh(sf)
    return sf
