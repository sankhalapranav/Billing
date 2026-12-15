from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Business, ComponentOpeningBalance, Crop, GstrFiling, ManufacturingCompany, Purchase, SchemeFile
from app.services.permissions import require_permission
from app.services.tenancy import get_active_business

router = APIRouter(prefix="/api", tags=["crops"])


class ManufacturingCompanyIn(BaseModel):
    name: str
    technical_representative_name: str | None = None
    layout_prepared_by: str | None = None
    mobile: str | None = None
    cml_pipe: str | None = None
    cml_sub_main_line: str | None = None
    cml_lateral: str | None = None
    cml_filter: str | None = None
    cml_sand_filter: str | None = None
    gstin: str | None = None
    address: str | None = None


def _company_dict(c: ManufacturingCompany) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "technical_representative_name": c.technical_representative_name,
        "layout_prepared_by": c.layout_prepared_by,
        "mobile": c.mobile,
        "cml_pipe": c.cml_pipe,
        "cml_sub_main_line": c.cml_sub_main_line,
        "cml_lateral": c.cml_lateral,
        "cml_filter": c.cml_filter,
        "cml_sand_filter": c.cml_sand_filter,
        "gstin": c.gstin,
        "address": c.address,
    }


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


def _get_owned_company(db: Session, company_id: int, business: Business) -> ManufacturingCompany:
    company = db.get(ManufacturingCompany, company_id)
    if not company or company.business_id != business.id:
        raise HTTPException(404, "Manufacturing company not found")
    return company


@router.get("/manufacturing-companies")
def list_companies(db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    companies = (
        db.query(ManufacturingCompany)
        .filter(ManufacturingCompany.business_id == business.id)
        .order_by(ManufacturingCompany.name)
        .all()
    )
    return [_company_dict(c) for c in companies]


@router.post("/manufacturing-companies")
def create_company(
    payload: ManufacturingCompanyIn, db: Session = Depends(get_db), business: Business = Depends(require_permission("manage_settings"))
):
    company = ManufacturingCompany(business_id=business.id, **payload.model_dump())
    db.add(company)
    db.commit()
    db.refresh(company)
    return _company_dict(company)


@router.put("/manufacturing-companies/{company_id}")
def update_company(
    company_id: int,
    payload: ManufacturingCompanyIn,
    db: Session = Depends(get_db),
    business: Business = Depends(require_permission("manage_settings")),
):
    company = _get_owned_company(db, company_id, business)
    for k, v in payload.model_dump().items():
        setattr(company, k, v)
    db.commit()
    db.refresh(company)
    return _company_dict(company)


@router.delete("/manufacturing-companies/{company_id}")
def delete_company(company_id: int, db: Session = Depends(get_db), business: Business = Depends(require_permission("manage_settings"))):
    company = _get_owned_company(db, company_id, business)
    # Only ever needed to remove a company nobody's actually used yet (e.g.
    # this app's own previously-seeded "Jain Irrigation" / "Finolex
    # Plasson" demo rows, still sitting in an install that already had a
    # database before that seed was removed) -- refuse rather than orphan
    # real records once a company has any purchase, opening balance, GSTR
    # filing, or scheme file linked to it.
    in_use = (
        db.query(Purchase).filter(Purchase.manufacturing_company_id == company_id).first()
        or db.query(ComponentOpeningBalance).filter(ComponentOpeningBalance.manufacturing_company_id == company_id).first()
        or db.query(GstrFiling).filter(GstrFiling.manufacturing_company_id == company_id).first()
        or db.query(SchemeFile).filter(SchemeFile.manufacturing_company_id == company_id).first()
    )
    if in_use:
        raise HTTPException(400, "This company has purchases, registers, or scheme files linked to it and can't be deleted.")
    db.delete(company)
    db.commit()
    return {"ok": True}
