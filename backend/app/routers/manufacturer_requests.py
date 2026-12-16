"""The ONLY way a brand-new manufacturer enters the shared master list
from a shop's own use of the app (brief: "these requests must go
through Super Admin approval") -- see app/models/core.py::
ManufacturerRequest and app/routers/manufacturer_master.py for the
authorisation step that still has to happen afterwards, separately,
even for an approved request: approval here only makes a manufacturer
*searchable* in the master, it never authorises it for anyone.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Business, ManufacturerMasterEntry, ManufacturerRequest, User
from app.routers.auth import current_user
from app.schemas import ManufacturerRequestIn, ManufacturerRequestOut, ManufacturerRequestRejectIn
from app.services.audit import log_action
from app.services.permissions import require_permission, require_superadmin

router = APIRouter(prefix="/api/manufacturer-requests", tags=["manufacturer-requests"])


def _out(req: ManufacturerRequest, business_name: str | None = None) -> dict:
    return {
        "id": req.id,
        "name": req.name,
        "address": req.address,
        "contact_person": req.contact_person,
        "mobile": req.mobile,
        "email": req.email,
        "requested_by_business_id": req.requested_by_business_id,
        "requesting_business_name": business_name,
        "status": req.status,
        "reviewed_at": req.reviewed_at,
        "rejection_reason": req.rejection_reason,
        "master_entry_id": req.master_entry_id,
    }


@router.post("", response_model=ManufacturerRequestOut)
def submit_request(
    payload: ManufacturerRequestIn,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
    business: Business = Depends(require_permission("manage_settings")),
):
    existing_master = db.query(ManufacturerMasterEntry).filter(ManufacturerMasterEntry.name.ilike(payload.name)).first()
    if existing_master:
        raise HTTPException(400, f"'{payload.name}' is already in the manufacturer master -- search for it instead of requesting it.")
    duplicate_pending = (
        db.query(ManufacturerRequest)
        .filter(
            ManufacturerRequest.requested_by_business_id == business.id,
            ManufacturerRequest.name.ilike(payload.name),
            ManufacturerRequest.status == "pending",
        )
        .first()
    )
    if duplicate_pending:
        raise HTTPException(400, f"A request for '{payload.name}' is already pending review.")

    req = ManufacturerRequest(
        **payload.model_dump(),
        requested_by_business_id=business.id,
        requested_by_user_id=user.id,
    )
    db.add(req)
    log_action(db, business.id, user.id, "request_new_manufacturer", payload.name)
    db.commit()
    db.refresh(req)
    return _out(req)


@router.get("/mine", response_model=list[ManufacturerRequestOut])
def list_my_requests(db: Session = Depends(get_db), business: Business = Depends(require_permission("manage_settings"))):
    rows = (
        db.query(ManufacturerRequest)
        .filter(ManufacturerRequest.requested_by_business_id == business.id)
        .order_by(ManufacturerRequest.id.desc())
        .all()
    )
    return [_out(r) for r in rows]


@router.get("", response_model=list[ManufacturerRequestOut])
def list_all_requests(
    status: str | None = None, db: Session = Depends(get_db), _admin: User = Depends(require_superadmin)
):
    q = db.query(ManufacturerRequest, Business).join(Business, Business.id == ManufacturerRequest.requested_by_business_id)
    if status:
        q = q.filter(ManufacturerRequest.status == status)
    rows = q.order_by(ManufacturerRequest.id.desc()).all()
    return [_out(req, business.name) for req, business in rows]


@router.post("/{request_id}/approve", response_model=ManufacturerRequestOut)
def approve_request(request_id: int, db: Session = Depends(get_db), admin: User = Depends(require_superadmin)):
    req = db.get(ManufacturerRequest, request_id)
    if not req:
        raise HTTPException(404, "Request not found")
    if req.status != "pending":
        raise HTTPException(400, f"This request was already {req.status}.")

    # Matched by name so two businesses independently requesting the same
    # real manufacturer never creates two master rows for it.
    master_entry = db.query(ManufacturerMasterEntry).filter(ManufacturerMasterEntry.name.ilike(req.name)).first()
    if not master_entry:
        master_entry = ManufacturerMasterEntry(
            name=req.name,
            address=req.address,
            contact_person=req.contact_person,
            mobile=req.mobile,
            email=req.email,
            review_status="Ready for review",
            active_status="Pending verification",
        )
        db.add(master_entry)
        db.flush()

    req.status = "approved"
    req.reviewed_by_user_id = admin.id
    req.reviewed_at = datetime.now(timezone.utc).isoformat()
    req.master_entry_id = master_entry.id
    log_action(db, req.requested_by_business_id, admin.id, "approve_manufacturer_request", req.name)
    db.commit()
    db.refresh(req)
    return _out(req)


@router.post("/{request_id}/reject", response_model=ManufacturerRequestOut)
def reject_request(
    request_id: int,
    payload: ManufacturerRequestRejectIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_superadmin),
):
    req = db.get(ManufacturerRequest, request_id)
    if not req:
        raise HTTPException(404, "Request not found")
    if req.status != "pending":
        raise HTTPException(400, f"This request was already {req.status}.")

    req.status = "rejected"
    req.reviewed_by_user_id = admin.id
    req.reviewed_at = datetime.now(timezone.utc).isoformat()
    req.rejection_reason = payload.reason
    log_action(db, req.requested_by_business_id, admin.id, "reject_manufacturer_request", f"{req.name}: {payload.reason}")
    db.commit()
    db.refresh(req)
    return _out(req)
