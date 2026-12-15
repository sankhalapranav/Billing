from sqlalchemy import Boolean, Float, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TenantBase, TimestampedBase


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


class SchemeSettings(TenantBase):
    """Was a true singleton per scheme (scheme_id alone unique=True) --
    now one row per (business, scheme) instead, so two businesses never
    collide over the same scheme's settings. The old single-column
    unique index this table may already carry, from before this change,
    is dropped by app/services/tenancy.py's migration step the first
    time it finds it -- it isn't valid once a second business exists."""

    __tablename__ = "scheme_settings"
    __table_args__ = (UniqueConstraint("business_id", "scheme_id", name="uq_scheme_settings_business_scheme"),)

    scheme_id: Mapped[int] = mapped_column(ForeignKey("schemes.id"))
    hsn_no: Mapped[str | None] = mapped_column(String, nullable=True)
    financial_year: Mapped[str | None] = mapped_column(String, nullable=True)
    jurisdiction_town: Mapped[str | None] = mapped_column(String, nullable=True)
    cgst_pct: Mapped[float] = mapped_column(Float, default=2.5)
    sgst_pct: Mapped[float] = mapped_column(Float, default=2.5)
