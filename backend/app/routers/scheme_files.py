from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Business, Farmer, FarmerDocument, JointHolder, LandParcel, Scheme, SchemeFile, SchemeSubsidyRate, User
from app.routers.auth import current_user
from app.services.document_checklist import document_checklist, pending_gating_documents
from app.services.lateral_rule import enforce_lateral_size
from app.schemas import (
    DocumentChecklistItemOut,
    FilingStatusSummaryOut,
    JointHolderIn,
    JointHolderOut,
    SchemeFileIn,
    SchemeFileOut,
    StatusAdvanceIn,
    StatusPipelineStageOut,
)
from app.services.conflict import check_not_modified_since
from app.services.district_restriction import land_parcel_district_id, require_district_authorized_for_filing
from app.services.filing_summary import filing_status_summary
from app.services.numbering import allocate_numbered_row, next_scheme_file_number
from app.services.status_pipeline import STAGE_DATE_FIELD, STAGE_LABELS, stages_for_scheme_code
from app.services.tenancy import get_active_business

router = APIRouter(prefix="/api/scheme-files", tags=["scheme-files"])


def _get_owned_scheme_file(db: Session, file_id: int, business: Business) -> SchemeFile:
    sf = db.get(SchemeFile, file_id)
    if not sf or sf.business_id != business.id:
        raise HTTPException(404, "Scheme file not found")
    return sf

# Which stage each manual "advance" button moves a file into, and which
# date field on the record remembers when the shop clicked it. Presanction
# has its own richer endpoint (a letter upload, not just a date) so it is
# deliberately excluded here even though it's part of every sequence.
_STATUS_ADVANCE_DATE_FIELD = {k: v for k, v in STAGE_DATE_FIELD.items() if k != "presanction_received"}

# The only two stages an actual rupee amount means anything for -- what
# was actually claimed from / released by the government, as distinct
# from Quotation.subsidy_paise's own up-front estimate.
_STATUS_ADVANCE_AMOUNT_FIELD = {
    "subsidy_claimed": "subsidy_claimed_amount_paise",
    "subsidy_received": "subsidy_received_amount_paise",
}


@router.get("", response_model=list[SchemeFileOut])
def list_scheme_files(
    scheme_id: int | None = None,
    status: str | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    q = db.query(SchemeFile).filter(SchemeFile.business_id == business.id)
    if scheme_id:
        q = q.filter(SchemeFile.scheme_id == scheme_id)
    if status:
        q = q.filter(SchemeFile.status == status)
    if search:
        like = f"%{search}%"
        q = q.join(Farmer, Farmer.id == SchemeFile.farmer_id).filter(
            or_(Farmer.name.ilike(like), Farmer.mobile.ilike(like), SchemeFile.file_number.ilike(like))
        )
    return q.order_by(SchemeFile.id.desc()).all()


@router.post("", response_model=SchemeFileOut)
def create_scheme_file(payload: SchemeFileIn, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    farmer = db.get(Farmer, payload.farmer_id)
    scheme = db.get(Scheme, payload.scheme_id)
    if not farmer or farmer.business_id != business.id or not scheme:
        raise HTTPException(404, "Farmer or scheme not found")
    if not scheme.is_built:
        # A scheme that exists only for reference (RKVY today) has no
        # real document/pipeline/subsidy-rate workflow behind it -- see
        # papers.py's own fallback-to-POCRA-papers comment for what
        # actually happens to a filing under one of these if this isn't
        # blocked: it would silently print PoCRA's Annexures mislabeled
        # as the wrong scheme, never a genuine filing.
        raise HTTPException(400, f"{scheme.name_en} is not yet configured for filing -- reference only.")

    year = datetime.now().year
    active_rate = (
        db.query(SchemeSubsidyRate)
        .filter(SchemeSubsidyRate.scheme_id == scheme.id, SchemeSubsidyRate.is_active.is_(True))
        .order_by(SchemeSubsidyRate.effective_from.desc())
        .first()
    )

    require_district_authorized_for_filing(db, business, land_parcel_district_id(db, payload.land_parcel_id))

    data = payload.model_dump()

    def _build(file_number: str) -> SchemeFile:
        sf = SchemeFile(
            **data,
            business_id=business.id,
            file_number=file_number,
            financial_year=f"{year}-{str(year + 1)[-2:]}",
            subsidy_rate_id=active_rate.id if active_rate else None,
            last_saved_at=datetime.now(timezone.utc).isoformat(),
        )
        db.add(sf)
        return sf

    scheme_file = allocate_numbered_row(db, lambda db: next_scheme_file_number(db, business.id, scheme.code, year), _build)
    db.commit()
    db.refresh(scheme_file)
    return scheme_file


@router.get("/{file_id}", response_model=SchemeFileOut)
def get_scheme_file(file_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    return _get_owned_scheme_file(db, file_id, business)


@router.put("/{file_id}", response_model=SchemeFileOut)
def update_scheme_file(
    file_id: int,
    payload: SchemeFileIn,
    expected_updated_at: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    sf = _get_owned_scheme_file(db, file_id, business)
    check_not_modified_since(sf.updated_at, expected_updated_at, SchemeFileOut.model_validate(sf).model_dump(mode="json"))
    require_district_authorized_for_filing(db, business, land_parcel_district_id(db, payload.land_parcel_id))
    scheme = db.get(Scheme, payload.scheme_id)
    if not scheme:
        raise HTTPException(404, "Scheme not found")
    if not scheme.is_built:
        raise HTTPException(400, f"{scheme.name_en} is not yet configured for filing -- reference only.")
    data = payload.model_dump()
    data["lateral_size"] = enforce_lateral_size(data.get("irrigation_area_ha"), data.get("lateral_size"))
    for k, v in data.items():
        setattr(sf, k, v)
    sf.last_saved_at = datetime.now(timezone.utc).isoformat()
    db.commit()
    db.refresh(sf)
    return sf


@router.delete("/{file_id}")
def delete_scheme_file(file_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    sf = _get_owned_scheme_file(db, file_id, business)
    db.delete(sf)
    db.commit()
    return {"ok": True}


@router.get("/{file_id}/checklist")
def checklist(file_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    """Returns translation *keys*, not display text -- the frontend looks
    each one up via `t("checklist." + key)` so this list reads correctly
    in whichever language the operator has selected. Sending English
    strings straight from the backend, as this endpoint used to, could
    never be translated no matter how complete the frontend's own i18n
    coverage got."""
    sf = _get_owned_scheme_file(db, file_id, business)
    farmer = db.get(Farmer, sf.farmer_id)
    parcel = db.get(LandParcel, sf.land_parcel_id) if sf.land_parcel_id else None

    items: list[str] = []
    if not (farmer and farmer.farmer_identity_number):
        items.append("farmer_identity_number")
    if not sf.pump_capacity_hp:
        items.append("pump_capacity")
    if not sf.manufacturing_company_id:
        items.append("manufacturing_company")
    if not parcel or len(parcel.corners) < 4:
        items.append("field_corners")
    return {"items": items}


@router.get("/{file_id}/document-checklist", response_model=list[DocumentChecklistItemOut])
def get_document_checklist(file_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    """Distinguishes "the farmer handed this document in" from "the shop
    actually verified it" -- Delivery Challan creation is gated on the
    latter, not just the former (see delivery_challans.py)."""
    sf = _get_owned_scheme_file(db, file_id, business)
    return document_checklist(db, sf)


@router.get("/{file_id}/joint-holders", response_model=list[JointHolderOut])
def list_joint_holders(file_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    _get_owned_scheme_file(db, file_id, business)
    return db.query(JointHolder).filter(JointHolder.scheme_file_id == file_id).order_by(JointHolder.id).all()


@router.post("/{file_id}/joint-holders", response_model=JointHolderOut)
def add_joint_holder(file_id: int, payload: JointHolderIn, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    _get_owned_scheme_file(db, file_id, business)
    holder = JointHolder(scheme_file_id=file_id, **payload.model_dump())
    db.add(holder)
    db.commit()
    db.refresh(holder)
    return holder


@router.put("/{file_id}/joint-holders/{holder_id}", response_model=JointHolderOut)
def update_joint_holder(file_id: int, holder_id: int, payload: JointHolderIn, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    _get_owned_scheme_file(db, file_id, business)
    holder = db.get(JointHolder, holder_id)
    if not holder or holder.scheme_file_id != file_id:
        raise HTTPException(404, "Joint holder not found")
    for k, v in payload.model_dump().items():
        setattr(holder, k, v)
    db.commit()
    db.refresh(holder)
    return holder


@router.delete("/{file_id}/joint-holders/{holder_id}")
def delete_joint_holder(file_id: int, holder_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    _get_owned_scheme_file(db, file_id, business)
    holder = db.get(JointHolder, holder_id)
    if not holder or holder.scheme_file_id != file_id:
        raise HTTPException(404, "Joint holder not found")
    db.delete(holder)
    db.commit()
    return {"ok": True}


@router.post("/{file_id}/advance/{target_status}", response_model=SchemeFileOut)
def advance_status(
    file_id: int,
    target_status: str,
    payload: StatusAdvanceIn,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    """Moves a file one step through its scheme's own pipeline -- POCRA
    and MahaDBT/PMKSY don't share one sequence (status_pipeline.py) -- on
    a manual button click, never automatically. Only the exact next stage
    after the file's current one, in that scheme's sequence, is accepted,
    so the shop can't skip a step or click the same button twice."""
    if target_status not in _STATUS_ADVANCE_DATE_FIELD:
        raise HTTPException(400, "Not a manually-advanceable status")
    sf = _get_owned_scheme_file(db, file_id, business)
    # Revalidate here too (brief §5.4's "during approval/submission"),
    # not just at create/update -- an authorised-district list set up
    # *after* a file was already created shouldn't block it retroactively
    # mid-edit, but it must stop a restricted file from actually
    # progressing through the government pipeline from this point on.
    require_district_authorized_for_filing(db, business, land_parcel_district_id(db, sf.land_parcel_id))

    scheme = db.get(Scheme, sf.scheme_id)
    stages = stages_for_scheme_code(scheme.code if scheme else None)
    if target_status not in stages:
        raise HTTPException(400, f"{target_status} is not part of this scheme's pipeline")
    current_index = stages.index(sf.status) if sf.status in stages else -1
    if stages.index(target_status) != current_index + 1:
        raise HTTPException(400, f"Can't move to {target_status} from {sf.status}")

    if target_status == "documents_verified":
        pending = pending_gating_documents(db, sf)
        if pending:
            names = ", ".join(d.label for d in pending)
            raise HTTPException(400, f"Required documents not yet verified: {names}")

    setattr(sf, _STATUS_ADVANCE_DATE_FIELD[target_status], payload.date or datetime.now(timezone.utc).date().isoformat())
    amount_field = _STATUS_ADVANCE_AMOUNT_FIELD.get(target_status)
    if amount_field and payload.amount_paise is not None:
        setattr(sf, amount_field, payload.amount_paise)
    sf.status = target_status
    sf.last_saved_at = datetime.now(timezone.utc).isoformat()
    db.commit()
    db.refresh(sf)
    return sf


@router.get("/{file_id}/status-summary", response_model=FilingStatusSummaryOut)
def get_status_summary(file_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    """7 independent status dimensions (Quotation/Filing/Documents/
    Delivery/Invoice/Payment/Subsidy) plus a financial summary -- see
    app/services/filing_summary.py. filing_status is still the single
    SchemeFile.status pipeline from status-pipeline above; this endpoint
    composes it with everything that isn't on SchemeFile at all."""
    sf = _get_owned_scheme_file(db, file_id, business)
    return filing_status_summary(db, sf)


@router.get("/{file_id}/status-pipeline", response_model=list[StatusPipelineStageOut])
def get_status_pipeline(file_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    """The ordered stage sequence for this file's own scheme -- the
    frontend never hardcodes POCRA's vs. MahaDBT's stages, same reasoning
    as papers.py's available_papers()."""
    sf = _get_owned_scheme_file(db, file_id, business)
    scheme = db.get(Scheme, sf.scheme_id)
    stages = stages_for_scheme_code(scheme.code if scheme else None)
    return [{"status": s, "label": STAGE_LABELS[s]} for s in stages]


@router.post("/{file_id}/presanction", response_model=SchemeFileOut)
def record_presanction(
    file_id: int,
    presanction_number: str = Form(...),
    presanction_date: str = Form(...),
    file: UploadFile | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
    business: Business = Depends(get_active_business),
):
    """Records that the pre-sanction letter has actually arrived for this
    filing -- the real trigger for the department's approval, not just a
    typed date. Moves the file into the "presanction_received" pipeline
    stage (already a recognised STATUS_STAGES value in schemes.py, but
    nothing set it before this endpoint existed)."""
    sf = _get_owned_scheme_file(db, file_id, business)

    sf.presanction_number = presanction_number
    sf.presanction_date = presanction_date
    sf.status = "presanction_received"
    sf.presanction_recorded_by_user_id = user.id
    sf.last_saved_at = datetime.now(timezone.utc).isoformat()

    if file is not None:
        db.add(
            FarmerDocument(
                farmer_id=sf.farmer_id,
                scheme_file_id=file_id,
                doc_type="presanction_letter",
                file_path=file.filename or "presanction_letter",
                file_data=file.file.read(),
                content_type=file.content_type,
                status="uploaded",
                business_id=business.id,
            )
        )

    db.commit()
    db.refresh(sf)
    return sf
