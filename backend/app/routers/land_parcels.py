from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Business, District, Farmer, GovtRecordLink, LandParcel, LandParcelCorner, Settings, Taluka, Village
from app.schemas import CornerIn, GovtRecordLinkOut, LandParcelIn, LandParcelOut
from app.services import geometry
from app.services.conflict import check_not_modified_since
from app.services.survey_lookup import SurveyLookupError, lookup_survey_number
from app.services.tenancy import get_active_business

router = APIRouter(prefix="/api/land-parcels", tags=["land-parcels"])


def _get_owned_parcel(db: Session, parcel_id: int, business: Business) -> LandParcel:
    parcel = db.get(LandParcel, parcel_id)
    if not parcel or parcel.business_id != business.id:
        raise HTTPException(404, "Land parcel not found")
    return parcel


@router.post("", response_model=LandParcelOut)
def create_land_parcel(payload: LandParcelIn, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    farmer = db.get(Farmer, payload.farmer_id)
    if not farmer or farmer.business_id != business.id:
        raise HTTPException(404, "Farmer not found")
    parcel = LandParcel(**payload.model_dump(), business_id=business.id)
    db.add(parcel)
    db.commit()
    db.refresh(parcel)
    return parcel


@router.get("/survey-lookup")
def survey_lookup(
    district_id: int,
    taluka_id: int,
    village_id: int,
    survey_no: str,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    """Optional shortcut (Settings > Survey Number Lookup) that fetches a
    plot's 4 corners from an external land-records lookup instead of
    tapping them on the map -- see app/services/survey_lookup.py for
    what's actually implemented and its caveats. Registered before
    GET /{parcel_id} so "survey-lookup" is never swallowed as a
    (non-numeric, so 422) parcel id."""
    district = db.get(District, district_id)
    taluka = db.get(Taluka, taluka_id)
    village = db.get(Village, village_id)
    if not district or not taluka or not village:
        raise HTTPException(404, "District, taluka or village not found")

    settings = db.query(Settings).filter(Settings.business_id == business.id).first()
    try:
        result = lookup_survey_number(
            settings.survey_lookup_provider if settings else None,
            settings.survey_lookup_api_key if settings else None,
            district.name_en,
            taluka.name_en,
            village.name_en,
            survey_no,
        )
    except SurveyLookupError as e:
        raise HTTPException(400, str(e))
    return {"corners": result.corners, "area_ha": result.area_ha}


@router.get("/{parcel_id}", response_model=LandParcelOut)
def get_land_parcel(parcel_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    return _get_owned_parcel(db, parcel_id, business)


@router.put("/{parcel_id}", response_model=LandParcelOut)
def update_land_parcel(
    parcel_id: int,
    payload: LandParcelIn,
    expected_updated_at: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    parcel = _get_owned_parcel(db, parcel_id, business)
    check_not_modified_since(parcel.updated_at, expected_updated_at, LandParcelOut.model_validate(parcel).model_dump(mode="json"))
    for k, v in payload.model_dump().items():
        setattr(parcel, k, v)
    db.commit()
    db.refresh(parcel)
    return parcel


@router.put("/{parcel_id}/corners", response_model=LandParcelOut)
def set_corners(parcel_id: int, corners: list[CornerIn], db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    parcel = _get_owned_parcel(db, parcel_id, business)

    db.query(LandParcelCorner).filter(LandParcelCorner.land_parcel_id == parcel_id).delete()
    for c in corners:
        db.add(LandParcelCorner(land_parcel_id=parcel_id, **c.model_dump()))
    db.flush()

    if len(corners) >= 3:
        field = geometry.project_corners([c.model_dump() for c in corners])
        parcel.area_map_ha = geometry.field_area_ha(field)  # kept separate from area_712_ha — never overwrites it
    else:
        # Fewer than 3 corners can't form a polygon -- always clear any
        # previous map-derived area rather than leaving a stale number
        # from an earlier (possibly bad) save on screen.
        parcel.area_map_ha = None
    db.commit()
    db.refresh(parcel)
    return parcel


@router.get("/{parcel_id}/geometry")
def get_geometry(parcel_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    parcel = _get_owned_parcel(db, parcel_id, business)
    corners = [{"latitude": c.latitude, "longitude": c.longitude} for c in parcel.corners]
    if len(corners) < 3:
        return {
            "status": "insufficient_points",
            "message": "Fewer than 3 field corners have been marked yet.",
            "area_712_ha": parcel.area_712_ha,
            "area_map_ha": None,
        }
    field = geometry.project_corners(corners)
    return {
        "status": "ok",
        "area_712_ha": parcel.area_712_ha,
        "area_map_ha": geometry.field_area_ha(field),
        "side_lengths_m": geometry.side_lengths_m(field),
        "points_m": field.points_m,
        "epsg": field.epsg,
    }


@router.post("/{parcel_id}/seven-twelve")
def upload_seven_twelve(parcel_id: int, file: UploadFile, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    parcel = _get_owned_parcel(db, parcel_id, business)
    parcel.seven_twelve_pdf_path = file.filename or "7_12.pdf"
    parcel.seven_twelve_pdf_data = file.file.read()
    parcel.seven_twelve_pdf_content_type = file.content_type
    db.commit()
    return {"file_path": parcel.seven_twelve_pdf_path}


govt_router = APIRouter(prefix="/api/govt-record-links", tags=["land-parcels"])


@govt_router.get("", response_model=list[GovtRecordLinkOut])
def list_govt_links(db: Session = Depends(get_db)):
    return (
        db.query(GovtRecordLink)
        .filter(GovtRecordLink.is_active.is_(True))
        .order_by(GovtRecordLink.sort_order)
        .all()
    )
