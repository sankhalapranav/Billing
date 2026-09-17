from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Crop, ManufacturingCompany

router = APIRouter(prefix="/api", tags=["crops"])


@router.get("/crops")
def list_crops(db: Session = Depends(get_db)):
    crops = db.query(Crop).order_by(Crop.name_en).all()
    return [
        {
            "id": c.id,
            "name_mr": c.name_mr,
            "name_en": c.name_en,
            "default_row_spacing_m": c.default_row_spacing_m,
            "default_plant_spacing_m": c.default_plant_spacing_m,
        }
        for c in crops
    ]


@router.get("/manufacturing-companies")
def list_companies(db: Session = Depends(get_db)):
    companies = db.query(ManufacturingCompany).order_by(ManufacturingCompany.name).all()
    return [{"id": c.id, "name": c.name} for c in companies]
