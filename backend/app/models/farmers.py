from sqlalchemy import Boolean, Float, ForeignKey, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TimestampedBase


class Farmer(TimestampedBase):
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


class LandParcel(TimestampedBase):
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

    farmer: Mapped[Farmer] = relationship(back_populates="land_parcels")
    corners: Mapped[list["LandParcelCorner"]] = relationship(
        back_populates="land_parcel", cascade="all, delete-orphan", order_by="LandParcelCorner.sequence"
    )


class LandParcelCorner(TimestampedBase):
    __tablename__ = "land_parcel_corners"

    land_parcel_id: Mapped[int] = mapped_column(ForeignKey("land_parcels.id"))
    corner: Mapped[str] = mapped_column(String)  # NW / NE / SW / SE / vertex-N
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    sequence: Mapped[int] = mapped_column(default=0)

    land_parcel: Mapped[LandParcel] = relationship(back_populates="corners")


class FarmerDocument(TimestampedBase):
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
