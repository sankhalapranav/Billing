from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TenantBase, TimestampedBase


class Farmer(TenantBase):
    __tablename__ = "farmers"

    name: Mapped[str] = mapped_column(String)
    mobile: Mapped[str | None] = mapped_column(String, nullable=True)
    alt_mobile: Mapped[str | None] = mapped_column(String, nullable=True)
    aadhaar_number: Mapped[str | None] = mapped_column(String, nullable=True)
    farmer_identity_number: Mapped[str | None] = mapped_column(String, nullable=True)
    category: Mapped[str] = mapped_column(String, default="General")
    address: Mapped[str | None] = mapped_column(String, nullable=True)
    district_id: Mapped[int | None] = mapped_column(ForeignKey("districts.id"), nullable=True)
    taluka_id: Mapped[int | None] = mapped_column(ForeignKey("talukas.id"), nullable=True)
    village_id: Mapped[int | None] = mapped_column(ForeignKey("villages.id"), nullable=True)

    land_parcels: Mapped[list["LandParcel"]] = relationship(back_populates="farmer")
    documents: Mapped[list["FarmerDocument"]] = relationship(back_populates="farmer")


class LandParcel(TenantBase):
    __tablename__ = "land_parcels"

    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    district_id: Mapped[int | None] = mapped_column(ForeignKey("districts.id"), nullable=True)
    taluka_id: Mapped[int | None] = mapped_column(ForeignKey("talukas.id"), nullable=True)
    village_id: Mapped[int | None] = mapped_column(ForeignKey("villages.id"), nullable=True)
    survey_gat_no: Mapped[str | None] = mapped_column(String, nullable=True)
    subdivision: Mapped[str | None] = mapped_column(String, nullable=True)
    area_712_ha: Mapped[float | None] = mapped_column(Float, nullable=True)
    area_map_ha: Mapped[float | None] = mapped_column(Float, nullable=True)
    joint_holding: Mapped[bool] = mapped_column(Boolean, default=False)
    # seven_twelve_pdf_path now holds just the original filename (display
    # only) -- the bytes live in seven_twelve_pdf_data, stored in the
    # database rather than on disk so it survives the cloud deployment's
    # ephemeral filesystem (same reasoning as Settings.logo_data).
    seven_twelve_pdf_path: Mapped[str | None] = mapped_column(String, nullable=True)
    seven_twelve_pdf_data: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    seven_twelve_pdf_content_type: Mapped[str | None] = mapped_column(String, nullable=True)

    # Boundary provenance -- added so a parcel's corners carry where they
    # actually came from (never defaulted to "official"/"verified": every
    # write must set these explicitly, per LAND_PARCEL_FEASIBILITY_AND_API_REPORT.md's
    # finding that no verified official API exists to source these from yet).
    # "official_cadastral" | "digitised_cadastral_map" | "imported_document" |
    # "gps_survey" | "manual_satellite" | "legiscore_lookup" | "synthetic_demo"
    boundary_source: Mapped[str | None] = mapped_column(String, nullable=True)
    # "verified_official" | "unverified_import" | "unverified_lookup" | "unverified_demo_data"
    boundary_verification_status: Mapped[str | None] = mapped_column(String, nullable=True)
    boundary_retrieved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    boundary_provider_name: Mapped[str | None] = mapped_column(String, nullable=True)
    # Protects a fetched/surveyed boundary from being overwritten by an
    # accidental re-tap on the map -- set_corners refuses to run while this
    # is true (land_parcels.py), until explicitly unlocked.
    original_boundary_locked: Mapped[bool] = mapped_column(Boolean, default=False)

    farmer: Mapped[Farmer] = relationship(back_populates="land_parcels")
    corners: Mapped[list["LandParcelCorner"]] = relationship(
        back_populates="land_parcel", cascade="all, delete-orphan", order_by="LandParcelCorner.sequence"
    )
    selections: Mapped[list["DesignSelectionPolygon"]] = relationship(
        back_populates="land_parcel", cascade="all, delete-orphan"
    )


class LandParcelCorner(TimestampedBase):
    __tablename__ = "land_parcel_corners"

    land_parcel_id: Mapped[int] = mapped_column(ForeignKey("land_parcels.id"))
    corner: Mapped[str] = mapped_column(String)  # NW / NE / SW / SE / vertex-N
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    sequence: Mapped[int] = mapped_column(default=0)

    land_parcel: Mapped[LandParcel] = relationship(back_populates="corners")


class DesignSelectionPolygon(TimestampedBase):
    """A named, partial-area polygon selected inside a LandParcel's own
    boundary -- "design for 0.81 ha of my 1.00 ha parcel." A plain child
    table (no business_id of its own), same pattern as Design/DesignLine/
    DesignComponent (see designs.py's own docstring): ownership is always
    checked transitively through land_parcel.business_id, never stored
    twice. See LAND_PARCEL_DATABASE_AND_IMPLEMENTATION_PLAN.md.

    selected_area_ha is always computed from the actual corners at write
    time (app/services/parcel_selection.py) -- never accepted as a typed
    request field that could disagree with the submitted geometry.
    """

    __tablename__ = "design_selection_polygons"

    land_parcel_id: Mapped[int] = mapped_column(ForeignKey("land_parcels.id"))
    name: Mapped[str] = mapped_column(String)
    selected_area_ha: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String, default="draft")  # draft | approved | archived
    # True only when overlap with another selection on the same parcel was
    # explicitly authorised at creation time -- never defaults to allowed.
    overlap_authorized: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)

    land_parcel: Mapped[LandParcel] = relationship(back_populates="selections")
    corners: Mapped[list["DesignSelectionPolygonCorner"]] = relationship(
        back_populates="selection",
        cascade="all, delete-orphan",
        order_by="DesignSelectionPolygonCorner.sequence",
    )


class DesignSelectionPolygonCorner(TimestampedBase):
    __tablename__ = "design_selection_polygon_corners"

    design_selection_polygon_id: Mapped[int] = mapped_column(ForeignKey("design_selection_polygons.id"))
    sequence: Mapped[int] = mapped_column(default=0)
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)

    selection: Mapped[DesignSelectionPolygon] = relationship(back_populates="corners")


class FarmerDocument(TenantBase):
    __tablename__ = "farmer_documents"

    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    # A farmer can file more than one scheme application over the years;
    # set for a document (e.g. the pre-sanction letter) that belongs to
    # one specific filing rather than the farmer in general.
    scheme_file_id: Mapped[int | None] = mapped_column(ForeignKey("scheme_files.id"), nullable=True)
    doc_type: Mapped[str] = mapped_column(String)
    # file_path now holds just the original filename (display only) --
    # the bytes live in file_data, stored in the database rather than on
    # disk so an uploaded document survives the cloud deployment's
    # ephemeral filesystem (same reasoning as Settings.logo_data).
    file_path: Mapped[str] = mapped_column(String)
    file_data: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    content_type: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String, default="uploaded")
    # Distinguishes "the farmer handed this in" from "the agriculture
    # officer / shop actually checked it" -- pending/verified/rejected.
    # A document stays "uploaded" (status above) the moment a file lands;
    # this is the separate human sign-off on it.
    verification_status: Mapped[str] = mapped_column(String, default="pending")
    verification_date: Mapped[str | None] = mapped_column(String, nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(String, nullable=True)
    verified_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)

    farmer: Mapped[Farmer] = relationship(back_populates="documents")
    verified_by = relationship("User", foreign_keys=[verified_by_user_id])
