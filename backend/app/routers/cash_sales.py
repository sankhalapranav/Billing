from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Business, CashSale, CashSaleItem, Settings
from app.schemas import CashSaleIn, CashSaleOut
from app.services.ledger import current_financial_year
from app.services.numbering import allocate_numbered_row, next_cash_sale_number
from app.services.stock_engine import post_cash_sale_stock_out
from app.services.tenancy import get_active_business

router = APIRouter(prefix="/api/cash-sales", tags=["cash-sales"])


def _get_owned_cash_sale(db: Session, cash_sale_id: int, business: Business) -> CashSale:
    cash_sale = db.get(CashSale, cash_sale_id)
    if not cash_sale or cash_sale.business_id != business.id:
        raise HTTPException(404, "Cash bill not found")
    return cash_sale


@router.get("", response_model=list[CashSaleOut])
def list_cash_sales(
    search: str | None = None, db: Session = Depends(get_db), business: Business = Depends(get_active_business)
):
    q = db.query(CashSale).filter(CashSale.business_id == business.id)
    if search:
        like = f"%{search}%"
        q = q.filter(or_(CashSale.bill_number.ilike(like), CashSale.customer_name.ilike(like)))
    return q.order_by(CashSale.id.desc()).all()


@router.post("", response_model=CashSaleOut)
def create_cash_sale(payload: CashSaleIn, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    if not payload.items:
        raise HTTPException(400, "Add at least one item.")

    settings = db.query(Settings).filter(Settings.business_id == business.id).first()
    cgst_pct = payload.cgst_pct if payload.cgst_pct is not None else (settings.default_cgst_pct if settings else 0.0)
    sgst_pct = payload.sgst_pct if payload.sgst_pct is not None else (settings.default_sgst_pct if settings else 0.0)
    fy = current_financial_year()
    prefix = settings.cash_sale_prefix if settings else "CASH"

    data = payload.model_dump(exclude={"items", "cgst_pct", "sgst_pct"})

    def _build(bill_number: str) -> CashSale:
        cs = CashSale(**data, business_id=business.id, bill_number=bill_number, cgst_pct=cgst_pct, sgst_pct=sgst_pct)
        db.add(cs)
        return cs

    cash_sale = allocate_numbered_row(db, lambda db: next_cash_sale_number(db, prefix, fy), _build)

    subtotal_paise = 0
    for i, item in enumerate(payload.items):
        amount_paise = round(item.quantity * item.rate_paise)
        subtotal_paise += amount_paise
        db.add(
            CashSaleItem(
                cash_sale_id=cash_sale.id,
                product_id=item.product_id,
                description=item.description,
                quantity=item.quantity,
                unit=item.unit,
                rate_paise=item.rate_paise,
                amount_paise=amount_paise,
                sort_order=item.sort_order or i,
            )
        )
    cash_sale.subtotal_paise = subtotal_paise
    cash_sale.cgst_paise = round(subtotal_paise * cgst_pct / 100)
    cash_sale.sgst_paise = round(subtotal_paise * sgst_pct / 100)
    cash_sale.total_paise = subtotal_paise + cash_sale.cgst_paise + cash_sale.sgst_paise
    db.flush()

    post_cash_sale_stock_out(db, cash_sale)

    db.commit()
    db.refresh(cash_sale)
    return cash_sale


@router.get("/{cash_sale_id}", response_model=CashSaleOut)
def get_cash_sale(cash_sale_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    return _get_owned_cash_sale(db, cash_sale_id, business)


@router.get("/{cash_sale_id}/print", response_class=HTMLResponse)
def print_cash_sale(cash_sale_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    cash_sale = _get_owned_cash_sale(db, cash_sale_id, business)
    from app.services.print_templates import render_cash_sale

    return render_cash_sale(cash_sale, db)
