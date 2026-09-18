from sqlalchemy import Boolean, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TimestampedBase


class Settings(TimestampedBase):
    __tablename__ = "settings"

    shop_name: Mapped[str] = mapped_column(String, default="Pushkar Irrigation")
    mobile: Mapped[str | None] = mapped_column(String, nullable=True)
    address: Mapped[str | None] = mapped_column(String, nullable=True)
    gstin: Mapped[str | None] = mapped_column(String, nullable=True)
    logo_path: Mapped[str | None] = mapped_column(String, nullable=True)
    default_cgst_pct: Mapped[float] = mapped_column(Float, default=6.0)
    default_sgst_pct: Mapped[float] = mapped_column(Float, default=6.0)
    fy_start_month: Mapped[int] = mapped_column(Integer, default=4)
    invoice_prefix: Mapped[str] = mapped_column(String, default="PSH")
    ui_language: Mapped[str] = mapped_column(String, default="mr")


class District(TimestampedBase):
    __tablename__ = "districts"

    name_mr: Mapped[str] = mapped_column(String)
    name_en: Mapped[str] = mapped_column(String)
    lgd_code: Mapped[str | None] = mapped_column(String, nullable=True)
    state: Mapped[str] = mapped_column(String, default="Maharashtra")

    talukas: Mapped[list["Taluka"]] = relationship(back_populates="district")


class Taluka(TimestampedBase):
    __tablename__ = "talukas"

    district_id: Mapped[int] = mapped_column(ForeignKey("districts.id"))
    name_mr: Mapped[str] = mapped_column(String)
    name_en: Mapped[str] = mapped_column(String)
    lgd_code: Mapped[str | None] = mapped_column(String, nullable=True)

    district: Mapped[District] = relationship(back_populates="talukas")
    villages: Mapped[list["Village"]] = relationship(back_populates="taluka")


class Village(TimestampedBase):
    __tablename__ = "villages"

    taluka_id: Mapped[int] = mapped_column(ForeignKey("talukas.id"))
    name_mr: Mapped[str] = mapped_column(String)
    name_en: Mapped[str] = mapped_column(String)
    lgd_code: Mapped[str | None] = mapped_column(String, nullable=True)
    bhunakasha_code: Mapped[str | None] = mapped_column(String, nullable=True)

    taluka: Mapped[Taluka] = relationship(back_populates="villages")


class Crop(TimestampedBase):
    __tablename__ = "crops"

    name_mr: Mapped[str] = mapped_column(String)
    name_en: Mapped[str] = mapped_column(String)
    default_row_spacing_m: Mapped[float] = mapped_column(Float, default=1.2)
    default_plant_spacing_m: Mapped[float] = mapped_column(Float, default=0.6)


class ManufacturingCompany(TimestampedBase):
    __tablename__ = "manufacturing_companies"

    name: Mapped[str] = mapped_column(String)
    technical_representative_name: Mapped[str | None] = mapped_column(String, nullable=True)
    cml_pipe: Mapped[str | None] = mapped_column(String, nullable=True)
    cml_lateral: Mapped[str | None] = mapped_column(String, nullable=True)
    cml_filter: Mapped[str | None] = mapped_column(String, nullable=True)
    gstin: Mapped[str | None] = mapped_column(String, nullable=True)
    address: Mapped[str | None] = mapped_column(String, nullable=True)


class GovtRecordLink(TimestampedBase):
    __tablename__ = "govt_record_links"

    label_mr: Mapped[str] = mapped_column(String)
    label_en: Mapped[str] = mapped_column(String)
    url: Mapped[str] = mapped_column(String)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
