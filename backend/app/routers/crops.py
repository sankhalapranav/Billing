from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Crop, ManufacturingCompany

router = APIRouter(prefix="/api", tags=["crops"])


class ManufacturingCompanyIn(BaseModel):
    name: str
    technical_representative_name: str | None = None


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
    return [
        {"id": c.id, "name": c.name, "technical_representative_name": c.technical_representative_name}
        for c in companies
    ]


@router.post("/manufacturing-companies")
def create_company(payload: ManufacturingCompanyIn, db: Session = Depends(get_db)):
    company = ManufacturingCompany(**payload.model_dump())
    db.add(company)
    db.commit()
    db.refresh(company)
    return {"id": company.id, "name": company.name, "technical_representative_name": company.technical_representative_name}


@router.put("/manufacturing-companies/{company_id}")
def update_company(company_id: int, payload: ManufacturingCompanyIn, db: Session = Depends(get_db)):
    company = db.get(ManufacturingCompany, company_id)
    if not company:
        raise HTTPException(404, "Manufacturing company not found")
    for k, v in payload.model_dump().items():
        setattr(company, k, v)
    db.commit()
    db.refresh(company)
    return {"id": company.id, "name": company.name, "technical_representative_name": company.technical_representative_name}
