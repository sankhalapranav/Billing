from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from datetime import date as date_cls

from app.db import get_db
from app.models import Business, District, Farmer, FarmerDocument, Invoice, Payment, Quotation, Scheme, SchemeFile, Taluka, User, Village
from app.routers.auth import current_user
from app.schemas import FarmerIn, FarmerOut
from app.services.application_receipt_parser import extract_pdf_text, parse_mahadbt_application_receipt
from app.services.conflict import check_not_modified_since
from app.services.tenancy import get_active_business

router = APIRouter(prefix="/api/farmers", tags=["farmers"])


def _get_owned_farmer(db: Session, farmer_id: int, business: Business) -> Farmer:
    """A farmer looked up by id must also actually belong to the active
    business -- 404, not 403, so probing another business's farmer ids
    doesn't even confirm one exists (brief §3: never let one business
    reach another's rows, however it's asked for)."""
    farmer = db.get(Farmer, farmer_id)
    if not farmer or farmer.business_id != business.id:
        raise HTTPException(404, "Farmer not found")
    return farmer


@router.get("", response_model=list[FarmerOut])
def list_farmers(search: str | None = None, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    q = db.query(Farmer).filter(Farmer.business_id == business.id)
    if search:
        like = f"%{search}%"
        q = q.filter(or_(Farmer.name.ilike(like), Farmer.mobile.ilike(like)))
    return q.order_by(Farmer.id.desc()).all()


@router.get("/directory")
def list_farmers_directory(search: str | None = None, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    """Farmer-centric list with village/taluka/district names, document
    count, and quotation/invoice status -- the reference app's own
    शेतकरी यादी (Farmer List) screen, which is a different view from
    list_farmers above (that one feeds dropdowns/search and returns the
    bare FarmerOut shape; this one is read-only and purpose-built for
    FarmersDirectory.tsx's table + filter tabs, so neither call site's
    response shape has to compromise for the other)."""
    q = db.query(Farmer).filter(Farmer.business_id == business.id)
    if search:
        like = f"%{search}%"
        q = q.filter(
            or_(
                Farmer.name.ilike(like),
                Farmer.mobile.ilike(like),
                Farmer.farmer_identity_number.ilike(like),
                Farmer.aadhaar_number.ilike(like),
            )
        )
    farmers = q.order_by(Farmer.id.desc()).all()
    farmer_ids = [f.id for f in farmers]
    if not farmer_ids:
        return []

    quotation_counts = dict(
        db.query(Quotation.farmer_id, func.count(Quotation.id))
        .filter(Quotation.farmer_id.in_(farmer_ids))
        .group_by(Quotation.farmer_id)
        .all()
    )
    invoice_counts = dict(
        db.query(Invoice.farmer_id, func.count(Invoice.id))
        .filter(Invoice.farmer_id.in_(farmer_ids))
        .group_by(Invoice.farmer_id)
        .all()
    )
    document_counts = dict(
        db.query(FarmerDocument.farmer_id, func.count(FarmerDocument.id))
        .filter(FarmerDocument.farmer_id.in_(farmer_ids))
        .group_by(FarmerDocument.farmer_id)
        .all()
    )
    districts = {d.id: d.name_en for d in db.query(District).all()}
    talukas = {t.id: t.name_en for t in db.query(Taluka).all()}
    villages = {v.id: v.name_en for v in db.query(Village).all()}

    rows = []
    for f in farmers:
        quotations = quotation_counts.get(f.id, 0)
        invoices = invoice_counts.get(f.id, 0)
        rows.append(
            {
                "id": f.id,
                "name": f.name,
                "mobile": f.mobile,
                "farmer_identity_number": f.farmer_identity_number,
                "village": villages.get(f.village_id),
                "taluka": talukas.get(f.taluka_id),
                "district": districts.get(f.district_id),
                "quotation_count": quotations,
                "invoice_count": invoices,
                "document_count": document_counts.get(f.id, 0),
                "has_quotation": quotations > 0,
                "has_invoice": invoices > 0,
            }
        )
    return rows


@router.get("/ledger")
def farmer_ledger(db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    """Per-farmer aging ledger -- the reference app's own शेतकरी खाते
    screen (Total Billed / Received / Balance, aged into 0-30/31-60/61+
    day buckets). Built on Invoice.total_paise/paid_paise/balance_paise
    (real tracked fields, finally updated by
    app/routers/invoices.py::record_payment) and the new Payment table.
    A farmer's "last activity" is the later of their most recent
    invoice date or most recent payment date, so a recent part-payment
    ages the balance off that payment, not the original (possibly much
    older) bill date."""
    invoices = db.query(Invoice).filter(Invoice.business_id == business.id).all()
    by_farmer: dict[int, list[Invoice]] = {}
    for inv in invoices:
        by_farmer.setdefault(inv.farmer_id, []).append(inv)
    if not by_farmer:
        return []

    invoice_ids = [inv.id for inv in invoices]
    payments_by_invoice: dict[int, list[Payment]] = {}
    for p in db.query(Payment).filter(Payment.invoice_id.in_(invoice_ids)).all():
        payments_by_invoice.setdefault(p.invoice_id, []).append(p)

    farmers = {f.id: f for f in db.query(Farmer).filter(Farmer.id.in_(by_farmer.keys())).all()}
    villages = {v.id: v.name_en for v in db.query(Village).all()}
    today = date_cls.today()

    rows = []
    for farmer_id, farmer_invoices in by_farmer.items():
        farmer = farmers.get(farmer_id)
        total_billed = sum(i.total_paise for i in farmer_invoices)
        received = sum(i.paid_paise for i in farmer_invoices)
        balance = sum(i.balance_paise for i in farmer_invoices)

        last_activity = max(i.date for i in farmer_invoices)
        for inv in farmer_invoices:
            for p in payments_by_invoice.get(inv.id, []):
                if p.date > last_activity:
                    last_activity = p.date

        try:
            days = (today - date_cls.fromisoformat(last_activity)).days
        except ValueError:
            days = 0

        bucket_0_30 = balance if balance > 0 and days <= 30 else 0
        bucket_31_60 = balance if balance > 0 and 30 < days <= 60 else 0
        bucket_61_plus = balance if balance > 0 and days > 60 else 0

        rows.append(
            {
                "farmer_id": farmer_id,
                "farmer_name": farmer.name if farmer else "",
                "village": villages.get(farmer.village_id) if farmer else None,
                "mobile": farmer.mobile if farmer else None,
                "bill_count": len(farmer_invoices),
                "total_billed_paise": total_billed,
                "received_paise": received,
                "balance_paise": balance,
                "last_activity_date": last_activity,
                "bucket_0_30_paise": bucket_0_30,
                "bucket_31_60_paise": bucket_31_60,
                "bucket_61_plus_paise": bucket_61_plus,
            }
        )
    rows.sort(key=lambda r: r["balance_paise"], reverse=True)
    return rows


@router.post("", response_model=FarmerOut)
def create_farmer(payload: FarmerIn, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    farmer = Farmer(**payload.model_dump(), business_id=business.id)
    db.add(farmer)
    db.commit()
    db.refresh(farmer)
    return farmer


@router.get("/{farmer_id}", response_model=FarmerOut)
def get_farmer(farmer_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    return _get_owned_farmer(db, farmer_id, business)


@router.put("/{farmer_id}", response_model=FarmerOut)
def update_farmer(
    farmer_id: int,
    payload: FarmerIn,
    expected_updated_at: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    farmer = _get_owned_farmer(db, farmer_id, business)
    check_not_modified_since(farmer.updated_at, expected_updated_at, FarmerOut.model_validate(farmer).model_dump(mode="json"))
    for k, v in payload.model_dump().items():
        setattr(farmer, k, v)
    db.commit()
    db.refresh(farmer)
    return farmer


@router.post("/{farmer_id}/documents")
def upload_document(
    farmer_id: int,
    doc_type: str,
    file: UploadFile,
    scheme_file_id: int | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    farmer = _get_owned_farmer(db, farmer_id, business)
    file_bytes = file.file.read()
    doc = FarmerDocument(
        farmer_id=farmer_id,
        scheme_file_id=scheme_file_id,
        doc_type=doc_type,
        file_path=file.filename or doc_type,
        file_data=file_bytes,
        content_type=file.content_type,
        status="uploaded",
        business_id=business.id,
    )
    db.add(doc)

    # MahaDBT/PMKSY's Application Receipt PDF carries its own application
    # number and date -- auto-fill the scheme file from it instead of
    # making the shop retype what's already sitting right there in the
    # upload. POCRA's own receipt is a different, unrelated format this
    # was never checked against, so this only ever runs for a PMKSY file.
    # Never overwrites a value already on the file (manual entry, or an
    # earlier extraction), same "suggest, don't clobber" rule already
    # applied to CML auto-suggest elsewhere.
    extracted = None
    if doc_type == "application_receipt" and scheme_file_id and (file.filename or "").lower().endswith(".pdf"):
        scheme_file = db.get(SchemeFile, scheme_file_id)
        if scheme_file and scheme_file.business_id != business.id:
            scheme_file = None
        scheme = db.get(Scheme, scheme_file.scheme_id) if scheme_file else None
        if scheme_file and scheme and scheme.code == "PMKSY":
            parsed = parse_mahadbt_application_receipt(extract_pdf_text(file_bytes))
            if parsed.application_number and not scheme_file.application_number:
                scheme_file.application_number = parsed.application_number
            if parsed.application_date and not scheme_file.application_date:
                scheme_file.application_date = parsed.application_date
            if parsed.found_anything:
                extracted = {
                    "application_number": parsed.application_number,
                    "application_date": parsed.application_date,
                }

    db.commit()
    return {"id": doc.id, "file_path": doc.file_path, "scheme_file_id": doc.scheme_file_id, "extracted": extracted}


@router.get("/{farmer_id}/documents")
def list_documents(
    farmer_id: int,
    scheme_file_id: int | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    _get_owned_farmer(db, farmer_id, business)
    q = db.query(FarmerDocument).filter(FarmerDocument.farmer_id == farmer_id)
    if scheme_file_id is not None:
        q = q.filter(FarmerDocument.scheme_file_id == scheme_file_id)
    docs = q.all()
    return [
        {
            "id": d.id,
            "doc_type": d.doc_type,
            "file_path": d.file_path,
            "status": d.status,
            "scheme_file_id": d.scheme_file_id,
            "verification_status": d.verification_status,
            "verification_date": d.verification_date,
            "rejection_reason": d.rejection_reason,
        }
        for d in docs
    ]


class DocumentVerifyIn(BaseModel):
    date: str | None = None


class DocumentRejectIn(BaseModel):
    reason: str
    date: str | None = None


@router.post("/{farmer_id}/documents/{document_id}/verify")
def verify_document(
    farmer_id: int,
    document_id: int,
    payload: DocumentVerifyIn,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
    business: Business = Depends(get_active_business),
):
    doc = db.get(FarmerDocument, document_id)
    if not doc or doc.farmer_id != farmer_id or doc.business_id != business.id:
        raise HTTPException(404, "Document not found")
    doc.verification_status = "verified"
    doc.verification_date = payload.date or date_cls.today().isoformat()
    doc.rejection_reason = None
    doc.verified_by_user_id = user.id
    db.commit()
    return {"ok": True}


@router.post("/{farmer_id}/documents/{document_id}/reject")
def reject_document(
    farmer_id: int,
    document_id: int,
    payload: DocumentRejectIn,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
    business: Business = Depends(get_active_business),
):
    doc = db.get(FarmerDocument, document_id)
    if not doc or doc.farmer_id != farmer_id or doc.business_id != business.id:
        raise HTTPException(404, "Document not found")
    doc.verification_status = "rejected"
    doc.verification_date = payload.date or date_cls.today().isoformat()
    doc.rejection_reason = payload.reason
    doc.verified_by_user_id = user.id
    db.commit()
    return {"ok": True}
