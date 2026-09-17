from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.services import ledger

router = APIRouter(prefix="/api/sales", tags=["sales"])


@router.get("/annexure-d")
def annexure_d(financial_year: str | None = None, db: Session = Depends(get_db)):
    fy = financial_year or ledger.current_financial_year()
    return ledger.sales_register(db, fy)
