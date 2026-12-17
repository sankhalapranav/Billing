from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Business, Farmer, LandParcel, Scheme, SchemeFile, SchemeSettings, SchemeSubsidyRate, Village
from app.schemas import SchemeOut, SubsidyRateIn, SubsidyRateOut
from app.services.permissions import require_permission
from app.services.status_pipeline import stages_for_scheme_code
from app.services.tenancy import get_active_business

router = APIRouter(prefix="/api/schemes", tags=["schemes"])


@router.get("", response_model=list[SchemeOut])
def list_schemes(db: Session = Depends(get_db)):
    return db.query(Scheme).order_by(Scheme.id).all()


@router.get("/{scheme_id}/dashboard")
def dashboard(
    scheme_id: int,
    date_from: str | None = None,
    date_to: str | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    scheme = db.get(Scheme, scheme_id)
    if not scheme:
        raise HTTPException(404, "Scheme not found")
    q = db.query(SchemeFile).filter(SchemeFile.scheme_id == scheme_id, SchemeFile.business_id == business.id)
    # application_date is a plain "YYYY-MM-DD" string column -- lexical
    # comparison sorts it correctly without a date cast.
    if date_from:
        q = q.filter(SchemeFile.application_date >= date_from)
    if date_to:
        q = q.filter(SchemeFile.application_date <= date_to)
    if search:
        like = f"%{search}%"
        q = q.join(Farmer, Farmer.id == SchemeFile.farmer_id).filter(
            or_(Farmer.name.ilike(like), Farmer.mobile.ilike(like), SchemeFile.file_number.ilike(like))
        )
    files = q.all()

    stage_counts = {s: 0 for s in stages_for_scheme_code(scheme.code)}
    for f in files:
        if f.status in stage_counts:
            stage_counts[f.status] += 1

    total_area = sum(f.irrigation_area_ha or 0 for f in files)

    by_village: dict[str, dict] = {}
    by_crop: dict[str, dict] = {}
    for f in files:
        parcel = db.get(LandParcel, f.land_parcel_id) if f.land_parcel_id else None
        village_name = "-"
        if parcel and parcel.village_id:
            v = db.get(Village, parcel.village_id)
            village_name = v.name_en if v else "-"
        by_village.setdefault(village_name, {"count": 0, "area_ha": 0.0})
        by_village[village_name]["count"] += 1
        by_village[village_name]["area_ha"] += f.irrigation_area_ha or 0

    return {
        "files_count": len(files),
        "area_covered_ha": round(total_area, 2),
        "stage_counts": stage_counts,
        "by_village": [{"village": k, **v} for k, v in by_village.items()],
    }


@router.get("/{scheme_id}/settings")
def get_settings(scheme_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    settings = (
        db.query(SchemeSettings)
        .filter(SchemeSettings.scheme_id == scheme_id, SchemeSettings.business_id == business.id)
        .first()
    )
    if not settings:
        raise HTTPException(404, "Scheme settings not found")
    return {
        "hsn_no": settings.hsn_no,
        "financial_year": settings.financial_year,
        "jurisdiction_town": settings.jurisdiction_town,
        "cgst_pct": settings.cgst_pct,
        "sgst_pct": settings.sgst_pct,
    }


@router.get("/{scheme_id}/subsidy-rates", response_model=list[SubsidyRateOut])
def list_subsidy_rates(scheme_id: int, db: Session = Depends(get_db)):
    return (
        db.query(SchemeSubsidyRate)
        .filter(SchemeSubsidyRate.scheme_id == scheme_id)
        .order_by(SchemeSubsidyRate.effective_from.desc())
        .all()
    )


@router.post("/{scheme_id}/subsidy-rates", response_model=SubsidyRateOut)
def add_subsidy_rate(
    scheme_id: int,
    payload: SubsidyRateIn,
    db: Session = Depends(get_db),
    # SchemeSubsidyRate has no business_id of its own -- it's shared
    # reference data every business's BOQ/dashboard reads (see
    # list_subsidy_rates above, also unscoped by design). That used to
    # mean this endpoint had NO gate at all: any authenticated account
    # from ANY business -- including one that had just self-registered
    # moments earlier -- could silently change the subsidy rate every
    # OTHER business's farmers get quoted from here on. Requiring
    # manage_settings at least confines it to an elevated role within
    # SOME business, matching the bar every other settings-like
    # endpoint in this app already holds, rather than leaving this one
    # the sole fully public write in the whole API.
    business: Business = Depends(require_permission("manage_settings")),
):
    if not db.get(Scheme, scheme_id):
        raise HTTPException(404, "Scheme not found")
    # Rates are added, never edited — old files keep the revision they were claimed under.
    db.query(SchemeSubsidyRate).filter(SchemeSubsidyRate.scheme_id == scheme_id).update({"is_active": False})
    rate = SchemeSubsidyRate(scheme_id=scheme_id, is_active=True, **payload.model_dump())
    db.add(rate)
    db.commit()
    db.refresh(rate)
    return rate
