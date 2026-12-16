from sqlalchemy import Boolean, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TimestampedBase


class Design(TimestampedBase):
    __tablename__ = "designs"

    scheme_file_id: Mapped[int] = mapped_column(ForeignKey("scheme_files.id"))
    # When set, /designs/{id}/generate builds the field polygon from this
    # selection's own corners instead of the full land parcel -- "never
    # calculate lateral quantities using the full parcel when only part of
    # it is selected" (LAND_PARCEL_DATABASE_AND_IMPLEMENTATION_PLAN.md).
    # Null means "use the whole parcel," today's existing behaviour,
    # unchanged for every design created before this field existed.
    design_selection_polygon_id: Mapped[int | None] = mapped_column(
        ForeignKey("design_selection_polygons.id"), nullable=True
    )
    orientation_mode: Mapped[str] = mapped_column(String, default="auto")
    orientation_angle_deg: Mapped[float] = mapped_column(Float, default=0.0)
    water_source_type: Mapped[str] = mapped_column(String, default="well")
    water_source_x_m: Mapped[float] = mapped_column(Float, default=0.0)
    water_source_y_m: Mapped[float] = mapped_column(Float, default=0.0)
    # water_source_x_m/y_m default to (0, 0), which is a real point in the
    # design's own local metric frame (not "unset") -- without a separate
    # flag, /generate couldn't tell "the operator placed the source right
    # at the origin" apart from "nobody has placed one yet," and would
    # either draw a bogus mainline to (0,0) for every design or never draw
    # one at all. This is the only source of truth for "has a water source
    # actually been placed."
    water_source_set: Mapped[bool] = mapped_column(Boolean, default=False)
    scale_cm_to_m: Mapped[float] = mapped_column(Float, default=10.0)
    submain_count: Mapped[int] = mapped_column(Integer, default=1)
    submain_direction: Mapped[str] = mapped_column(String, default="vertical")
    lateral_max_length_m: Mapped[float] = mapped_column(Float, default=60.0)
    status: Mapped[str] = mapped_column(String, default="draft")
    # Persisted from the last /generate call so printed papers (Annexure 6)
    # show exactly what the operator saw on screen, not a silent recompute.
    estimated_plants: Mapped[int | None] = mapped_column(Integer, nullable=True)
    estimated_drippers: Mapped[int | None] = mapped_column(Integer, nullable=True)

    scheme_file = relationship("SchemeFile", back_populates="design")
    zones = relationship("DesignZone", back_populates="design", cascade="all, delete-orphan")
    lines = relationship("DesignLine", back_populates="design", cascade="all, delete-orphan")
    components = relationship(
        "DesignComponent", back_populates="design", cascade="all, delete-orphan"
    )


class DesignZone(TimestampedBase):
    __tablename__ = "design_zones"

    design_id: Mapped[int] = mapped_column(ForeignKey("designs.id"))
    zone_no: Mapped[int] = mapped_column(Integer)
    lateral_count: Mapped[int] = mapped_column(Integer, default=0)
    lateral_length_m: Mapped[float] = mapped_column(Float, default=0.0)
    flow_lph: Mapped[float] = mapped_column(Float, default=0.0)
    valve_ref: Mapped[str | None] = mapped_column(String, nullable=True)

    design = relationship("Design", back_populates="zones")


class DesignLine(TimestampedBase):
    __tablename__ = "design_lines"

    design_id: Mapped[int] = mapped_column(ForeignKey("designs.id"))
    line_type: Mapped[str] = mapped_column(String)  # mainline1/mainline2/submain/lateral
    geometry_json: Mapped[str] = mapped_column(String)  # JSON list of {x_m,y_m}
    length_m: Mapped[float] = mapped_column(Float, default=0.0)
    size_spec: Mapped[str | None] = mapped_column(String, nullable=True)
    zone_id: Mapped[int | None] = mapped_column(ForeignKey("design_zones.id"), nullable=True)

    design = relationship("Design", back_populates="lines")


class DesignComponent(TimestampedBase):
    __tablename__ = "design_components"

    design_id: Mapped[int] = mapped_column(ForeignKey("designs.id"))
    component_type: Mapped[str] = mapped_column(String)  # valve/filter/grommet/takeoff
    x_m: Mapped[float] = mapped_column(Float, default=0.0)
    y_m: Mapped[float] = mapped_column(Float, default=0.0)
    spec: Mapped[str | None] = mapped_column(String, nullable=True)
    qty: Mapped[int] = mapped_column(Integer, default=1)

    design = relationship("Design", back_populates="components")
