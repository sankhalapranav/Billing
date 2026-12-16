import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import (
    Business,
    Crop,
    Design,
    DesignComponent,
    DesignLine,
    DesignSelectionPolygon,
    Farmer,
    LandParcel,
    SchemeFile,
)
from app.schemas import DesignComponentIn, DesignComponentOut, DesignIn, DesignOut
from app.services import geometry
from app.services.design_engine import generate_design, route_mainline
from app.services.tenancy import get_active_business

router = APIRouter(prefix="/api", tags=["designs"])


def _get_owned_design(db: Session, design_id: int, business: Business) -> Design:
    """Design/DesignComponent/DesignLine are deliberately plain child
    tables (no business_id of their own -- see app/models/base.py's
    TenantBase docstring): ownership is always checked transitively,
    through the Design's own SchemeFile, never 403'd (so probing
    another business's design id doesn't even confirm existence)."""
    design = db.get(Design, design_id)
    if not design:
        raise HTTPException(404, "Design not found")
    sf = db.get(SchemeFile, design.scheme_file_id)
    if not sf or sf.business_id != business.id:
        raise HTTPException(404, "Design not found")
    return design


@router.get("/designs/{design_id}")
def get_design(design_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    """Design + its persisted lines/components -- lets the interactive
    canvas (DesignPanel.tsx) restore a previously generated layout and
    its manually placed valves/filters/grommets/takeoffs when the
    operator reopens a scheme file, instead of only ever showing the
    in-memory result of the /generate call that just ran."""
    design = _get_owned_design(db, design_id, business)
    lines = db.query(DesignLine).filter(DesignLine.design_id == design_id).all()
    components = db.query(DesignComponent).filter(DesignComponent.design_id == design_id).all()
    return {
        "id": design.id,
        "scheme_file_id": design.scheme_file_id,
        "status": design.status,
        "estimated_plants": design.estimated_plants,
        "estimated_drippers": design.estimated_drippers,
        "water_source_type": design.water_source_type,
        "water_source_x_m": design.water_source_x_m,
        "water_source_y_m": design.water_source_y_m,
        "water_source_set": design.water_source_set,
        "laterals": [
            {"points": json.loads(ln.geometry_json), "length_m": ln.length_m}
            for ln in lines
            if ln.line_type == "lateral"
        ],
        "submains": [
            {"points": json.loads(ln.geometry_json), "length_m": ln.length_m}
            for ln in lines
            if ln.line_type == "submain"
        ],
        "mainlines": [
            {"points": json.loads(ln.geometry_json), "length_m": ln.length_m}
            for ln in lines
            if ln.line_type.startswith("mainline")
        ],
        "components": components,
    }


@router.post("/designs/{design_id}/components", response_model=DesignComponentOut)
def add_component(
    design_id: int, payload: DesignComponentIn, db: Session = Depends(get_db), business: Business = Depends(get_active_business)
):
    _get_owned_design(db, design_id, business)
    component = DesignComponent(design_id=design_id, **payload.model_dump())
    db.add(component)
    db.commit()
    db.refresh(component)
    return component


@router.put("/designs/{design_id}/components/{component_id}", response_model=DesignComponentOut)
def update_component(
    design_id: int,
    component_id: int,
    payload: DesignComponentIn,
    db: Session = Depends(get_db),
    business: Business = Depends(get_active_business),
):
    _get_owned_design(db, design_id, business)
    component = db.get(DesignComponent, component_id)
    if not component or component.design_id != design_id:
        raise HTTPException(404, "Component not found")
    for k, v in payload.model_dump().items():
        setattr(component, k, v)
    db.commit()
    db.refresh(component)
    return component


@router.delete("/designs/{design_id}/components/{component_id}")
def delete_component(
    design_id: int, component_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)
):
    _get_owned_design(db, design_id, business)
    component = db.get(DesignComponent, component_id)
    if not component or component.design_id != design_id:
        raise HTTPException(404, "Component not found")
    db.delete(component)
    db.commit()
    return {"ok": True}


@router.get("/scheme-files/{file_id}/design", response_model=DesignOut)
def get_design_for_scheme_file(file_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    """So reopening a scheme file's wizard can resume the design that was
    already generated for it -- without this, DesignPanel.tsx never
    learns a design (and its persisted lines/manually placed
    components) already exists, and the canvas looks empty until
    Generate Design is pressed again."""
    sf = db.get(SchemeFile, file_id)
    if not sf or sf.business_id != business.id:
        raise HTTPException(404, "Scheme file not found")
    design = db.query(Design).filter(Design.scheme_file_id == file_id).first()
    if not design:
        raise HTTPException(404, "No design yet for this scheme file")
    return design


@router.post("/scheme-files/{file_id}/design", response_model=DesignOut)
def create_or_replace_design(
    file_id: int, payload: DesignIn, db: Session = Depends(get_db), business: Business = Depends(get_active_business)
):
    sf = db.get(SchemeFile, file_id)
    if not sf or sf.business_id != business.id:
        raise HTTPException(404, "Scheme file not found")
    design = db.query(Design).filter(Design.scheme_file_id == file_id).first()
    if design:
        for k, v in payload.model_dump().items():
            setattr(design, k, v)
    else:
        design = Design(scheme_file_id=file_id, **payload.model_dump())
        db.add(design)
    db.commit()
    db.refresh(design)
    return design


@router.post("/designs/{design_id}/generate")
def generate(design_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    design = _get_owned_design(db, design_id, business)
    sf = db.get(SchemeFile, design.scheme_file_id)
    parcel = db.get(LandParcel, sf.land_parcel_id) if sf and sf.land_parcel_id else None

    if not parcel or len(parcel.corners) < 3:
        raise HTTPException(
            400,
            "The field needs at least 3 marked corners before a layout can be generated. "
            "Use 'Select Farm on Map' on the Farmer & Field step first.",
        )
    if not sf.row_spacing_m or not sf.plant_spacing_m:
        raise HTTPException(400, "Row spacing and plant spacing must be set first.")

    # When a partial-area selection is linked to this design, generate the
    # layout from THAT polygon only -- never the full parcel -- per
    # LAND_PARCEL_DATABASE_AND_IMPLEMENTATION_PLAN.md's explicit rule.
    if design.design_selection_polygon_id:
        selection = db.get(DesignSelectionPolygon, design.design_selection_polygon_id)
        if not selection or selection.land_parcel_id != parcel.id:
            raise HTTPException(400, "The linked partial-area selection no longer exists for this parcel.")
        if len(selection.corners) < 3:
            raise HTTPException(400, "The linked partial-area selection has no boundary to generate from.")
        corners = [{"latitude": c.latitude, "longitude": c.longitude} for c in selection.corners]
    else:
        corners = [{"latitude": c.latitude, "longitude": c.longitude} for c in parcel.corners]

    field = geometry.project_corners(corners)
    if field.polygon is None:
        raise HTTPException(400, "Could not build a valid field polygon from the marked corners.")

    result = generate_design(
        points_m=field.points_m,
        row_spacing_m=sf.row_spacing_m,
        plant_spacing_m=sf.plant_spacing_m,
        orientation_mode=design.orientation_mode,
        custom_angle_deg=design.orientation_angle_deg,
        lateral_max_length_m=design.lateral_max_length_m,
        submain_count=design.submain_count,
    )

    # Mainline: a straight, measured connection from the water source to
    # the network -- see route_mainline()'s own docstring for exactly what
    # this is (and isn't). Only drawn once an operator has actually placed
    # a source; never defaults to (0, 0), which is a real point in this
    # local metric frame, not "no source."
    mainlines = (
        route_mainline((design.water_source_x_m, design.water_source_y_m), result.submains, result.laterals)
        if design.water_source_set
        else []
    )

    db.query(DesignLine).filter(DesignLine.design_id == design.id).delete()
    for lat in result.laterals:
        db.add(
            DesignLine(
                design_id=design.id,
                line_type="lateral",
                geometry_json=json.dumps(lat.points),
                length_m=lat.length_m,
            )
        )
    for sm in result.submains:
        db.add(
            DesignLine(
                design_id=design.id,
                line_type="submain",
                geometry_json=json.dumps(sm.points),
                length_m=sm.length_m,
            )
        )
    for ml in mainlines:
        db.add(
            DesignLine(
                design_id=design.id,
                line_type="mainline1",
                geometry_json=json.dumps(ml.points),
                length_m=ml.length_m,
            )
        )
    design.orientation_angle_deg = result.orientation_angle_deg
    design.estimated_plants = result.estimated_plants
    design.estimated_drippers = result.estimated_drippers
    design.status = "generated"
    db.commit()

    return {
        "area_m2": result.area_m2,
        "area_ha": round(result.area_m2 / 10000, 4),
        "total_lateral_length_m": result.total_lateral_length_m,
        "suggested_lateral_length_m": result.suggested_lateral_length_m,
        "estimated_plants": result.estimated_plants,
        "estimated_drippers": result.estimated_drippers,
        "takeoff_count": result.takeoff_count,
        "lateral_count": len(result.laterals),
        "submain_count": len(result.submains),
        "mainline_count": len(mainlines),
        "total_mainline_length_m": round(sum(ml.length_m for ml in mainlines), 2),
        "orientation_angle_deg": result.orientation_angle_deg,
        "laterals": [{"points": lt.points, "length_m": lt.length_m} for lt in result.laterals],
        "submains": [{"points": sm.points, "length_m": sm.length_m} for sm in result.submains],
        "mainlines": [{"points": ml.points, "length_m": ml.length_m} for ml in mainlines],
    }


@router.post("/designs/{design_id}/recalculate")
def recalculate(design_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    return generate(design_id, db, business)


@router.get("/designs/{design_id}/print", response_class=HTMLResponse)
def print_design(design_id: int, db: Session = Depends(get_db), business: Business = Depends(get_active_business)):
    design = _get_owned_design(db, design_id, business)
    sf = db.get(SchemeFile, design.scheme_file_id)
    farmer = db.get(Farmer, sf.farmer_id) if sf else None
    parcel = db.get(LandParcel, sf.land_parcel_id) if sf and sf.land_parcel_id else None
    crop = db.get(Crop, sf.crop_id) if sf and sf.crop_id else None
    lines = db.query(DesignLine).filter(DesignLine.design_id == design_id).all()
    laterals = [ln for ln in lines if ln.line_type == "lateral"]
    submains = [ln for ln in lines if ln.line_type == "submain"]
    mainlines = [ln for ln in lines if ln.line_type.startswith("mainline")]

    all_points = [pt for ln in lines for pt in json.loads(ln.geometry_json)]
    if all_points:
        xs = [p[0] for p in all_points]
        ys = [p[1] for p in all_points]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        pad = max(max_x - min_x, max_y - min_y) * 0.06 + 1
        width = (max_x - min_x) + 2 * pad
        height = (max_y - min_y) + 2 * pad
        # The <g> below flips Y (scale(1,-1)) so the drawing reads top-to-north
        # like the printed schematic; the viewBox must be flipped to match,
        # i.e. its y-origin is -max_y, not min_y.
        view_box = f"{min_x - pad} {-max_y - pad} {width} {height}"
    else:
        view_box = "0 0 100 100"

    def polyline(points, color, dash="", width=0.6):
        pts = " ".join(f"{x},{y}" for x, y in points)
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        return f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="{width}"{dash_attr} />'

    lateral_svg = "".join(polyline(json.loads(ln.geometry_json), "#0a9f7c") for ln in laterals)
    submain_svg = "".join(polyline(json.loads(ln.geometry_json), "#14302c", dash="2,1.5") for ln in submains)
    mainline_svg = "".join(polyline(json.loads(ln.geometry_json), "#1d6fd6", width=1.1) for ln in mainlines)

    corners_note = ""
    if parcel:
        corners_note = "".join(
            f"<li>{c.corner}: {c.latitude:.6f}, {c.longitude:.6f}</li>" for c in parcel.corners
        )

    from app.services.print_templates import PRINT_CSS

    html = f"""<!doctype html><html><head><meta charset="utf-8">
<title>Design {design_id}</title><style>{PRINT_CSS}
.drawing {{ border: 1px solid #999; margin: 10px 0; }}
.legend span {{ display: inline-block; width: 14px; height: 3px; margin-right: 4px; vertical-align: middle; }}
</style></head><body>
<div class="no-print"><button class="btn" onclick="window.print()">Print</button></div>
<div class="auspicious">॥ अर्हम् ॥</div>
<h1>PUSHKAR IRRIGATION</h1>
<h2 style="text-align:center;font-size:14px;">DRIP LAYOUT DESIGN — {sf.file_number if sf else ''}</h2>
<table>
<tr><td><b>Farmer</b><br>{farmer.name if farmer else ''}</td>
<td><b>Village / Gat No.</b><br>{parcel.survey_gat_no if parcel else '-'}</td>
<td><b>Area (7/12)</b><br>{parcel.area_712_ha if parcel else '-'} ha</td>
<td><b>Crop</b><br>{crop.name_en if crop else '-'}</td>
<td><b>Scale</b><br>1 cm = {design.scale_cm_to_m:g} m</td></tr>
</table>
<svg class="drawing" viewBox="{view_box}" style="width:100%; height:420px; background:#fbfcfc;">
  <g transform="scale(1,-1)">
    {lateral_svg}
    {submain_svg}
    {mainline_svg}
  </g>
</svg>
<div class="legend" style="font-size:11px;">
  <span style="background:#0a9f7c;"></span> Lateral &nbsp;&nbsp;
  <span style="background:#14302c;"></span> Submain (dashed) &nbsp;&nbsp;
  {"<span style='background:#1d6fd6;'></span> Main line &nbsp;&nbsp;" if mainlines else ""}
</div>
<div style="font-size:11px; margin-top:8px;">
  <b>Field corners (as marked on the map):</b>
  <ul>{corners_note}</ul>
  <p>Total lateral length: {sum(l.length_m for l in laterals):.1f} m ·
     Laterals: {len(laterals)} · Submains: {len(submains)}
     {f"&middot; Main line: {sum(l.length_m for l in mainlines):.1f} m" if mainlines else ""}</p>
  <p style="color:#888;">North arrow, dimension callouts and a fixed print scale bar are drawn to the
  design's own local metric frame — see DESIGN_ENGINE.md for how this geometry is derived from the
  marked field corners.</p>
</div>
</body></html>"""
    return html
