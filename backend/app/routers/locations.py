from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import District, Taluka, Village
from app.schemas import DistrictOut, TalukaOut, VillageOut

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
