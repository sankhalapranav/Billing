from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Purchase, PurchaseComponentItem, PurchaseItem, Supplier
from app.schemas import (
    GstrFilingIn,
    OpeningBalancesIn,
    PurchaseIn,
    PurchaseOut,
    SupplierIn,
    SupplierOut,
)
from app.services import ledger
from app.services.bis_categories import BIS_CATEGORY_CODES
from app.services.stock_engine import post_purchase_stock_in

router = APIRouter(tags=["purchases"])
suppliers_router = APIRouter(prefix="/api/suppliers", tags=["suppliers"])


@suppliers_router.get("", response_model=list[SupplierOut])
def list_suppliers(search: str | None = None, db: Session = Depends(get_db)):
    q = db.query(Supplier)
    if search:
        q = q.filter(Supplier.name.ilike(f"%{search}%"))
    return q.order_by(Supplier.name).all()


@suppliers_router.post("", response_model=SupplierOut)
def create_supplier(payload: SupplierIn, db: Session = Depends(get_db)):
    supplier = Supplier(**payload.model_dump())
    db.add(supplier)
    db.commit()
    db.refresh(supplier)
    return supplier


@router.get("/api/purchases", response_model=list[PurchaseOut])
def list_purchases(financial_year: str | None = None, company_id: int | None = None, db: Session = Depends(get_db)):
    q = db.query(Purchase)
    if financial_year:
        q = q.filter(Purchase.financial_year == financial_year)
    if company_id:
        q = q.filter(Purchase.manufacturing_company_id == company_id)
    return q.order_by(Purchase.id.desc()).all()


@router.post("/api/purchases", response_model=PurchaseOut)
def create_purchase(payload: PurchaseIn, db: Session = Depends(get_db)):
    supplier = db.get(Supplier, payload.supplier_id)
    if not supplier:
        raise HTTPException(404, "Supplier not found")
    data = payload.model_dump()
    items_data = data.pop("items")
    component_quantities = data.pop("component_quantities")
    total = sum(round(i["quantity"] * i["rate_paise"] * (1 + i["gst_pct"] / 100)) for i in items_data)
    purchase = Purchase(**data, total_paise=total)
    db.add(purchase)
    db.flush()
    for item in items_data:
        amount = round(item["quantity"] * item["rate_paise"])
        db.add(PurchaseItem(purchase_id=purchase.id, amount_paise=amount, **item))
    for code, qty in component_quantities.items():
        if code in BIS_CATEGORY_CODES and qty:
            db.add(PurchaseComponentItem(purchase_id=purchase.id, category_code=code, quantity=qty))
    db.commit()
    db.refresh(purchase)
    post_purchase_stock_in(db, purchase)
    return purchase


@router.get("/api/purchases/batches")
def list_batches(product_id: int | None = None, db: Session = Depends(get_db)):
    """Real, already-recorded batch numbers -- for the Tax Invoice's Batch
    No. picker (app/services/papers.py). Never a free-invented value:
    a batch only shows up here once it's actually been purchased in.
    Optionally scoped to one product; BOQ rows don't yet link to a
    catalog product (README "Known simplifications"), so most callers
    leave this off and get every recorded batch, most recent bill first.
    """
    q = db.query(PurchaseItem.batch_no, Purchase.bill_date).join(Purchase, Purchase.id == PurchaseItem.purchase_id)
    q = q.filter(PurchaseItem.batch_no.isnot(None), PurchaseItem.batch_no != "")
    if product_id:
        q = q.filter(PurchaseItem.product_id == product_id)
    rows = q.order_by(Purchase.bill_date.desc()).all()
    seen: list[str] = []
    for batch_no, _bill_date in rows:
        if batch_no not in seen:
            seen.append(batch_no)
    return [{"batch_no": b} for b in seen]


@router.get("/api/purchases/annexure-5a")
def annexure_5a(company_id: int, financial_year: str | None = None, db: Session = Depends(get_db)):
    fy = financial_year or ledger.current_financial_year()
    return ledger.purchase_register(db, company_id, fy)


@router.get("/api/purchases/opening-balance")
def get_opening_balance(company_id: int, financial_year: str | None = None, db: Session = Depends(get_db)):
    fy = financial_year or ledger.current_financial_year()
    quantities, is_explicit = ledger.get_opening_balances(db, company_id, fy)
    return {"company_id": company_id, "financial_year": fy, "quantities": quantities, "is_explicit": is_explicit}


@router.put("/api/purchases/opening-balance")
def put_opening_balance(payload: OpeningBalancesIn, db: Session = Depends(get_db)):
    ledger.set_opening_balances(db, payload.company_id, payload.financial_year, payload.quantities)
    return {"company_id": payload.company_id, "financial_year": payload.financial_year, "quantities": payload.quantities, "is_explicit": True}


@router.get("/api/purchases/gstr-filing")
def get_gstr_filing(company_id: int, financial_year: str, month: int, db: Session = Depends(get_db)):
    row = ledger.get_gstr_filing(db, company_id, financial_year, month)
    return {
        "company_id": company_id,
        "financial_year": financial_year,
        "month": month,
        "gstr3b_filed_on": row.gstr3b_filed_on if row else None,
        "gstr1_filed_on": row.gstr1_filed_on if row else None,
    }


@router.put("/api/purchases/gstr-filing")
def put_gstr_filing(payload: GstrFilingIn, db: Session = Depends(get_db)):
    row = ledger.set_gstr_filing(
        db, payload.company_id, payload.financial_year, payload.month, payload.gstr3b_filed_on, payload.gstr1_filed_on
    )
    return {
        "company_id": row.manufacturing_company_id,
        "financial_year": row.financial_year,
        "month": row.month,
        "gstr3b_filed_on": row.gstr3b_filed_on,
        "gstr1_filed_on": row.gstr1_filed_on,
    }
