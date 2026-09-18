from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Product, ProductCategory, StockMovement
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
