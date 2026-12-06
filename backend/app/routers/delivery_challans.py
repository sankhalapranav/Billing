from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import DeliveryChallan, DeliveryChallanItem, SchemeFile
from app.schemas import DeliveryChallanIn, DeliveryChallanOut
from app.services.ledger import current_financial_year
from app.services.numbering import next_delivery_challan_number

router = APIRouter(prefix="/api/delivery-challans", tags=["delivery-challans"])


@router.get("", response_model=list[DeliveryChallanOut])
def list_delivery_challans(scheme_file_id: int | None = None, db: Session = Depends(get_db)):
    q = db.query(DeliveryChallan)
    if scheme_file_id:
        q = q.filter(DeliveryChallan.scheme_file_id == scheme_file_id)
    return q.order_by(DeliveryChallan.id.desc()).all()


@router.post("", response_model=DeliveryChallanOut)
def create_delivery_challan(payload: DeliveryChallanIn, db: Session = Depends(get_db)):
    scheme_file = db.get(SchemeFile, payload.scheme_file_id)
    if not scheme_file:
        raise HTTPException(404, "Scheme file not found")

    fy = current_financial_year()
    number = next_delivery_challan_number(db, fy)

    data = payload.model_dump()
    items_data = data.pop("items")
    challan = DeliveryChallan(**data, farmer_id=scheme_file.farmer_id, challan_number=number)
    db.add(challan)
    db.flush()
    for i, item in enumerate(items_data):
        item.setdefault("sort_order", i)
        db.add(DeliveryChallanItem(challan_id=challan.id, **item))
    db.commit()
    db.refresh(challan)
    return challan


@router.get("/{challan_id}", response_model=DeliveryChallanOut)
def get_delivery_challan(challan_id: int, db: Session = Depends(get_db)):
    challan = db.get(DeliveryChallan, challan_id)
    if not challan:
        raise HTTPException(404, "Delivery challan not found")
    return challan


@router.get("/{challan_id}/print", response_class=HTMLResponse)
def print_delivery_challan(challan_id: int, db: Session = Depends(get_db)):
    challan = db.get(DeliveryChallan, challan_id)
    if not challan:
        raise HTTPException(404, "Delivery challan not found")
    from app.services.print_templates import render_delivery_challan

    return render_delivery_challan(challan, db)
