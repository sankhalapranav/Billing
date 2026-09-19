from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import District, Taluka, Village
from app.schemas import (
    DistrictCreateIn,
    DistrictOut,
    TalukaCreateIn,
    TalukaOut,
    VillageCreateIn,
    VillageOut,
)

router = APIRouter(prefix="/api/locations", tags=["locations"])


@router.get("/districts", response_model=list[DistrictOut])
def list_districts(db: Session = Depends(get_db)):
    return db.query(District).order_by(District.name_en).all()


@router.get("/talukas", response_model=list[TalukaOut])
def list_talukas(district_id: int, db: Session = Depends(get_db)):
    return db.query(Taluka).filter(Taluka.district_id == district_id).order_by(Taluka.name_en).all()


@router.get("/villages", response_model=list[VillageOut])
def list_villages(taluka_id: int, db: Session = Depends(get_db)):
    return db.query(Village).filter(Village.taluka_id == taluka_id).order_by(Village.name_en).all()


def _upgrade_placeholder_mr(existing, payload_name_mr: str) -> None:
    """The bulk-seeded taluka/village master falls back to the English
    spelling for `name_mr` wherever no verified Marathi name was found
    (see `seed.py::_seed_locations`). Re-"+ Add"-ing that same name with
    the real Marathi spelling should fix that placeholder in place rather
    than silently doing nothing just because the name_en already matched."""
    if existing.name_mr == existing.name_en and payload_name_mr and payload_name_mr != existing.name_mr:
        existing.name_mr = payload_name_mr


@router.post("/districts", response_model=DistrictOut)
def create_district(payload: DistrictCreateIn, db: Session = Depends(get_db)):
    existing = db.query(District).filter(District.name_en == payload.name_en).first()
    if existing:
        _upgrade_placeholder_mr(existing, payload.name_mr)
        db.commit()
        db.refresh(existing)
        return existing
    district = District(name_en=payload.name_en, name_mr=payload.name_mr)
    db.add(district)
    db.commit()
    db.refresh(district)
    return district


@router.post("/talukas", response_model=TalukaOut)
def create_taluka(payload: TalukaCreateIn, db: Session = Depends(get_db)):
    if not db.get(District, payload.district_id):
        raise HTTPException(status_code=404, detail="District not found")
    existing = (
        db.query(Taluka)
        .filter(Taluka.district_id == payload.district_id, Taluka.name_en == payload.name_en)
        .first()
    )
    if existing:
        _upgrade_placeholder_mr(existing, payload.name_mr)
        db.commit()
        db.refresh(existing)
        return existing
    taluka = Taluka(district_id=payload.district_id, name_en=payload.name_en, name_mr=payload.name_mr)
    db.add(taluka)
    db.commit()
    db.refresh(taluka)
    return taluka


@router.post("/villages", response_model=VillageOut)
def create_village(payload: VillageCreateIn, db: Session = Depends(get_db)):
    if not db.get(Taluka, payload.taluka_id):
        raise HTTPException(status_code=404, detail="Taluka not found")
    existing = (
        db.query(Village)
        .filter(Village.taluka_id == payload.taluka_id, Village.name_en == payload.name_en)
        .first()
    )
    if existing:
        _upgrade_placeholder_mr(existing, payload.name_mr)
        db.commit()
        db.refresh(existing)
        return existing
    village = Village(taluka_id=payload.taluka_id, name_en=payload.name_en, name_mr=payload.name_mr)
    db.add(village)
    db.commit()
    db.refresh(village)
    return village
