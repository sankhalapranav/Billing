"""District-based scheme-filing restriction (brief §5.4): a business's
authorised-district list (app/routers/manufacturer_master.py, capped at
2, set up only once a GSTIN is on file) limits which districts it may
file government-scheme paperwork for -- never farmer/land records, never
ordinary sales or quotations, which brief §5.4 explicitly keeps open in
every district regardless of this restriction.

A business that hasn't set up any authorised districts yet (the common
case for every install that predates this feature, or simply hasn't
registered a GSTIN) is never restricted -- there's nothing to check
against, so scheme filing behaves exactly as before until an owner
opts in by authorising districts in Settings.
"""
from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import AuthorizedSchemeDistrict, Business, LandParcel

RESTRICTION_MESSAGE = (
    "This farmer's land district is not registered under your GST registration. "
    "You can manage farmer details, but scheme filing and subsidy processing are not permitted for this district."
)


def require_district_authorized_for_filing(db: Session, business: Business, district_id: int | None) -> None:
    if district_id is None:
        return
    authorized_ids = {
        row.district_id
        for row in db.query(AuthorizedSchemeDistrict).filter(AuthorizedSchemeDistrict.business_id == business.id)
    }
    if not authorized_ids:
        return
    if district_id not in authorized_ids:
        raise HTTPException(403, RESTRICTION_MESSAGE)


def land_parcel_district_id(db: Session, land_parcel_id: int | None) -> int | None:
    if land_parcel_id is None:
        return None
    parcel = db.get(LandParcel, land_parcel_id)
    return parcel.district_id if parcel else None
