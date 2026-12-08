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
    """One row per product PER manufacturing company it's ever been
    stocked against -- a size_spec bought from two different companies
    (e.g. a 16mm lateral from both Basant and Paragon) shows as two
    separate balances, never pooled into one, matching how the
    regulatory Stock Book already keeps each company's figures apart.
    Stock moved before this split existed (or an invoice/challan with no
    company of its own) shows under company_id/company_name = None, its
    own "unassigned" bucket rather than merged into a real company's row."""
    products = {p.id: p for p in db.query(Product).filter(Product.is_active.is_(True)).all()}
    categories = {c.id: c for c in db.query(ProductCategory).all()}
    companies = {c.id: c.name for c in db.query(ManufacturingCompany).all()}

    pairs = set(
        db.query(StockMovement.product_id, StockMovement.manufacturing_company_id)
        .filter(StockMovement.product_id.in_(products.keys()))
        .distinct()
        .all()
    )
    # A product never purchased in yet still shows, at a zero balance --
    # same as before this company split existed -- rather than vanishing
    # from the list just because it has no stock movements at all.
    moved_product_ids = {product_id for product_id, _ in pairs}
    for product_id in products:
        if product_id not in moved_product_ids:
            pairs.add((product_id, None))

    out = []
    for product_id, company_id in pairs:
        p = products[product_id]
        last = (
            db.query(StockMovement)
            .filter(
                StockMovement.product_id == product_id,
                StockMovement.manufacturing_company_id == company_id,
            )
            .order_by(StockMovement.id.desc())
            .first()
        )
        category = categories.get(p.category_id)
        out.append(
            {
                "product_id": p.id,
                "category": category.name if category else "",
                "size_spec": p.size_spec,
                "unit": p.unit,
                "balance": last.balance_after if last else 0.0,
                "manufacturing_company_id": company_id,
                "manufacturing_company_name": companies.get(company_id),
            }
        )
    out.sort(key=lambda r: (r["manufacturing_company_name"] or "", r["category"], r["size_spec"]))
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
def stock_ledger(
    product_id: int,
    manufacturing_company_id: int | None = None,
    financial_year: str | None = None,
    db: Session = Depends(get_db),
):
    """manufacturing_company_id is optional but should normally be given:
    balance_after is a running total within one company's own bucket (see
    StockMovement.manufacturing_company_id), so without it this mixes two
    companies' separately-running balances into one id-ordered list,
    where balance_after would jump around rather than read as one real
    ledger."""
    q = db.query(StockMovement).filter(StockMovement.product_id == product_id)
    if manufacturing_company_id is not None:
        q = q.filter(StockMovement.manufacturing_company_id == manufacturing_company_id)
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
            "manufacturing_company_id": m.manufacturing_company_id,
        }
        for m in movements
    ]
