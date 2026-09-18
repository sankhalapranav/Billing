from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.services import ledger
from app.services.register_print import render_sales_register

router = APIRouter(prefix="/api/sales", tags=["sales"])


@router.get("/annexure-d")
def annexure_d(company_id: int | None = None, financial_year: str | None = None, db: Session = Depends(get_db)):
    fy = financial_year or ledger.current_financial_year()
    return ledger.sales_register(db, fy, company_id=company_id)


@router.get("/annexure-d/print", response_class=HTMLResponse)
def annexure_d_print(company_id: int | None = None, financial_year: str | None = None, db: Session = Depends(get_db)):
    fy = financial_year or ledger.current_financial_year()
    return render_sales_register(ledger.sales_register(db, fy, company_id=company_id))
