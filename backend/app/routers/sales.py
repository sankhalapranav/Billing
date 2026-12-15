from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Business, Settings
from app.services import ledger
from app.services.register_csv import render_sales_register_csv
from app.services.register_print import render_sales_register
from app.services.tenancy import get_active_business, get_owned_company

router = APIRouter(prefix="/api/sales", tags=["sales"])


@router.get("/annexure-d")
def annexure_d(
    company_id: int | None = None,
    financial_year: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    if company_id is not None:
        get_owned_company(db, company_id, business)
    fy = financial_year or ledger.current_financial_year()
    return ledger.sales_register(db, fy, business_id=business.id, company_id=company_id)


@router.get("/annexure-d/print", response_class=HTMLResponse)
def annexure_d_print(
    company_id: int | None = None,
    financial_year: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    if company_id is not None:
        get_owned_company(db, company_id, business)
    fy = financial_year or ledger.current_financial_year()
    settings = db.query(Settings).filter(Settings.business_id == business.id).first()
    return render_sales_register(
        ledger.sales_register(db, fy, business_id=business.id, company_id=company_id),
        settings.shop_name if settings else None,
    )


@router.get("/annexure-d/csv")
def annexure_d_csv(
    company_id: int | None = None,
    financial_year: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    if company_id is not None:
        get_owned_company(db, company_id, business)
    fy = financial_year or ledger.current_financial_year()
    csv_text = render_sales_register_csv(ledger.sales_register(db, fy, business_id=business.id, company_id=company_id))
    return StreamingResponse(
        iter([csv_text]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=sales_register_{fy}.csv"},
    )
