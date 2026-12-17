from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Business, Voucher
from app.schemas import VoucherIn, VoucherOut
from app.services.ledger import current_financial_year
from app.services.numbering import allocate_numbered_row, next_voucher_number
from app.services.tenancy import get_active_business

router = APIRouter(prefix="/api/vouchers", tags=["vouchers"])


def _get_owned_voucher(db: Session, voucher_id: int, business: Business) -> Voucher:
    voucher = db.get(Voucher, voucher_id)
    if not voucher or voucher.business_id != business.id:
        raise HTTPException(404, "Voucher not found")
    return voucher


@router.get("", response_model=list[VoucherOut])
def list_vouchers(
    search: str | None = None,
    voucher_type: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    q = db.query(Voucher).filter(Voucher.business_id == business.id)
    if voucher_type:
        q = q.filter(Voucher.voucher_type == voucher_type)
    if search:
        like = f"%{search}%"
        q = q.filter(or_(Voucher.party_name.ilike(like), Voucher.voucher_number.ilike(like)))
    return q.order_by(Voucher.id.desc()).all()


@router.post("", response_model=VoucherOut)
def create_voucher(payload: VoucherIn, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    if payload.voucher_type not in ("receipt", "payment"):
        raise HTTPException(400, "voucher_type must be 'receipt' or 'payment'")
    if payload.amount_paise <= 0:
        raise HTTPException(400, "Amount must be greater than zero")
    fy = current_financial_year()
    data = payload.model_dump()

    def _build(number: str) -> Voucher:
        v = Voucher(voucher_number=number, business_id=business.id, **data)
        db.add(v)
        return v

    voucher = allocate_numbered_row(db, lambda db: next_voucher_number(db, business.id, payload.voucher_type, fy), _build)
    db.commit()
    db.refresh(voucher)
    return voucher


@router.get("/{voucher_id}", response_model=VoucherOut)
def get_voucher(voucher_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    return _get_owned_voucher(db, voucher_id, business)


@router.get("/{voucher_id}/print", response_class=HTMLResponse)
def print_voucher(voucher_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    voucher = _get_owned_voucher(db, voucher_id, business)
    from app.services.print_templates import PRINT_CSS, rupees

    title = "पावती (Receipt)" if voucher.voucher_type == "receipt" else "देयक (Payment Voucher)"
    html = f"""<!doctype html><html><head><meta charset="utf-8">
<title>{voucher.voucher_number}</title><style>{PRINT_CSS}</style></head><body>
<div class="no-print"><button class="btn" onclick="window.print()">Print</button></div>
<div class="auspicious">॥ अर्हम् ॥</div>
<h1>PUSHKAR IRRIGATION</h1>
<h2 style="text-align:center;font-size:14px;">{title} — {voucher.voucher_number}</h2>
<table>
<tr><td><b>Date</b><br>{voucher.date}</td>
<td><b>Party</b><br>{voucher.party_name}</td>
<td><b>Mode</b><br>{voucher.payment_mode}{f' ({voucher.reference_no})' if voucher.reference_no else ''}</td></tr>
</table>
<table class="totals">
<tr><td colspan="2"></td><td><b>Amount</b></td><td class="right"><b>₹{rupees(voucher.amount_paise)}</b></td></tr>
</table>
<p style="font-size:12px;">{voucher.narration or ''}</p>
</body></html>"""
    return html
