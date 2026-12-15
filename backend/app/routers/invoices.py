from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Business, Farmer, Invoice, InvoiceItem, Payment
from app.schemas import InvoiceItemBatchIn, InvoiceItemOut, InvoiceOut
from app.services.tenancy import get_active_business

router = APIRouter(prefix="/api/invoices", tags=["invoices"])


class PaymentIn(BaseModel):
    amount_paise: int
    date: str
    method: str = "Cash"
    note: str | None = None


def _get_owned_invoice(db: Session, invoice_id: int, business: Business) -> Invoice:
    invoice = db.get(Invoice, invoice_id)
    if not invoice or invoice.business_id != business.id:
        raise HTTPException(404, "Invoice not found")
    return invoice


@router.get("", response_model=list[InvoiceOut])
def list_invoices(search: str | None = None, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    q = db.query(Invoice).filter(Invoice.business_id == business.id)
    if search:
        like = f"%{search}%"
        q = q.join(Farmer, Farmer.id == Invoice.farmer_id).filter(
            or_(Farmer.name.ilike(like), Invoice.invoice_number.ilike(like))
        )
    return q.order_by(Invoice.id.desc()).all()


@router.get("/{invoice_id}", response_model=InvoiceOut)
def get_invoice(invoice_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    return _get_owned_invoice(db, invoice_id, business)


@router.put("/{invoice_id}/items/{item_id}/batch", response_model=InvoiceItemOut)
def set_invoice_item_batch(
    invoice_id: int,
    item_id: int,
    payload: InvoiceItemBatchIn,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    """Batch No. is picked (or cleared) on a Tax Invoice line after it's
    created -- QuotationItem has no batch_no to copy from, so this is the
    first point in the workflow a real one can be attached."""
    _get_owned_invoice(db, invoice_id, business)
    item = db.get(InvoiceItem, item_id)
    if not item or item.invoice_id != invoice_id:
        raise HTTPException(404, "Invoice item not found")
    item.batch_no = payload.batch_no
    item.cml_no = payload.cml_no
    db.commit()
    db.refresh(item)
    return item


@router.post("/{invoice_id}/payments")
def record_payment(
    invoice_id: int, payload: PaymentIn, db: Session = Depends(get_db), business: Business = Depends(get_active_business)
):
    """The only place Invoice.paid_paise/balance_paise/status are ever
    changed after creation -- see Payment's own doc comment in
    app/models/billing.py for why those fields otherwise stay dead at
    their creation-time 0/full values."""
    invoice = _get_owned_invoice(db, invoice_id, business)
    if payload.amount_paise <= 0:
        raise HTTPException(400, "Payment amount must be greater than zero")
    if payload.amount_paise > invoice.balance_paise:
        raise HTTPException(400, "Payment exceeds the pending balance")

    payment = Payment(
        invoice_id=invoice_id, date=payload.date, amount_paise=payload.amount_paise,
        method=payload.method, note=payload.note,
    )
    db.add(payment)
    invoice.paid_paise += payload.amount_paise
    invoice.balance_paise -= payload.amount_paise
    invoice.status = "paid" if invoice.balance_paise <= 0 else "partial"
    db.commit()
    db.refresh(invoice)
    return {
        "id": payment.id,
        "invoice_id": invoice_id,
        "paid_paise": invoice.paid_paise,
        "balance_paise": invoice.balance_paise,
        "status": invoice.status,
    }


@router.get("/{invoice_id}/payments")
def list_payments(invoice_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    _get_owned_invoice(db, invoice_id, business)
    payments = db.query(Payment).filter(Payment.invoice_id == invoice_id).order_by(Payment.id).all()
    return [
        {"id": p.id, "date": p.date, "amount_paise": p.amount_paise, "method": p.method, "note": p.note}
        for p in payments
    ]


@router.get("/{invoice_id}/print", response_class=HTMLResponse)
def print_invoice(invoice_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    invoice = _get_owned_invoice(db, invoice_id, business)
    from app.services.print_templates import render_invoice

    return render_invoice(invoice, db)
