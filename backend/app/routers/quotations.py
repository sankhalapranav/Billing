from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Farmer, Invoice, InvoiceItem, Quotation, QuotationItem, Settings
from app.schemas import QuotationIn, QuotationOut
from app.services.numbering import financial_year_label, next_invoice_number, next_quotation_number
from app.services.quotation_engine import LineItem, compute_totals

router = APIRouter(prefix="/api/quotations", tags=["quotations"])


def _recompute_and_save(quotation: Quotation, db: Session) -> None:
    line_items = [LineItem(quantity=i.quantity, rate_paise=i.rate_paise) for i in quotation.items]
    totals = compute_totals(line_items, quotation.cgst_pct, quotation.sgst_pct, quotation.subsidy_pct)
    quotation.subtotal_paise = totals.subtotal_paise
    quotation.cgst_paise = totals.cgst_paise
    quotation.sgst_paise = totals.sgst_paise
    quotation.grand_total_paise = totals.grand_total_paise
    quotation.subsidy_paise = totals.subsidy_paise
    quotation.farmer_payable_paise = totals.farmer_payable_paise
    for item in quotation.items:
        item.amount_paise = round(item.quantity * item.rate_paise)
    db.commit()
    db.refresh(quotation)


@router.get("", response_model=list[QuotationOut])
def list_quotations(
    search: str | None = None,
    status: str | None = None,
    scheme_file_id: int | None = None,
    db: Session = Depends(get_db),
):
    q = db.query(Quotation)
    if status:
        q = q.filter(Quotation.status == status)
    if scheme_file_id:
        q = q.filter(Quotation.scheme_file_id == scheme_file_id)
    if search:
        like = f"%{search}%"
        q = q.join(Farmer, Farmer.id == Quotation.farmer_id).filter(
            or_(Farmer.name.ilike(like), Farmer.mobile.ilike(like), Quotation.quotation_number.ilike(like))
        )
    return q.order_by(Quotation.id.desc()).all()


@router.post("", response_model=QuotationOut)
def create_quotation(payload: QuotationIn, db: Session = Depends(get_db)):
    farmer = db.get(Farmer, payload.farmer_id)
    if not farmer:
        raise HTTPException(404, "Farmer not found")
    settings = db.query(Settings).first()
    fy = financial_year_label(datetime.now().year)
    number = next_quotation_number(db, settings.invoice_prefix if settings else "PSH", fy)

    data = payload.model_dump()
    items_data = data.pop("items")
    quotation = Quotation(
        **data,
        quotation_number=number,
        status="open",
        expires_at=(datetime.now(timezone.utc) + timedelta(days=30)).isoformat(),
    )
    db.add(quotation)
    db.flush()
    for i, item in enumerate(items_data):
        item.setdefault("sort_order", i)
        db.add(QuotationItem(quotation_id=quotation.id, amount_paise=0, **item))
    db.commit()
    db.refresh(quotation)
    _recompute_and_save(quotation, db)
    return quotation


@router.get("/{quotation_id}", response_model=QuotationOut)
def get_quotation(quotation_id: int, db: Session = Depends(get_db)):
    quotation = db.get(Quotation, quotation_id)
    if not quotation:
        raise HTTPException(404, "Quotation not found")
    return quotation


@router.put("/{quotation_id}", response_model=QuotationOut)
def update_quotation(quotation_id: int, payload: QuotationIn, db: Session = Depends(get_db)):
    quotation = db.get(Quotation, quotation_id)
    if not quotation:
        raise HTTPException(404, "Quotation not found")
    data = payload.model_dump()
    items_data = data.pop("items")
    for k, v in data.items():
        setattr(quotation, k, v)
    quotation.items.clear()
    db.flush()
    for i, item in enumerate(items_data):
        item.setdefault("sort_order", i)
        db.add(QuotationItem(quotation_id=quotation.id, amount_paise=0, **item))
    db.commit()
    db.refresh(quotation)
    _recompute_and_save(quotation, db)
    return quotation


@router.get("/{quotation_id}/print", response_class=HTMLResponse)
def print_quotation(quotation_id: int, db: Session = Depends(get_db)):
    quotation = db.get(Quotation, quotation_id)
    if not quotation:
        raise HTTPException(404, "Quotation not found")
    from app.services.print_templates import render_quotation

    return render_quotation(quotation, db)


@router.post("/{quotation_id}/convert-to-invoice")
def convert_to_invoice(quotation_id: int, db: Session = Depends(get_db)):
    quotation = db.get(Quotation, quotation_id)
    if not quotation:
        raise HTTPException(404, "Quotation not found")
    settings = db.query(Settings).first()
    fy = financial_year_label(datetime.now().year)
    number = next_invoice_number(db, settings.invoice_prefix if settings else "PSH", fy)

    invoice = Invoice(
        quotation_id=quotation.id,
        scheme_file_id=quotation.scheme_file_id,
        farmer_id=quotation.farmer_id,
        invoice_number=number,
        date=datetime.now().date().isoformat(),
        subtotal_paise=quotation.subtotal_paise,
        cgst_paise=quotation.cgst_paise,
        sgst_paise=quotation.sgst_paise,
        total_paise=quotation.grand_total_paise,
        paid_paise=0,
        balance_paise=quotation.grand_total_paise,
        status="unpaid",
    )
    db.add(invoice)
    db.flush()
    for item in quotation.items:
        db.add(
            InvoiceItem(
                invoice_id=invoice.id,
                product_id=item.product_id,
                description=item.description,
                quantity=item.quantity,
                unit=item.unit,
                rate_paise=item.rate_paise,
                amount_paise=item.amount_paise,
            )
        )
    quotation.status = "billed"

    from app.services.stock_engine import post_invoice_stock_out

    db.commit()
    db.refresh(invoice)
    post_invoice_stock_out(db, invoice)
    return {"invoice_id": invoice.id, "invoice_number": invoice.invoice_number}
