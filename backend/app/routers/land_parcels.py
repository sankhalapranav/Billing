from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import (
    Business,
    Design,
    DesignSelectionPolygon,
    DesignSelectionPolygonCorner,
    District,
    Farmer,
    GovtRecordLink,
    LandParcel,
    LandParcelCorner,
    Settings,
    Taluka,
    User,
    Village,
)
from app.routers.auth import current_user
from app.schemas import (
    CornerIn,
    DesignSelectionPolygonIn,
    DesignSelectionPolygonOut,
    GovtRecordLinkOut,
    LandParcelIn,
    LandParcelOut,
    SetCornersIn,
)
from app.services import geometry
from app.services.audit import log_action
from app.services.boundary_validation import BoundaryValidationError, validate_boundary_corners
from app.services.conflict import check_not_modified_since
from app.services.parcel_selection import SelectionValidationError, remaining_area_ha, validate_and_measure

# A 7/12-vs-mapped-area difference beyond this percentage requires the
# operator to explicitly confirm before the boundary save is accepted --
# never auto-rejected (a government 7/12 record can itself be outdated),
# and never silently accepted either.
AREA_MISMATCH_CONFIRM_THRESHOLD_PCT = 20.0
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
def set_corners(
    parcel_id: int,
    payload: SetCornersIn,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
    user: User = Depends(current_user),
):
    parcel = _get_owned_parcel(db, parcel_id, business)
    if parcel.original_boundary_locked:
        raise HTTPException(
            400,
            "This parcel's boundary is locked to protect a fetched/surveyed result from an "
            "accidental re-tap. Unlock it first (POST /land-parcels/{id}/unlock-boundary) if you "
            "really need to replace it.",
        )

    corners = payload.corners

    # Validate BEFORE touching the database at all -- a hard rejection
    # (invalid lat/lon, self-intersecting corners) or an unconfirmed
    # material area mismatch must never leave a partial write behind.
    try:
        check = validate_boundary_corners([c.model_dump() for c in corners])
    except BoundaryValidationError as e:
        raise HTTPException(400, str(e)) from e

    if parcel.area_712_ha and check.area_ha:
        diff_ha = abs(check.area_ha - parcel.area_712_ha)
        diff_pct = diff_ha / parcel.area_712_ha * 100
        if diff_pct > AREA_MISMATCH_CONFIRM_THRESHOLD_PCT and not payload.confirm_area_mismatch:
            # A structured detail (not just a prose string) so the UI can show the
            # real numbers and offer an explicit "confirm and save anyway" retry,
            # instead of parsing a sentence back apart.
            raise HTTPException(
                409,
                {
                    "code": "area_mismatch_confirmation_required",
                    "message": (
                        f"The mapped area ({check.area_ha:.4f} ha) differs from the 7/12 area "
                        f"({parcel.area_712_ha:.4f} ha) by {diff_ha:.4f} ha ({diff_pct:.1f}%). "
                        "This is large enough that it's likely a misplaced corner, not normal survey "
                        "variation -- re-check the marked corners, or confirm explicitly if this is "
                        "correct (the map geometry is never overwritten by the 7/12 figure, and the "
                        "7/12 figure is never changed to match it either)."
                    ),
                    "area_map_ha": round(check.area_ha, 4),
                    "area_712_ha": round(parcel.area_712_ha, 4),
                    "diff_ha": round(diff_ha, 4),
                    "diff_pct": round(diff_pct, 1),
                },
            )

    old_corner_count = len(parcel.corners)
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

    parcel.boundary_source = payload.boundary_source
    parcel.boundary_verification_status = payload.boundary_verification_status
    parcel.boundary_provider_name = payload.boundary_provider_name
    parcel.boundary_retrieved_at = datetime.now(timezone.utc)

    log_action(
        db,
        business.id,
        user.id,
        "land_parcel.boundary_set",
        f"parcel_id={parcel_id} corners={old_corner_count}->{len(corners)} source={payload.boundary_source}"
        + (f" confirmed_mismatch={payload.confirm_area_mismatch}" if payload.confirm_area_mismatch else ""),
    )
    db.commit()
    db.refresh(parcel)
    # Transient, not persisted -- see LandParcelOut.boundary_warnings.
    parcel.boundary_warnings = [w.message for w in check.warnings]
    return parcel


@router.post("/{parcel_id}/lock-boundary", response_model=LandParcelOut)
def lock_boundary(parcel_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business), user: User = Depends(current_user)):
    parcel = _get_owned_parcel(db, parcel_id, business)
    parcel.original_boundary_locked = True
    log_action(db, business.id, user.id, "land_parcel.boundary_locked", f"parcel_id={parcel_id}")
    db.commit()
    db.refresh(parcel)
    return parcel


@router.post("/{parcel_id}/unlock-boundary", response_model=LandParcelOut)
def unlock_boundary(parcel_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business), user: User = Depends(current_user)):
    parcel = _get_owned_parcel(db, parcel_id, business)
    parcel.original_boundary_locked = False
    log_action(db, business.id, user.id, "land_parcel.boundary_unlocked", f"parcel_id={parcel_id}")
    db.commit()
    db.refresh(parcel)
    return parcel


@router.get("/{parcel_id}/selections")
def list_selections(parcel_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    parcel = _get_owned_parcel(db, parcel_id, business)
    selections = db.query(DesignSelectionPolygon).filter(DesignSelectionPolygon.land_parcel_id == parcel_id).all()
    parcel_corners = [{"latitude": c.latitude, "longitude": c.longitude} for c in parcel.corners]
    all_sets = [[{"latitude": c.latitude, "longitude": c.longitude} for c in s.corners] for s in selections]
    return {
        "selections": [DesignSelectionPolygonOut.model_validate(s) for s in selections],
        "original_area_ha": parcel.area_map_ha,
        "remaining_area_ha": remaining_area_ha(parcel_corners, all_sets),
    }


@router.post("/{parcel_id}/selections", response_model=DesignSelectionPolygonOut)
def create_selection(
    parcel_id: int,
    payload: DesignSelectionPolygonIn,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
    user: User = Depends(current_user),
):
    parcel = _get_owned_parcel(db, parcel_id, business)
    parcel_corners = [{"latitude": c.latitude, "longitude": c.longitude} for c in parcel.corners]
    existing = db.query(DesignSelectionPolygon).filter(DesignSelectionPolygon.land_parcel_id == parcel_id).all()
    other_sets = [[{"latitude": c.latitude, "longitude": c.longitude} for c in s.corners] for s in existing]
    candidate_corners = [c.model_dump() for c in payload.corners]

    try:
        measured = validate_and_measure(parcel_corners, candidate_corners, other_sets, payload.allow_overlap)
    except SelectionValidationError as e:
        raise HTTPException(400, str(e)) from e

    selection = DesignSelectionPolygon(
        land_parcel_id=parcel_id,
        name=payload.name,
        selected_area_ha=measured.selected_area_ha,
        overlap_authorized=payload.allow_overlap,
        created_by_user_id=user.id,
    )
    db.add(selection)
    db.flush()
    for v in payload.corners:
        db.add(DesignSelectionPolygonCorner(design_selection_polygon_id=selection.id, **v.model_dump()))
    log_action(
        db, business.id, user.id, "land_parcel.selection_created",
        f"parcel_id={parcel_id} name={payload.name} area_ha={measured.selected_area_ha}",
    )
    db.commit()
    db.refresh(selection)
    return selection


@router.put("/{parcel_id}/selections/{selection_id}", response_model=DesignSelectionPolygonOut)
def update_selection(
    parcel_id: int,
    selection_id: int,
    payload: DesignSelectionPolygonIn,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
    user: User = Depends(current_user),
):
    parcel = _get_owned_parcel(db, parcel_id, business)
    selection = db.get(DesignSelectionPolygon, selection_id)
    if not selection or selection.land_parcel_id != parcel_id:
        raise HTTPException(404, "Selection not found")

    parcel_corners = [{"latitude": c.latitude, "longitude": c.longitude} for c in parcel.corners]
    other = (
        db.query(DesignSelectionPolygon)
        .filter(DesignSelectionPolygon.land_parcel_id == parcel_id, DesignSelectionPolygon.id != selection_id)
        .all()
    )
    other_sets = [[{"latitude": c.latitude, "longitude": c.longitude} for c in s.corners] for s in other]
    candidate_corners = [c.model_dump() for c in payload.corners]

    try:
        measured = validate_and_measure(parcel_corners, candidate_corners, other_sets, payload.allow_overlap)
    except SelectionValidationError as e:
        raise HTTPException(400, str(e)) from e

    selection.name = payload.name
    selection.selected_area_ha = measured.selected_area_ha
    selection.overlap_authorized = payload.allow_overlap
    db.query(DesignSelectionPolygonCorner).filter(
        DesignSelectionPolygonCorner.design_selection_polygon_id == selection_id
    ).delete()
    db.flush()
    for v in payload.corners:
        db.add(DesignSelectionPolygonCorner(design_selection_polygon_id=selection_id, **v.model_dump()))

    # The selection's geometry just changed -- any design already
    # generated from it was clipped to the OLD polygon, so its stored
    # layout no longer reflects what this selection now covers. Flag it
    # rather than leaving a stale layout looking current (Task 4: "editing
    # a selection invalidates affected generated designs appropriately").
    # Re-running /generate on that design clears this by setting status
    # back to "generated" (designs.py).
    stale_designs = db.query(Design).filter(Design.design_selection_polygon_id == selection_id).all()
    for d in stale_designs:
        d.status = "stale"

    log_action(
        db, business.id, user.id, "land_parcel.selection_updated",
        f"selection_id={selection_id} stale_designs={[d.id for d in stale_designs]}",
    )
    db.commit()
    db.refresh(selection)
    return selection


@router.delete("/{parcel_id}/selections/{selection_id}")
def delete_selection(
    parcel_id: int,
    selection_id: int,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
    user: User = Depends(current_user),
):
    _get_owned_parcel(db, parcel_id, business)
    selection = db.get(DesignSelectionPolygon, selection_id)
    if not selection or selection.land_parcel_id != parcel_id:
        raise HTTPException(404, "Selection not found")

    linked_design_count = (
        db.query(Design).filter(Design.design_selection_polygon_id == selection_id).count()
    )
    if linked_design_count:
        raise HTTPException(
            400,
            f"This selection is used by {linked_design_count} drip design(s) -- switch those designs to "
            "a different installation area (or the full parcel) before deleting it, so a generated layout "
            "never silently loses track of which area it was for.",
        )

    db.delete(selection)
    log_action(db, business.id, user.id, "land_parcel.selection_deleted", f"selection_id={selection_id}")
    db.commit()
    return {"ok": True}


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
