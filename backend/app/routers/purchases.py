from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Purchase, PurchaseItem, Supplier
from app.schemas import (
    PurchaseIn,
    PurchaseOut,
    StockOpeningBalanceIn,
    StockOpeningBalanceOut,
    SupplierIn,
    SupplierOut,
)
from app.services import ledger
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
    total = sum(round(i["quantity"] * i["rate_paise"] * (1 + i["gst_pct"] / 100)) for i in items_data)
    purchase = Purchase(**data, total_paise=total)
    db.add(purchase)
    db.flush()
    for item in items_data:
        amount = round(item["quantity"] * item["rate_paise"])
        db.add(PurchaseItem(purchase_id=purchase.id, amount_paise=amount, **item))
    db.commit()
    db.refresh(purchase)
    post_purchase_stock_in(db, purchase)
    return purchase


@router.get("/api/purchases/annexure-5a")
def annexure_5a(company_id: int | None = None, financial_year: str | None = None, db: Session = Depends(get_db)):
    fy = financial_year or ledger.current_financial_year()
    return ledger.purchase_register(db, fy, company_id)


@router.get("/api/purchases/opening-balance", response_model=StockOpeningBalanceOut)
def get_opening_balance(product_id: int, financial_year: str | None = None, db: Session = Depends(get_db)):
    fy = financial_year or ledger.current_financial_year()
    quantity, is_explicit = ledger.get_opening_balance(db, product_id, fy)
    return {"product_id": product_id, "financial_year": fy, "quantity": quantity, "is_explicit": is_explicit}


@router.put("/api/purchases/opening-balance", response_model=StockOpeningBalanceOut)
def put_opening_balance(payload: StockOpeningBalanceIn, db: Session = Depends(get_db)):
    ledger.set_opening_balance(db, payload.product_id, payload.financial_year, payload.quantity)
    return {
        "product_id": payload.product_id,
        "financial_year": payload.financial_year,
        "quantity": payload.quantity,
        "is_explicit": True,
    }
