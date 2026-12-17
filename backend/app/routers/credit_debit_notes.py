from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Business, CreditDebitNote, CreditDebitNoteItem, Invoice
from app.schemas import CreditDebitNoteIn, CreditDebitNoteOut
from app.services.ledger import current_financial_year
from app.services.numbering import allocate_numbered_row, next_credit_debit_note_number
from app.services.tenancy import get_active_business

router = APIRouter(prefix="/api/credit-debit-notes", tags=["credit-debit-notes"])


def _get_owned_note(db: Session, note_id: int, business: Business) -> CreditDebitNote:
    note = db.get(CreditDebitNote, note_id)
    if not note or note.business_id != business.id:
        raise HTTPException(404, "Credit/Debit note not found")
    return note


@router.get("", response_model=list[CreditDebitNoteOut])
def list_notes(
    search: str | None = None,
    note_type: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    q = db.query(CreditDebitNote).filter(CreditDebitNote.business_id == business.id)
    if note_type:
        q = q.filter(CreditDebitNote.note_type == note_type)
    if search:
        like = f"%{search}%"
        q = q.filter(or_(CreditDebitNote.party_name.ilike(like), CreditDebitNote.note_number.ilike(like)))
    return q.order_by(CreditDebitNote.id.desc()).all()


@router.post("", response_model=CreditDebitNoteOut)
def create_note(payload: CreditDebitNoteIn, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    if payload.note_type not in ("credit", "debit"):
        raise HTTPException(400, "note_type must be 'credit' or 'debit'")
    if not payload.items:
        raise HTTPException(400, "At least one line item is required")

    invoice = None
    if payload.invoice_id:
        invoice = db.get(Invoice, payload.invoice_id)
        if not invoice or invoice.business_id != business.id:
            raise HTTPException(404, "Invoice not found")
    if payload.purchase_id:
        from app.models import Purchase

        purchase = db.get(Purchase, payload.purchase_id)
        if not purchase or purchase.business_id != business.id:
            raise HTTPException(404, "Purchase not found")

    subtotal_paise = sum(round(it.quantity * it.rate_paise) for it in payload.items)
    total_paise = subtotal_paise + payload.cgst_paise + payload.sgst_paise

    if payload.note_type == "credit" and invoice and total_paise > invoice.balance_paise:
        raise HTTPException(400, "Credit note exceeds the invoice's pending balance")

    fy = current_financial_year()

    def _build(number: str) -> CreditDebitNote:
        n = CreditDebitNote(
            business_id=business.id,
            note_type=payload.note_type,
            note_number=number,
            date=payload.date,
            invoice_id=payload.invoice_id,
            purchase_id=payload.purchase_id,
            party_name=payload.party_name,
            reason=payload.reason,
            subtotal_paise=subtotal_paise,
            cgst_paise=payload.cgst_paise,
            sgst_paise=payload.sgst_paise,
            total_paise=total_paise,
        )
        db.add(n)
        return n

    note = allocate_numbered_row(db, lambda db: next_credit_debit_note_number(db, business.id, payload.note_type, fy), _build)
    db.flush()
    for it in payload.items:
        db.add(
            CreditDebitNoteItem(
                note_id=note.id,
                description=it.description,
                quantity=it.quantity,
                unit=it.unit,
                rate_paise=it.rate_paise,
                amount_paise=round(it.quantity * it.rate_paise),
            )
        )

    if payload.note_type == "credit" and invoice:
        invoice.balance_paise -= total_paise
        invoice.status = "paid" if invoice.balance_paise <= 0 else "partial"

    db.commit()
    db.refresh(note)
    return note


@router.get("/{note_id}", response_model=CreditDebitNoteOut)
def get_note(note_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    return _get_owned_note(db, note_id, business)


@router.get("/{note_id}/print", response_class=HTMLResponse)
def print_note(note_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    note = _get_owned_note(db, note_id, business)
    from app.services.print_templates import PRINT_CSS, rupees

    title = "क्रेडिट नोट (Credit Note)" if note.note_type == "credit" else "डेबिट नोट (Debit Note)"
    rows = "".join(
        f"<tr><td>{i+1}</td><td>{it.description}</td><td>{it.quantity:g}</td><td>{it.unit}</td>"
        f"<td class='right'>{rupees(it.rate_paise)}</td><td class='right'>{rupees(it.amount_paise)}</td></tr>"
        for i, it in enumerate(note.items)
    )
    html = f"""<!doctype html><html><head><meta charset="utf-8">
<title>{note.note_number}</title><style>{PRINT_CSS}</style></head><body>
<div class="no-print"><button class="btn" onclick="window.print()">Print</button></div>
<div class="auspicious">॥ अर्हम् ॥</div>
<h1>PUSHKAR IRRIGATION</h1>
<h2 style="text-align:center;font-size:14px;">{title} — {note.note_number}</h2>
<table><tr><td><b>Party</b><br>{note.party_name}</td>
<td><b>Date</b><br>{note.date}</td>
<td><b>Reason</b><br>{note.reason or '-'}</td></tr></table>
<table><thead><tr><th>#</th><th>Description</th><th>Qty</th><th>Unit</th><th>Rate</th><th>Amount</th></tr></thead>
<tbody>{rows}</tbody></table>
<table class="totals">
<tr><td colspan="4"></td><td>Subtotal</td><td class="right">{rupees(note.subtotal_paise)}</td></tr>
<tr><td colspan="4"></td><td>CGST</td><td class="right">{rupees(note.cgst_paise)}</td></tr>
<tr><td colspan="4"></td><td>SGST</td><td class="right">{rupees(note.sgst_paise)}</td></tr>
<tr><td colspan="4"></td><td><b>Total</b></td><td class="right"><b>{rupees(note.total_paise)}</b></td></tr>
</table></body></html>"""
    return html
