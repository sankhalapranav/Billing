from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Business, CashSale, CashSaleItem, Product, Settings, Village
from app.schemas import CashSaleIn, CashSaleOut
from app.services.ledger import current_financial_year
from app.services.numbering import allocate_numbered_row, next_cash_sale_number
from app.services.stock_engine import post_cash_sale_stock_out
from app.services.tenancy import get_active_business

router = APIRouter(prefix="/api/cash-sales", tags=["cash-sales"])


def _cash_sale_out(db: Session, cash_sale: CashSale) -> CashSaleOut:
    village_name = None
    if cash_sale.village_id:
        village = db.get(Village, cash_sale.village_id)
        village_name = village.name_en if village else None
    return CashSaleOut.model_validate(cash_sale).model_copy(update={"village": village_name})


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
        q = q.join(Village, Village.id == CashSale.village_id, isouter=True).filter(
            or_(CashSale.bill_number.ilike(like), CashSale.customer_name.ilike(like), Village.name_en.ilike(like))
        )
    cash_sales = q.order_by(CashSale.id.desc()).all()
    return [_cash_sale_out(db, cs) for cs in cash_sales]


@router.post("", response_model=CashSaleOut)
def create_cash_sale(payload: CashSaleIn, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    if not payload.items:
        raise HTTPException(400, "Add at least one item.")

    settings = db.query(Settings).filter(Settings.business_id == business.id).first()
    fy = current_financial_year()
    prefix = settings.cash_sale_prefix if settings else "CASH"

    data = payload.model_dump(exclude={"items", "cgst_pct", "sgst_pct", "igst_pct"})

    if payload.gst_inclusive and payload.is_interstate:
        igst_pct = payload.igst_pct if payload.igst_pct is not None else ((settings.default_cgst_pct if settings else 0.0) * 2)
    else:
        igst_pct = 0.0
    if payload.gst_inclusive:
        # Computed per item below (each line carries its own gst_pct) --
        # these flat bill-level fields are only meaningful for the old
        # exclusive-of-GST path, so they're left at 0 here rather than
        # set to some single blended number that would misrepresent a
        # bill with mixed GST rates across its lines.
        cgst_pct = 0.0
        sgst_pct = 0.0
    else:
        cgst_pct = payload.cgst_pct if payload.cgst_pct is not None else (settings.default_cgst_pct if settings else 0.0)
        sgst_pct = payload.sgst_pct if payload.sgst_pct is not None else (settings.default_sgst_pct if settings else 0.0)

    def _build(bill_number: str) -> CashSale:
        cs = CashSale(
            **data,
            business_id=business.id,
            bill_number=bill_number,
            cgst_pct=cgst_pct,
            sgst_pct=sgst_pct,
            igst_pct=igst_pct,
        )
        db.add(cs)
        return cs

    cash_sale = allocate_numbered_row(db, lambda db: next_cash_sale_number(db, business.id, prefix, fy), _build)

    subtotal_paise = 0
    taxable_value_paise = 0
    gst_paise_total = 0
    for i, item in enumerate(payload.items):
        amount_paise = round(item.quantity * item.rate_paise)
        subtotal_paise += amount_paise

        item_gst_pct = item.gst_pct
        if item_gst_pct is None:
            product = db.get(Product, item.product_id) if item.product_id else None
            item_gst_pct = product.gst_pct if product else 0.0

        if payload.gst_inclusive:
            item_taxable_paise = round(amount_paise / (1 + item_gst_pct / 100)) if item_gst_pct else amount_paise
            item_gst_paise = amount_paise - item_taxable_paise
        else:
            # Pre-existing behaviour: GST is computed bill-wide from
            # cgst_pct+sgst_pct, never per item -- an item's own gst_pct
            # is still stored (for display/audit) but doesn't feed the
            # bill total on this path.
            item_taxable_paise = amount_paise
            item_gst_paise = 0

        taxable_value_paise += item_taxable_paise
        gst_paise_total += item_gst_paise

        db.add(
            CashSaleItem(
                cash_sale_id=cash_sale.id,
                product_id=item.product_id,
                description=item.description,
                quantity=item.quantity,
                unit=item.unit,
                rate_paise=item.rate_paise,
                amount_paise=amount_paise,
                gst_pct=item_gst_pct,
                taxable_value_paise=item_taxable_paise,
                gst_paise=item_gst_paise,
                sort_order=item.sort_order or i,
            )
        )

    cash_sale.subtotal_paise = subtotal_paise
    if payload.gst_inclusive:
        cash_sale.taxable_value_paise = taxable_value_paise
        if payload.is_interstate:
            cash_sale.igst_paise = gst_paise_total
            cash_sale.cgst_paise = 0
            cash_sale.sgst_paise = 0
        else:
            cash_sale.igst_paise = 0
            # Split the rounded total rather than each item's own
            # gst_paise/2 then re-summed -- avoids a 1-paise mismatch
            # between cgst_paise+sgst_paise and the real GST total on a
            # bill with an odd total paise amount.
            cash_sale.cgst_paise = gst_paise_total // 2
            cash_sale.sgst_paise = gst_paise_total - cash_sale.cgst_paise
        # Inclusive: the tax is already inside subtotal_paise, so
        # nothing is added on top.
        cash_sale.total_paise = subtotal_paise
    else:
        cash_sale.taxable_value_paise = subtotal_paise
        cash_sale.cgst_paise = round(subtotal_paise * cgst_pct / 100)
        cash_sale.sgst_paise = round(subtotal_paise * sgst_pct / 100)
        cash_sale.igst_paise = 0
        cash_sale.total_paise = subtotal_paise + cash_sale.cgst_paise + cash_sale.sgst_paise
    db.flush()

    post_cash_sale_stock_out(db, cash_sale)

    db.commit()
    db.refresh(cash_sale)
    return _cash_sale_out(db, cash_sale)


@router.get("/{cash_sale_id}", response_model=CashSaleOut)
def get_cash_sale(cash_sale_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    return _cash_sale_out(db, _get_owned_cash_sale(db, cash_sale_id, business))


@router.get("/{cash_sale_id}/print", response_class=HTMLResponse)
def print_cash_sale(cash_sale_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    cash_sale = _get_owned_cash_sale(db, cash_sale_id, business)
    from app.services.print_templates import render_cash_sale

    return render_cash_sale(cash_sale, db)
