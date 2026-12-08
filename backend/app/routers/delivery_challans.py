from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import DeliveryChallan, DeliveryChallanItem, QuotationItem, Settings, SchemeFile
from app.schemas import DeliveryChallanIn, DeliveryChallanOut, DeliveryReconciliationLineOut
from app.services.delivery_reconciliation import delivered_so_far, reconciliation_for_scheme_file
from app.services.document_checklist import pending_gating_documents
from app.services.ledger import current_financial_year
from app.services.numbering import next_delivery_challan_number
from app.services.stock_engine import NegativeStockError, post_delivery_challan_stock_out

router = APIRouter(prefix="/api/delivery-challans", tags=["delivery-challans"])


@router.get("", response_model=list[DeliveryChallanOut])
def list_delivery_challans(scheme_file_id: int | None = None, db: Session = Depends(get_db)):
    q = db.query(DeliveryChallan)
    if scheme_file_id:
        q = q.filter(DeliveryChallan.scheme_file_id == scheme_file_id)
    return q.order_by(DeliveryChallan.id.desc()).all()


@router.get("/reconciliation", response_model=list[DeliveryReconciliationLineOut])
def get_reconciliation(scheme_file_id: int, db: Session = Depends(get_db)):
    """Ordered vs. delivered-so-far vs. pending, per quotation line --
    what the Delivery Challan drafting screen pre-fills from, and the
    same numbers create_delivery_challan below checks a submission
    against."""
    if not db.get(SchemeFile, scheme_file_id):
        raise HTTPException(404, "Scheme file not found")
    return reconciliation_for_scheme_file(db, scheme_file_id)


@router.post("", response_model=DeliveryChallanOut)
def create_delivery_challan(payload: DeliveryChallanIn, db: Session = Depends(get_db)):
    scheme_file = db.get(SchemeFile, payload.scheme_file_id)
    if not scheme_file:
        raise HTTPException(404, "Scheme file not found")

    pending_docs = pending_gating_documents(db, scheme_file)
    if pending_docs:
        names = ", ".join(d.label for d in pending_docs)
        raise HTTPException(400, f"Required documents not yet verified: {names}")

    for item in payload.items:
        if item.quotation_item_id is None:
            continue
        delivered = delivered_so_far(db, item.quotation_item_id)
        quotation_item = db.get(QuotationItem, item.quotation_item_id)
        if quotation_item and item.quantity > (quotation_item.quantity - delivered) + 1e-6:
            raise HTTPException(
                400,
                f"'{quotation_item.description}': only "
                f"{quotation_item.quantity - delivered:g} {quotation_item.unit} left to deliver, "
                f"{item.quantity:g} requested.",
            )

    fy = current_financial_year()
    settings = db.query(Settings).first()
    number = next_delivery_challan_number(db, fy, settings.delivery_challan_prefix if settings else "DC")

    data = payload.model_dump()
    items_data = data.pop("items")
    allow_negative = data.pop("allow_negative_stock")
    settings = db.query(Settings).first()
    allow_negative = allow_negative or (settings.allow_negative_stock if settings else False)

    challan = DeliveryChallan(**data, farmer_id=scheme_file.farmer_id, challan_number=number)
    db.add(challan)
    db.flush()
    for i, item in enumerate(items_data):
        item.setdefault("sort_order", i)
        db.add(DeliveryChallanItem(challan_id=challan.id, **item))
    db.flush()

    try:
        post_delivery_challan_stock_out(db, challan, allow_negative=allow_negative)
    except NegativeStockError as e:
        db.rollback()
        raise HTTPException(400, str(e))

    db.commit()
    db.refresh(challan)
    return challan


@router.get("/{challan_id}", response_model=DeliveryChallanOut)
def get_delivery_challan(challan_id: int, db: Session = Depends(get_db)):
    challan = db.get(DeliveryChallan, challan_id)
    if not challan:
        raise HTTPException(404, "Delivery challan not found")
    return challan


@router.get("/{challan_id}/print", response_class=HTMLResponse)
def print_delivery_challan(challan_id: int, db: Session = Depends(get_db)):
    challan = db.get(DeliveryChallan, challan_id)
    if not challan:
        raise HTTPException(404, "Delivery challan not found")
    from app.services.print_templates import render_delivery_challan

    return render_delivery_challan(challan, db)
