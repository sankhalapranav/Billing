from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import BoqItem, Business, Design, DesignLine, SchemeFile
from app.schemas import BoqItemIn, BoqItemOut
from app.services import pipe_lookup
from app.services.boq_engine import suggest_boq_lines
from app.services.catalog_lookup import find_lateral_product, find_product as _find_product
from app.services.design_engine import DesignResult
from app.services.lateral_rule import enforce_lateral_size
from app.services.tenancy import get_active_business

router = APIRouter(prefix="/api/scheme-files/{file_id}/boq", tags=["boq"])


def _get_owned_scheme_file(db: Session, file_id: int, business: Business) -> SchemeFile:
    sf = db.get(SchemeFile, file_id)
    if not sf or sf.business_id != business.id:
        raise HTTPException(404, "Scheme file not found")
    return sf


@router.get("", response_model=list[BoqItemOut])
def get_boq(file_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    _get_owned_scheme_file(db, file_id, business)
    return (
        db.query(BoqItem)
        .filter(BoqItem.scheme_file_id == file_id)
        .order_by(BoqItem.section, BoqItem.sort_order)
        .all()
    )


@router.put("", response_model=list[BoqItemOut])
def replace_boq(
    file_id: int, items: list[BoqItemIn], db: Session = Depends(get_db), business: Business = Depends(get_active_business)
):
    _get_owned_scheme_file(db, file_id, business)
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


@router.post("/from-area-lookup", response_model=list[BoqItemOut])
def from_area_lookup(
    file_id: int,
    lateral_spacing: str,
    lateral_size: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    """Auto-fill the Fixed Cost pipe/lateral/valve rows straight from the
    dealer's own Area(ha) -> material reference table -- no field polygon
    or map corners required. This is the "does it trigger automatically"
    path: call it whenever Area and lateral spacing are known, e.g. right
    after Step 1 is saved, or whenever either value changes.

    lateral_size (e.g. "12mm"/"16mm"), when passed, both drives the
    Lateral row's product auto-link below and fixes itself onto the
    scheme file the first time it's seen -- the same diameter is reused
    on every later BOQ edit for this file without asking again."""
    sf = _get_owned_scheme_file(db, file_id, business)
    if not sf.irrigation_area_ha:
        raise HTTPException(400, "Set the Drip Installation Area (ha) first.")

    if lateral_size and not sf.lateral_size:
        sf.lateral_size = enforce_lateral_size(sf.irrigation_area_ha, lateral_size)
    lateral_size = sf.lateral_size

    try:
        result = pipe_lookup.lookup(sf.irrigation_area_ha, lateral_spacing)
    except ValueError as e:
        raise HTTPException(400, str(e))

    # Keep any PVC Fittings rows the operator already has; only replace the
    # Fixed Cost pipe/lateral/valve rows this lookup is responsible for.
    existing = db.query(BoqItem).filter(BoqItem.scheme_file_id == file_id).all()
    kept = [i for i in existing if i.section != "fixed_cost"]
    for item in existing:
        if item.section == "fixed_cost":
            db.delete(item)
    db.flush()

    out = list(kept)
    sort_order = 0
    for size_mm, length_m in result.pipe_lengths_m.items():
        if length_m <= 0:
            continue
        size_spec = f"{size_mm} X 4 KG"
        product = _find_product(db, business.id, "Pipe", size_spec)
        rate_paise = product.default_rate_paise if product else 0
        row = BoqItem(
            scheme_file_id=file_id,
            name="Main / Sub Main Line",
            size_spec=size_spec,
            quantity=length_m,
            unit="m",
            rate_paise=rate_paise,
            amount_paise=round(length_m * rate_paise),
            section="fixed_cost",
            sort_order=sort_order,
            product_id=product.id if product else None,
        )
        db.add(row)
        out.append(row)
        sort_order += 1

    # Auto-linked only once the farmer's lateral diameter is actually
    # fixed on this file (sf.lateral_size) -- before that, the lookup
    # table only ever names a row/lateral *spacing* (e.g. "1.20 x 0.60"),
    # which has no honest correspondence to a Lateral product's own
    # dripper class/size in the catalog, so it's left for the operator to
    # pick via the BOQ table's own Product column.
    lateral_product = find_lateral_product(db, business.id, lateral_size) if lateral_size else None
    lateral_rate = lateral_product.default_rate_paise if lateral_product else 0
    lateral_row = BoqItem(
        scheme_file_id=file_id,
        name="Lateral",
        size_spec=lateral_product.size_spec if lateral_product else f"Spacing {result.lateral_spacing_label.replace('x', ' x ')} m",
        quantity=result.lateral_length_m,
        unit="m",
        rate_paise=lateral_rate,
        amount_paise=round(result.lateral_length_m * lateral_rate),
        section="fixed_cost",
        sort_order=sort_order,
        product_id=lateral_product.id if lateral_product else None,
    )
    db.add(lateral_row)
    out.append(lateral_row)
    sort_order += 1

    for valve in result.control_valves:
        product = _find_product(db, business.id, "Control Ball Valve", valve.size_mm)
        rate_paise = product.default_rate_paise if product else 0
        row = BoqItem(
            scheme_file_id=file_id,
            name="Control Ball Valve",
            size_spec=valve.size_mm,
            quantity=valve.count,
            unit="No.",
            rate_paise=rate_paise,
            amount_paise=round(valve.count * rate_paise),
            section="fixed_cost",
            sort_order=sort_order,
            product_id=product.id if product else None,
        )
        db.add(row)
        out.append(row)
        sort_order += 1

    if result.flush_valve:
        product = _find_product(db, business.id, "Flush Valve", result.flush_valve.size_mm)
        rate_paise = product.default_rate_paise if product else 0
        row = BoqItem(
            scheme_file_id=file_id,
            name="Flush Valve",
            size_spec=result.flush_valve.size_mm,
            quantity=result.flush_valve.count,
            unit="No.",
            rate_paise=rate_paise,
            amount_paise=round(result.flush_valve.count * rate_paise),
            section="fixed_cost",
            sort_order=sort_order,
            product_id=product.id if product else None,
        )
        db.add(row)
        out.append(row)

    db.commit()
    for row in out:
        db.refresh(row)
    return out


@router.post("/use-calculated", response_model=list[BoqItemOut])
def use_calculated(file_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    _get_owned_scheme_file(db, file_id, business)
    design = db.query(Design).filter(Design.scheme_file_id == file_id).first()
    if not design:
        raise HTTPException(400, "No design generated yet for this file.")
    lines = db.query(DesignLine).filter(DesignLine.design_id == design.id).all()
    laterals = [ln for ln in lines if ln.line_type == "lateral"]
    submains = [ln for ln in lines if ln.line_type == "submain"]
    # "mainline1" today, but matched by prefix since a real network can
    # have more than one trunk run (mainline2, ...) -- see DesignLine's
    # own line_type comment.
    mainlines = [ln for ln in lines if ln.line_type.startswith("mainline")]

    result = DesignResult(
        orientation_angle_deg=design.orientation_angle_deg,
        total_lateral_length_m=sum(ln.length_m for ln in laterals),
        takeoff_count=len(laterals),
    )
    suggestions = suggest_boq_lines(
        result,
        submain_length_m=sum(ln.length_m for ln in submains),
        mainline_length_m=sum(ln.length_m for ln in mainlines),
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
