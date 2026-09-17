import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Design, DesignLine, LandParcel, SchemeFile
from app.schemas import DesignIn, DesignOut
from app.services import geometry
from app.services.design_engine import generate_design

router = APIRouter(prefix="/api", tags=["designs"])


@router.post("/scheme-files/{file_id}/design", response_model=DesignOut)
def create_or_replace_design(file_id: int, payload: DesignIn, db: Session = Depends(get_db)):
    sf = db.get(SchemeFile, file_id)
    if not sf:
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
def generate(design_id: int, db: Session = Depends(get_db)):
    design = db.get(Design, design_id)
    if not design:
        raise HTTPException(404, "Design not found")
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
    design.orientation_angle_deg = result.orientation_angle_deg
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
        "orientation_angle_deg": result.orientation_angle_deg,
        "laterals": [{"points": lt.points, "length_m": lt.length_m} for lt in result.laterals],
        "submains": [{"points": sm.points, "length_m": sm.length_m} for sm in result.submains],
    }


@router.post("/designs/{design_id}/recalculate")
def recalculate(design_id: int, db: Session = Depends(get_db)):
    return generate(design_id, db)
