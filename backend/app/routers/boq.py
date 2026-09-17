from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import BoqItem, Design, DesignLine, SchemeFile
from app.schemas import BoqItemIn, BoqItemOut
from app.services.boq_engine import suggest_boq_lines
from app.services.design_engine import DesignResult

router = APIRouter(prefix="/api/scheme-files/{file_id}/boq", tags=["boq"])


@router.get("", response_model=list[BoqItemOut])
def get_boq(file_id: int, db: Session = Depends(get_db)):
    return (
        db.query(BoqItem)
        .filter(BoqItem.scheme_file_id == file_id)
        .order_by(BoqItem.section, BoqItem.sort_order)
        .all()
    )


@router.put("", response_model=list[BoqItemOut])
def replace_boq(file_id: int, items: list[BoqItemIn], db: Session = Depends(get_db)):
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")
    db.query(BoqItem).filter(BoqItem.scheme_file_id == file_id).delete()
    out = []
    for item in items:
        amount = round(item.quantity * item.rate_paise)
        row = BoqItem(scheme_file_id=file_id, amount_paise=amount, **item.model_dump())
        db.add(row)
        out.append(row)
    db.commit()
    for row in out:
        db.refresh(row)
    return out


@router.post("/use-calculated", response_model=list[BoqItemOut])
def use_calculated(file_id: int, db: Session = Depends(get_db)):
    sf = db.get(SchemeFile, file_id)
    if not sf:
        raise HTTPException(404, "Scheme file not found")
    design = db.query(Design).filter(Design.scheme_file_id == file_id).first()
    if not design:
        raise HTTPException(400, "No design generated yet for this file.")
    lines = db.query(DesignLine).filter(DesignLine.design_id == design.id).all()
    laterals = [ln for ln in lines if ln.line_type == "lateral"]
    submains = [ln for ln in lines if ln.line_type == "submain"]

    result = DesignResult(
        orientation_angle_deg=design.orientation_angle_deg,
        total_lateral_length_m=sum(ln.length_m for ln in laterals),
        takeoff_count=len(laterals),
    )
    suggestions = suggest_boq_lines(
        result,
        submain_length_m=sum(ln.length_m for ln in submains),
        mainline_length_m=0.0,
        control_valve_count=max(1, design.submain_count),
        flush_valve_count=max(1, design.submain_count),
    )

    db.query(BoqItem).filter(BoqItem.scheme_file_id == file_id).delete()
    out = []
    for i, s in enumerate(suggestions):
        row = BoqItem(
            scheme_file_id=file_id,
            design_id=design.id,
            name=s.category_name,
            quantity=s.quantity,
            unit=s.unit,
            rate_paise=0,
            amount_paise=0,
            section=s.section,
            sort_order=i,
        )
        db.add(row)
        out.append(row)
    db.commit()
    for row in out:
        db.refresh(row)
    return out
