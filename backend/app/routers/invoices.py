from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Farmer, Invoice, InvoiceItem, Payment
from app.schemas import InvoiceItemBatchIn, InvoiceItemOut, InvoiceOut

router = APIRouter(prefix="/api/invoices", tags=["invoices"])


class PaymentIn(BaseModel):
    amount_paise: int
    date: str
    method: str = "Cash"
    note: str | None = None


@router.get("", response_model=list[InvoiceOut])
def list_invoices(search: str | None = None, db: Session = Depends(get_db)):
    q = db.query(Invoice)
    if search:
        like = f"%{search}%"
        q = q.join(Farmer, Farmer.id == Invoice.farmer_id).filter(
            or_(Farmer.name.ilike(like), Invoice.invoice_number.ilike(like))
        )
    return q.order_by(Invoice.id.desc()).all()


@router.get("/{invoice_id}", response_model=InvoiceOut)
def get_invoice(invoice_id: int, db: Session = Depends(get_db)):
    invoice = db.get(Invoice, invoice_id)
    if not invoice:
        raise HTTPException(404, "Invoice not found")
    return invoice


@router.put("/{invoice_id}/items/{item_id}/batch", response_model=InvoiceItemOut)
def set_invoice_item_batch(invoice_id: int, item_id: int, payload: InvoiceItemBatchIn, db: Session = Depends(get_db)):
    """Batch No. is picked (or cleared) on a Tax Invoice line after it's
    created -- QuotationItem has no batch_no to copy from, so this is the
    first point in the workflow a real one can be attached."""
    item = db.get(InvoiceItem, item_id)
    if not item or item.invoice_id != invoice_id:
        raise HTTPException(404, "Invoice item not found")
    item.batch_no = payload.batch_no
    db.commit()
    db.refresh(item)
    return item


@router.post("/{invoice_id}/payments")
def record_payment(invoice_id: int, payload: PaymentIn, db: Session = Depends(get_db)):
    """The only place Invoice.paid_paise/balance_paise/status are ever
    changed after creation -- see Payment's own doc comment in
    app/models/billing.py for why those fields otherwise stay dead at
    their creation-time 0/full values."""
    invoice = db.get(Invoice, invoice_id)
    if not invoice:
        raise HTTPException(404, "Invoice not found")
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
def list_payments(invoice_id: int, db: Session = Depends(get_db)):
    payments = db.query(Payment).filter(Payment.invoice_id == invoice_id).order_by(Payment.id).all()
    return [
        {"id": p.id, "date": p.date, "amount_paise": p.amount_paise, "method": p.method, "note": p.note}
        for p in payments
    ]


@router.get("/{invoice_id}/print", response_class=HTMLResponse)
def print_invoice(invoice_id: int, db: Session = Depends(get_db)):
    invoice = db.get(Invoice, invoice_id)
    if not invoice:
        raise HTTPException(404, "Invoice not found")
    farmer = db.get(Farmer, invoice.farmer_id)
    from app.models import Settings
    from app.services.print_templates import PRINT_CSS, rupees

    settings = db.query(Settings).first()

    rows = "".join(
        f"<tr><td>{i+1}</td><td>{it.description}</td><td>{it.batch_no or '-'}</td><td>{it.quantity:g}</td><td>{it.unit}</td>"
        f"<td class='right'>{rupees(it.rate_paise)}</td><td class='right'>{rupees(it.amount_paise)}</td></tr>"
        for i, it in enumerate(invoice.items)
    )

    # Bill Format (app/routers/settings.py) -- the footer terms and
    # optional bank-details block a shop owner can customize for every
    # Tax Invoice, separate from QuotationSettings.terms_text which only
    # applies to quotations.
    footer = ""
    if settings and settings.bill_terms:
        footer += f'<div class="terms">{settings.bill_terms}</div>'
    if settings and settings.show_bank_details and (settings.bank_name or settings.bank_account_number):
        footer += (
            '<table style="margin-top:10px;"><tr><td><b>Bank Details</b><br>'
            f"{settings.bank_name or ''}<br>"
            f"{'A/c: ' + settings.bank_account_number if settings.bank_account_number else ''}"
            f"{' · IFSC: ' + settings.bank_ifsc if settings.bank_ifsc else ''}"
            "</td></tr></table>"
        )

    html = f"""<!doctype html><html><head><meta charset="utf-8">
<title>Tax Invoice {invoice.invoice_number}</title><style>{PRINT_CSS}</style></head><body>
<div class="no-print"><button class="btn" onclick="window.print()">Print</button></div>
<div class="auspicious">॥ अर्हम् ॥</div>
<h1>PUSHKAR IRRIGATION</h1>
<h2 style="text-align:center;font-size:14px;">TAX INVOICE — {invoice.invoice_number}</h2>
<table><tr><td><b>Farmer</b><br>{farmer.name if farmer else ''}<br>{farmer.mobile if farmer else ''}</td>
<td><b>Date</b><br>{invoice.date}</td></tr></table>
<table><thead><tr><th>#</th><th>Material</th><th>Batch No.</th><th>Qty</th><th>Unit</th><th>Rate</th><th>Amount</th></tr></thead>
<tbody>{rows}</tbody></table>
<table class="totals">
<tr><td colspan="5"></td><td>Subtotal</td><td class="right">{rupees(invoice.subtotal_paise)}</td></tr>
<tr><td colspan="5"></td><td>CGST</td><td class="right">{rupees(invoice.cgst_paise)}</td></tr>
<tr><td colspan="5"></td><td>SGST</td><td class="right">{rupees(invoice.sgst_paise)}</td></tr>
<tr><td colspan="5"></td><td><b>Total</b></td><td class="right"><b>{rupees(invoice.total_paise)}</b></td></tr>
<tr><td colspan="5"></td><td>Balance</td><td class="right">{rupees(invoice.balance_paise)}</td></tr>
</table>
{footer}
</body></html>"""
    return html
