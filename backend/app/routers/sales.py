from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Farmer, Invoice, LandParcel, SchemeFile

router = APIRouter(prefix="/api/sales", tags=["sales"])

MONTHS = ["April", "May", "June", "July", "August", "September", "October",
          "November", "December", "January", "February", "March"]
MONTH_INDEX = {4: "April", 5: "May", 6: "June", 7: "July", 8: "August", 9: "September",
               10: "October", 11: "November", 12: "December", 1: "January", 2: "February", 3: "March"}


@router.get("/annexure-d")
def annexure_d(financial_year: str | None = None, db: Session = Depends(get_db)):
    q = db.query(Invoice)
    invoices = q.order_by(Invoice.date).all()

    by_month = {m: [] for m in MONTHS}
    grand_total = 0
    for inv in invoices:
        try:
            m = int(inv.date.split("-")[1])
        except (IndexError, ValueError):
            continue
        farmer = db.get(Farmer, inv.farmer_id)
        parcel = None
        if inv.scheme_file_id:
            sf = db.get(SchemeFile, inv.scheme_file_id)
            if sf and sf.land_parcel_id:
                parcel = db.get(LandParcel, sf.land_parcel_id)
        row = {
            "invoice_number": inv.invoice_number,
            "farmer_name": farmer.name if farmer else "",
            "area_ha": parcel.area_712_ha if parcel else None,
            "bill_date": inv.date,
            "bill_amount_paise": inv.total_paise,
        }
        by_month.get(MONTH_INDEX.get(m, "April"), []).append(row)
        grand_total += inv.total_paise

    return {"months": [{"name": m, "rows": by_month[m]} for m in MONTHS], "grand_total_paise": grand_total}
