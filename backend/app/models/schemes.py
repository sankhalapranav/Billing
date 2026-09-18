from sqlalchemy import Boolean, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TimestampedBase


class Scheme(TimestampedBase):
    __tablename__ = "schemes"

    code: Mapped[str] = mapped_column(String, unique=True)
    name_mr: Mapped[str] = mapped_column(String)
    name_en: Mapped[str] = mapped_column(String)
    description_mr: Mapped[str | None] = mapped_column(String, nullable=True)
    description_en: Mapped[str | None] = mapped_column(String, nullable=True)
    authority_note: Mapped[str | None] = mapped_column(String, nullable=True)
    reference_url: Mapped[str | None] = mapped_column(String, nullable=True)
    is_built: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    subsidy_rates: Mapped[list["SchemeSubsidyRate"]] = relationship(
        back_populates="scheme", order_by="SchemeSubsidyRate.effective_from.desc()"
    )


class SchemeSubsidyRate(TimestampedBase):
    __tablename__ = "scheme_subsidy_rates"

    scheme_id: Mapped[int] = mapped_column(ForeignKey("schemes.id"))
    revision_label: Mapped[str] = mapped_column(String)
    sc_st_pct: Mapped[float] = mapped_column(Float, default=90.0)
    small_farmer_pct: Mapped[float] = mapped_column(Float, default=80.0)
    other_pct: Mapped[float] = mapped_column(Float, default=75.0)
    small_farmer_threshold_ha: Mapped[float] = mapped_column(Float, default=2.0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    effective_from: Mapped[str] = mapped_column(String)

    scheme: Mapped[Scheme] = relationship(back_populates="subsidy_rates")


class SchemeSettings(TimestampedBase):
    __tablename__ = "scheme_settings"

    scheme_id: Mapped[int] = mapped_column(ForeignKey("schemes.id"), unique=True)
    hsn_no: Mapped[str | None] = mapped_column(String, nullable=True)
    financial_year: Mapped[str | None] = mapped_column(String, nullable=True)
    jurisdiction_town: Mapped[str | None] = mapped_column(String, nullable=True)
    cgst_pct: Mapped[float] = mapped_column(Float, default=2.5)
    sgst_pct: Mapped[float] = mapped_column(Float, default=2.5)
