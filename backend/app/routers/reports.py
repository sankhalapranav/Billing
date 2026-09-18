import csv
import io

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Farmer, Invoice, Purchase, Quotation, Village

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _csv_response(rows: list[dict], filename: str) -> StreamingResponse:
    buf = io.StringIO()
    if rows:
        writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/sales")
def sales_report(format: str = "json", db: Session = Depends(get_db)):
    invoices = db.query(Invoice).order_by(Invoice.date).all()
    rows = [
        {"invoice_number": i.invoice_number, "date": i.date, "farmer_id": i.farmer_id,
         "total_rupees": i.total_paise / 100}
        for i in invoices
    ]
    if format == "csv":
        return _csv_response(rows, "sales_report.csv")
    return rows


@router.get("/purchase")
def purchase_report(format: str = "json", db: Session = Depends(get_db)):
    purchases = db.query(Purchase).order_by(Purchase.bill_date).all()
    rows = [
        {"bill_no": p.bill_no, "bill_date": p.bill_date, "supplier_id": p.supplier_id,
         "total_rupees": p.total_paise / 100}
        for p in purchases
    ]
    if format == "csv":
        return _csv_response(rows, "purchase_report.csv")
    return rows


@router.get("/farmers")
def farmers_report(village_id: int | None = None, format: str = "json", db: Session = Depends(get_db)):
    q = db.query(Farmer)
    if village_id:
        q = q.filter(Farmer.village_id == village_id)
    farmers = q.all()
    rows = []
    for f in farmers:
        village = db.get(Village, f.village_id) if f.village_id else None
        rows.append({"name": f.name, "mobile": f.mobile, "village": village.name_en if village else ""})
    if format == "csv":
        return _csv_response(rows, "farmers_report.csv")
    return rows


@router.get("/quotations")
def quotations_report(status: str | None = None, format: str = "json", db: Session = Depends(get_db)):
    q = db.query(Quotation)
    if status:
        q = q.filter(Quotation.status == status)
    rows = [
        {"quotation_number": qt.quotation_number, "date": qt.date, "status": qt.status,
         "grand_total_rupees": qt.grand_total_paise / 100}
        for qt in q.all()
    ]
    if format == "csv":
        return _csv_response(rows, "quotations_report.csv")
    return rows


@router.get("/stock")
def stock_report(db: Session = Depends(get_db)):
    from app.routers.stock import current_stock

    return current_stock(db)


@router.get("/scheme")
def scheme_report(scheme_id: int, db: Session = Depends(get_db)):
    from app.routers.schemes import dashboard

    return dashboard(scheme_id, db)


@router.get("/design-materials")
def design_materials_report(design_id: int, db: Session = Depends(get_db)):
    from app.models import BoqItem

    items = db.query(BoqItem).filter(BoqItem.design_id == design_id).all()
    return [
        {"name": i.name, "quantity": i.quantity, "unit": i.unit, "amount_rupees": i.amount_paise / 100}
        for i in items
    ]
