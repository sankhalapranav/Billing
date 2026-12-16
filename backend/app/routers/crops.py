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
        "manufacturer_master_id": c.manufacturer_master_id,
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


#  POST /manufacturing-companies (free-form "type any name, no limit, no
#  review" creation) is deliberately GONE -- it was the exact bypass of
#  brief §5.3's "maximum 2 manufacturers per GSTIN" that an owner could
#  reach either from Settings or from the quick "+ Add company" control
#  on the Purchase/Sales/Stock Book pages (frontend/src/components/
#  CompanyPicker.tsx, now rewritten to use the authorised-manufacturer
#  flow instead -- see MANUFACTURER_AND_GST_CONFIGURATION.md). The only
#  way a NEW ManufacturingCompany row is created now is
#  POST /api/businesses/{id}/authorized-manufacturers (manufacturer_master.py),
#  which is where the cap actually lives. Every company created the old
#  way, before this change, keeps working exactly as it did --
#  GET/PUT/DELETE below are untouched for them.


@router.put("/manufacturing-companies/{company_id}")
def update_company(
    company_id: int,
    payload: ManufacturingCompanyIn,
    db: Session = Depends(get_db),
    business: Business = Depends(require_permission("manage_settings")),
):
    company = _get_owned_company(db, company_id, business)
    # A master-linked company's identity (name, the manufacturer's own
    # GSTIN) is the master entry's own data, not this business's to
    # rewrite -- renaming it in place would let an already-authorised
    # slot quietly "become" a different, unauthorised manufacturer
    # without ever going through authorize/revoke, and without the cap
    # count ever changing. Every other field (technical rep, CML
    # numbers, address, mobile) is this business's own operational
    # record and stays freely editable. A company created the old,
    # free-form way (manufacturer_master_id is null) is unaffected --
    # its name was always this business's own to set.
    data = payload.model_dump()
    if company.manufacturer_master_id is not None:
        if data["name"] != company.name or data.get("gstin") != company.gstin:
            raise HTTPException(
                400,
                "This manufacturer's name and GSTIN come from the manufacturer master and can't be edited here -- "
                "revoke and re-authorise instead if you picked the wrong one.",
            )
    for k, v in data.items():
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
