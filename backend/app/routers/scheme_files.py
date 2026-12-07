import shutil
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Farmer, FarmerDocument, JointHolder, LandParcel, Scheme, SchemeFile, SchemeSubsidyRate, User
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
from app.services.filing_summary import filing_status_summary
from app.services.numbering import next_scheme_file_number
from app.services.status_pipeline import STAGE_DATE_FIELD, STAGE_LABELS, stages_for_scheme_code

router = APIRouter(prefix="/api/scheme-files", tags=["scheme-files"])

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

UPLOAD_DIR = Path(__file__).resolve().parent.parent.parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)


@router.get("", response_model=list[SchemeFileOut])
def list_scheme_files(
    scheme_id: int | None = None,
    status: str | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
):
    q = db.query(SchemeFile)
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
def create_scheme_file(payload: SchemeFileIn, db: Session = Depends(get_db)):
    farmer = db.get(Farmer, payload.farmer_id)
    scheme = db.get(Scheme, payload.scheme_id)
    if not farmer or not scheme:
        raise HTTPException(404, "Farmer or scheme not found")

    year = datetime.now().year
    file_number = next_scheme_file_number(db, scheme.code, year)
    active_rate = (
        db.query(SchemeSubsidyRate)
        .filter(SchemeSubsidyRate.scheme_id == scheme.id, SchemeSubsidyRate.is_active.is_(True))
        .order_by(SchemeSubsidyRate.effective_from.desc())
        .first()
    )

    data = payload.model_dump()
    scheme_file = SchemeFile(
        **data,
        file_number=file_number,
        financial_year=f"{year}-{str(year + 1)[-2:]}",
        subsidy_rate_id=active_rate.id if active_rate else None,
        last_saved_at=datetime.now(timezone.utc).isoformat(),
    )
    db.add(scheme_file)
    db.commit()
    db.refresh(scheme_file)
    return scheme_file


@router.get("/{file_id}", response_model=SchemeFileOut)
def get_scheme_file(file_id: int, db: Session = Depends(get_db)):
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")
    return sf


@router.put("/{file_id}", response_model=SchemeFileOut)
def update_scheme_file(file_id: int, payload: SchemeFileIn, db: Session = Depends(get_db)):
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")
    data = payload.model_dump()
    data["lateral_size"] = enforce_lateral_size(data.get("irrigation_area_ha"), data.get("lateral_size"))
    for k, v in data.items():
        setattr(sf, k, v)
    sf.last_saved_at = datetime.now(timezone.utc).isoformat()
    db.commit()
    db.refresh(sf)
    return sf


@router.delete("/{file_id}")
def delete_scheme_file(file_id: int, db: Session = Depends(get_db)):
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")
    db.delete(sf)
    db.commit()
    return {"ok": True}


@router.get("/{file_id}/checklist")
def checklist(file_id: int, db: Session = Depends(get_db)):
    """Returns translation *keys*, not display text -- the frontend looks
    each one up via `t("checklist." + key)` so this list reads correctly
    in whichever language the operator has selected. Sending English
    strings straight from the backend, as this endpoint used to, could
    never be translated no matter how complete the frontend's own i18n
    coverage got."""
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")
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
def get_document_checklist(file_id: int, db: Session = Depends(get_db)):
    """Distinguishes "the farmer handed this document in" from "the shop
    actually verified it" -- Delivery Challan creation is gated on the
    latter, not just the former (see delivery_challans.py)."""
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")
    return document_checklist(db, sf)


@router.get("/{file_id}/joint-holders", response_model=list[JointHolderOut])
def list_joint_holders(file_id: int, db: Session = Depends(get_db)):
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")
    return db.query(JointHolder).filter(JointHolder.scheme_file_id == file_id).order_by(JointHolder.id).all()


@router.post("/{file_id}/joint-holders", response_model=JointHolderOut)
def add_joint_holder(file_id: int, payload: JointHolderIn, db: Session = Depends(get_db)):
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")
    holder = JointHolder(scheme_file_id=file_id, **payload.model_dump())
    db.add(holder)
    db.commit()
    db.refresh(holder)
    return holder


@router.put("/{file_id}/joint-holders/{holder_id}", response_model=JointHolderOut)
def update_joint_holder(file_id: int, holder_id: int, payload: JointHolderIn, db: Session = Depends(get_db)):
    holder = db.get(JointHolder, holder_id)
    if not holder or holder.scheme_file_id != file_id:
        raise HTTPException(404, "Joint holder not found")
    for k, v in payload.model_dump().items():
        setattr(holder, k, v)
    db.commit()
    db.refresh(holder)
    return holder


@router.delete("/{file_id}/joint-holders/{holder_id}")
def delete_joint_holder(file_id: int, holder_id: int, db: Session = Depends(get_db)):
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
):
    """Moves a file one step through its scheme's own pipeline -- POCRA
    and MahaDBT/PMKSY don't share one sequence (status_pipeline.py) -- on
    a manual button click, never automatically. Only the exact next stage
    after the file's current one, in that scheme's sequence, is accepted,
    so the shop can't skip a step or click the same button twice."""
    if target_status not in _STATUS_ADVANCE_DATE_FIELD:
        raise HTTPException(400, "Not a manually-advanceable status")
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")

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
def get_status_summary(file_id: int, db: Session = Depends(get_db)):
    """7 independent status dimensions (Quotation/Filing/Documents/
    Delivery/Invoice/Payment/Subsidy) plus a financial summary -- see
    app/services/filing_summary.py. filing_status is still the single
    SchemeFile.status pipeline from status-pipeline above; this endpoint
    composes it with everything that isn't on SchemeFile at all."""
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")
    return filing_status_summary(db, sf)


@router.get("/{file_id}/status-pipeline", response_model=list[StatusPipelineStageOut])
def get_status_pipeline(file_id: int, db: Session = Depends(get_db)):
    """The ordered stage sequence for this file's own scheme -- the
    frontend never hardcodes POCRA's vs. MahaDBT's stages, same reasoning
    as papers.py's available_papers()."""
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")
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
):
    """Records that the pre-sanction letter has actually arrived for this
    filing -- the real trigger for the department's approval, not just a
    typed date. Moves the file into the "presanction_received" pipeline
    stage (already a recognised STATUS_STAGES value in schemes.py, but
    nothing set it before this endpoint existed)."""
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")

    sf.presanction_number = presanction_number
    sf.presanction_date = presanction_date
    sf.status = "presanction_received"
    sf.presanction_recorded_by_user_id = user.id
    sf.last_saved_at = datetime.now(timezone.utc).isoformat()

    if file is not None:
        dest = UPLOAD_DIR / f"scheme_file_{file_id}_presanction_letter_{file.filename}"
        with dest.open("wb") as f:
            shutil.copyfileobj(file.file, f)
        db.add(
            FarmerDocument(
                farmer_id=sf.farmer_id,
                scheme_file_id=file_id,
                doc_type="presanction_letter",
                file_path=str(dest),
                status="uploaded",
            )
        )

    db.commit()
    db.refresh(sf)
    return sf
