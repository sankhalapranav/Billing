from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import ManufacturingCompany, Product, ProductCategory, StockMovement
from app.services import ledger
from app.services.register_csv import render_stock_register_csv
from app.services.register_print import render_stock_book

router = APIRouter(prefix="/api/stock", tags=["stock"])

LOW_STOCK_THRESHOLD = 10


@router.get("")
def current_stock(db: Session = Depends(get_db)):
    products = db.query(Product).filter(Product.is_active.is_(True)).all()
    out = []
    for p in products:
        last = (
            db.query(StockMovement)
            .filter(StockMovement.product_id == p.id)
            .order_by(StockMovement.id.desc())
            .first()
        )
        category = db.get(ProductCategory, p.category_id)
        out.append(
            {
                "product_id": p.id,
                "category": category.name if category else "",
                "size_spec": p.size_spec,
                "unit": p.unit,
                "balance": last.balance_after if last else 0.0,
            }
        )
    return out


@router.get("/low")
def low_stock(db: Session = Depends(get_db)):
    rows = current_stock(db)
    return [r for r in rows if r["balance"] < LOW_STOCK_THRESHOLD]


@router.get("/companies-overview")
def companies_overview(financial_year: str | None = None, db: Session = Depends(get_db)):
    """One row per authorised company, each with its BIS-category item
    count and how many of those categories have gone negative (oversold
    stock) -- the reference app's own माझा स्टॉक screen groups the stock
    book by company this way, rather than making the operator pick one
    company from a bare dropdown before seeing anything (StockRegister.tsx's
    existing /api/stock/book flow, still used for the full drill-down once
    a company is picked here)."""
    fy = financial_year or ledger.current_financial_year()
    companies = db.query(ManufacturingCompany).order_by(ManufacturingCompany.name).all()
    rows = []
    for company in companies:
        book = ledger.stock_book(db, company.id, fy)
        balances = book["closing_balances"]
        active_categories = {code: qty for code, qty in balances.items() if qty}
        if not active_categories and not book["purchase_bills"]:
            continue  # a company with zero activity this year has nothing to show
        negative = {code: qty for code, qty in active_categories.items() if qty < 0}
        rows.append(
            {
                "company_id": company.id,
                "company_name": company.name,
                "item_count": len(active_categories),
                "negative_count": len(negative),
            }
        )
    rows.sort(key=lambda r: r["negative_count"], reverse=True)
    return rows


@router.get("/book")
def stock_book(company_id: int, financial_year: str | None = None, db: Session = Depends(get_db)):
    fy = financial_year or ledger.current_financial_year()
    return ledger.stock_book(db, company_id, fy)


@router.get("/book/print", response_class=HTMLResponse)
def stock_book_print(company_id: int, financial_year: str | None = None, db: Session = Depends(get_db)):
    fy = financial_year or ledger.current_financial_year()
    return render_stock_book(ledger.stock_book(db, company_id, fy))


@router.get("/book/csv")
def stock_book_csv(company_id: int, financial_year: str | None = None, db: Session = Depends(get_db)):
    fy = financial_year or ledger.current_financial_year()
    csv_text = render_stock_register_csv(ledger.stock_book(db, company_id, fy))
    return StreamingResponse(
        iter([csv_text]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=stock_book_{fy}.csv"},
    )


@router.get("/ledger")
def stock_ledger(product_id: int, financial_year: str | None = None, db: Session = Depends(get_db)):
    q = db.query(StockMovement).filter(StockMovement.product_id == product_id)
    if financial_year:
        q = q.filter(StockMovement.financial_year == financial_year)
    movements = q.order_by(StockMovement.id).all()
    return [
        {
            "movement_type": m.movement_type,
            "reference_type": m.reference_type,
            "reference_id": m.reference_id,
            "quantity": m.quantity,
            "balance_after": m.balance_after,
            "moved_at": m.moved_at,
        }
        for m in movements
    ]
