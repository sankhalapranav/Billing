"""Shared manufacturer reference list and the per-business authorisation
limits GSTIN-level restrictions impose on it (brief §5.3), plus the
per-business authorised-district list district-based scheme-filing
restrictions check against (brief §5.4, enforced in scheme_files.py).

Both authorisation lists are capped at 2 *per business*, not per literal
GSTIN across businesses -- this app has no cross-business identity for
"the same GSTIN used twice" to check against (and, per Phase 3's own
tenant-isolation rules, deliberately never queries across businesses),
so "all users and devices must share the same restrictions" is satisfied
within a business (every membership sees the same list) rather than
across every business in the system that happens to share a GSTIN.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import (
    AuthorizedSchemeDistrict,
    Business,
    District,
    ManufacturerMasterEntry,
    ManufacturingCompany,
    Settings,
    User,
)
from app.routers.auth import current_user
from app.schemas import (
    AuthorizedDistrictIn,
    AuthorizedDistrictOut,
    AuthorizeManufacturerIn,
    ManufacturerMasterEntryOut,
)
from app.services.audit import log_action
from app.services.permissions import require_matching_business, require_permission

router = APIRouter(tags=["manufacturer-master"])

MAX_AUTHORIZED_MANUFACTURERS = 2
MAX_AUTHORIZED_DISTRICTS = 2


@router.get("/api/manufacturer-master", response_model=list[ManufacturerMasterEntryOut])
def search_manufacturer_master(
    search: str | None = None,
    contact_person: str | None = None,
    mobile: str | None = None,
    pin_code: str | None = None,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    """Read-only for every signed-in user regardless of permission --
    browsing the shared reference list to decide what to request isn't
    itself a GST-registration change (creating the authorisation is,
    see below, and stays manage_settings-gated).

    `search` matches the name (unchanged -- Settings.tsx's own
    authorise-a-manufacturer search already calls this with just that).
    `contact_person`/`mobile`/`pin_code` are additive filters for the
    dedicated Manufacturer Master List page, which needs to browse by
    more than name alone. `limit` defaults to the original 50 (kept so
    that existing caller's behaviour, and this response's shape, is
    unchanged) but can be raised -- capped at 500, comfortably above the
    174-row master this app ships with -- so that page can page through
    every row instead of only ever seeing the first 50 of a blank
    search. There's no `pin_code_candidates` column clean enough to
    offer this as a district filter (see _seed_manufacturer_master's own
    docstring: district was deliberately left blank in the source data,
    never invented), so this stays a PIN-code substring match only.
    """
    q = db.query(ManufacturerMasterEntry)
    if search:
        q = q.filter(ManufacturerMasterEntry.name.ilike(f"%{search}%"))
    if contact_person:
        q = q.filter(ManufacturerMasterEntry.contact_person.ilike(f"%{contact_person}%"))
    if mobile:
        q = q.filter(ManufacturerMasterEntry.mobile.ilike(f"%{mobile}%"))
    if pin_code:
        q = q.filter(ManufacturerMasterEntry.pin_code_candidates.ilike(f"%{pin_code}%"))
    capped_limit = max(1, min(limit, 500))
    return q.order_by(ManufacturerMasterEntry.name).limit(capped_limit).all()


def _active_gstin(db: Session, business: Business) -> str | None:
    settings = db.query(Settings).filter(Settings.business_id == business.id).first()
    return (settings.gstin or None) if settings else None


@router.get("/api/businesses/{business_id}/authorized-manufacturers")
def list_authorized_manufacturers(
    business_id: int, db: Session = Depends(get_db), business: Business = Depends(require_permission("manage_settings"))
):
    require_matching_business(business_id, business)
    companies = (
        db.query(ManufacturingCompany)
        .filter(ManufacturingCompany.business_id == business.id, ManufacturingCompany.manufacturer_master_id.isnot(None))
        .all()
    )
    return [{"manufacturing_company_id": c.id, "manufacturer_master_id": c.manufacturer_master_id, "name": c.name} for c in companies]


@router.post("/api/businesses/{business_id}/authorized-manufacturers")
def authorize_manufacturer(
    business_id: int,
    payload: AuthorizeManufacturerIn,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
    business: Business = Depends(require_permission("manage_settings")),
):
    require_matching_business(business_id, business)
    gstin = _active_gstin(db, business)
    if not gstin:
        raise HTTPException(400, "Set your GST registration (GSTIN) in Settings before authorising manufacturers.")
    master_entry = db.get(ManufacturerMasterEntry, payload.manufacturer_master_id)
    if not master_entry:
        raise HTTPException(404, "Manufacturer not found")

    existing = (
        db.query(ManufacturingCompany)
        .filter(ManufacturingCompany.business_id == business.id, ManufacturingCompany.manufacturer_master_id.isnot(None))
        .all()
    )
    if any(c.manufacturer_master_id == master_entry.id for c in existing):
        raise HTTPException(400, "This manufacturer is already authorised for your GST registration.")
    if len(existing) >= MAX_AUTHORIZED_MANUFACTURERS:
        raise HTTPException(
            400,
            f"Your GST registration ({gstin}) already has {MAX_AUTHORIZED_MANUFACTURERS} authorised manufacturers. "
            "Remove one before adding another.",
        )

    company = ManufacturingCompany(
        business_id=business.id,
        name=master_entry.name,
        address=master_entry.address,
        manufacturer_master_id=master_entry.id,
    )
    db.add(company)
    log_action(db, business.id, user.id, "authorize_manufacturer", f"{master_entry.name} (GSTIN {gstin})")
    db.commit()
    db.refresh(company)
    return {"manufacturing_company_id": company.id, "manufacturer_master_id": master_entry.id, "name": company.name}


@router.delete("/api/businesses/{business_id}/authorized-manufacturers/{manufacturing_company_id}")
def revoke_authorized_manufacturer(
    business_id: int,
    manufacturing_company_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
    business: Business = Depends(require_permission("manage_settings")),
):
    require_matching_business(business_id, business)
    company = db.get(ManufacturingCompany, manufacturing_company_id)
    if not company or company.business_id != business.id or not company.manufacturer_master_id:
        raise HTTPException(404, "Authorised manufacturer not found")
    # Revoking the authorisation only clears the link -- the company row
    # (and every purchase/scheme-file/etc. that already points at it)
    # stays exactly as crops.py's own delete_company already protects,
    # so a revoked manufacturer's past transactions are never disturbed.
    company.manufacturer_master_id = None
    log_action(db, business.id, user.id, "revoke_manufacturer_authorization", company.name)
    db.commit()
    return {"ok": True}


@router.get("/api/businesses/{business_id}/authorized-districts", response_model=list[AuthorizedDistrictOut])
def list_authorized_districts(
    business_id: int, db: Session = Depends(get_db), business: Business = Depends(require_permission("manage_settings"))
):
    require_matching_business(business_id, business)
    rows = (
        db.query(AuthorizedSchemeDistrict, District)
        .join(District, District.id == AuthorizedSchemeDistrict.district_id)
        .filter(AuthorizedSchemeDistrict.business_id == business.id)
        .all()
    )
    return [
        {"id": a.id, "district_id": d.id, "district_name_en": d.name_en, "district_name_mr": d.name_mr} for a, d in rows
    ]


@router.post("/api/businesses/{business_id}/authorized-districts", response_model=AuthorizedDistrictOut)
def authorize_district(
    business_id: int,
    payload: AuthorizedDistrictIn,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
    business: Business = Depends(require_permission("manage_settings")),
):
    require_matching_business(business_id, business)
    gstin = _active_gstin(db, business)
    if not gstin:
        raise HTTPException(400, "Set your GST registration (GSTIN) in Settings before authorising districts for scheme filing.")
    district = db.get(District, payload.district_id)
    if not district:
        raise HTTPException(404, "District not found")

    existing = db.query(AuthorizedSchemeDistrict).filter(AuthorizedSchemeDistrict.business_id == business.id).all()
    if any(a.district_id == district.id for a in existing):
        raise HTTPException(400, "This district is already authorised for your GST registration.")
    if len(existing) >= MAX_AUTHORIZED_DISTRICTS:
        raise HTTPException(
            400,
            f"Your GST registration ({gstin}) already has {MAX_AUTHORIZED_DISTRICTS} authorised districts. "
            "Remove one before adding another.",
        )

    row = AuthorizedSchemeDistrict(business_id=business.id, district_id=district.id, authorized_by_user_id=user.id)
    db.add(row)
    log_action(db, business.id, user.id, "authorize_scheme_district", f"{district.name_en} (GSTIN {gstin})")
    db.commit()
    db.refresh(row)
    return {"id": row.id, "district_id": district.id, "district_name_en": district.name_en, "district_name_mr": district.name_mr}


@router.delete("/api/businesses/{business_id}/authorized-districts/{authorization_id}")
def revoke_authorized_district(
    business_id: int,
    authorization_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
    business: Business = Depends(require_permission("manage_settings")),
):
    require_matching_business(business_id, business)
    row = db.get(AuthorizedSchemeDistrict, authorization_id)
    if not row or row.business_id != business.id:
        raise HTTPException(404, "Authorised district not found")
    district = db.get(District, row.district_id)
    db.delete(row)
    log_action(db, business.id, user.id, "revoke_scheme_district_authorization", district.name_en if district else str(row.district_id))
    db.commit()
    return {"ok": True}
