from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Farmer, LandParcel, Scheme, SchemeFile, SchemeSubsidyRate
from app.schemas import SchemeFileIn, SchemeFileOut
from app.services.numbering import next_scheme_file_number

router = APIRouter(prefix="/api/scheme-files", tags=["scheme-files"])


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
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")
    farmer = db.get(Farmer, sf.farmer_id)
    parcel = db.get(LandParcel, sf.land_parcel_id) if sf.land_parcel_id else None

    items: list[str] = []
    if not (farmer and farmer.farmer_identity_number):
        items.append("Farmer identity number (11 digits)")
    if not sf.pump_capacity_hp:
        items.append("Pump capacity (HP)")
    if not sf.manufacturing_company_id:
        items.append("Name of the manufacturing company")
    if not parcel or len(parcel.corners) < 4:
        items.append("Latitude and longitude of all four corners of the field")
    return {"items": items}
