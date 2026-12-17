from sqlalchemy import Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TenantBase, TimestampedBase


class SchemeFile(TenantBase):
    __tablename__ = "scheme_files"
    # See models/billing.py Quotation's own __table_args__ comment --
    # same fix: file_number unique per business, not globally.
    __table_args__ = (UniqueConstraint("business_id", "file_number", name="uq_scheme_files_business_number"),)

    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    land_parcel_id: Mapped[int | None] = mapped_column(ForeignKey("land_parcels.id"), nullable=True)
    scheme_id: Mapped[int] = mapped_column(ForeignKey("schemes.id"))
    file_number: Mapped[str] = mapped_column(String)
    financial_year: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="being_prepared")

    crop_id: Mapped[int | None] = mapped_column(ForeignKey("crops.id"), nullable=True)
    irrigation_area_ha: Mapped[float | None] = mapped_column(Float, nullable=True)
    row_spacing_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    plant_spacing_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    irrigation_set_type: Mapped[str | None] = mapped_column(String, nullable=True)
    # The lateral pipe diameter the farmer picked during quotation drafting
    # (e.g. "12mm"/"16mm") -- fixed onto the file once set and reused from
    # then on to auto-link/auto-filter the BOQ's Lateral-category product,
    # instead of asking the operator to pick it fresh on every BOQ edit.
    lateral_size: Mapped[str | None] = mapped_column(String, nullable=True)
    irrigation_source: Mapped[str | None] = mapped_column(String, nullable=True)
    power_source: Mapped[str | None] = mapped_column(String, nullable=True)
    soil_type: Mapped[str | None] = mapped_column(String, nullable=True)
    pump_capacity_hp: Mapped[float | None] = mapped_column(Float, nullable=True)
    manufacturing_company_id: Mapped[int | None] = mapped_column(
        ForeignKey("manufacturing_companies.id"), nullable=True
    )

    application_date: Mapped[str | None] = mapped_column(String, nullable=True)
    # MahaDBT/PMKSY's own application number (अर्ज क्रमांक) -- auto-filled
    # from the Application Receipt PDF when one is uploaded (see
    # app/services/application_receipt_parser.py), but also editable by
    # hand since not every shop will upload that exact document. POCRA
    # has no equivalent on its own receipt, so this is simply left blank
    # for a POCRA file.
    application_number: Mapped[str | None] = mapped_column(String, nullable=True)
    # The government portal's own tracking reference (MahaDBT's portal
    # acknowledgement id, distinct from application_number itself -- a
    # farmer chasing their application on the portal website needs this,
    # not the application number alone).
    portal_reference: Mapped[str | None] = mapped_column(String, nullable=True)
    presanction_number: Mapped[str | None] = mapped_column(String, nullable=True)
    presanction_date: Mapped[str | None] = mapped_column(String, nullable=True)
    # Which signed-in user actually recorded the pre-sanction -- real
    # per-user accountability now that logins are real (README "Possible
    # next features"), not just a shared account. Set once, at the moment
    # POST /scheme-files/{id}/presanction is called; never reassigned by
    # a later edit of the same filing.
    presanction_recorded_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    # MahaDBT-only stages (app/services/status_pipeline.py) -- POCRA's own
    # sequence never passes through these, so they stay null for POCRA
    # files.
    selection_date: Mapped[str | None] = mapped_column(String, nullable=True)
    documents_verified_date: Mapped[str | None] = mapped_column(String, nullable=True)
    # Shared by both schemes' sequences -- set automatically the moment a
    # Tax Invoice is actually created (quotations.py::convert_to_invoice),
    # with a manual fallback still available via the generic advance
    # endpoint for a file whose invoice predates this field.
    tax_invoice_issued_date: Mapped[str | None] = mapped_column(String, nullable=True)
    set_installed_date: Mapped[str | None] = mapped_column(String, nullable=True)
    subsidy_claimed_date: Mapped[str | None] = mapped_column(String, nullable=True)
    subsidy_received_date: Mapped[str | None] = mapped_column(String, nullable=True)
    # The actual rupee amount the shop filed the claim for / the farmer's
    # bank actually received from the government -- never the quotation's
    # own estimated Quotation.subsidy_paise, so a shop can see whether what
    # was quoted, claimed and received for this file actually line up.
    subsidy_claimed_amount_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    subsidy_received_amount_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bill_number: Mapped[str | None] = mapped_column(String, nullable=True)
    bill_date: Mapped[str | None] = mapped_column(String, nullable=True)
    completion_date: Mapped[str | None] = mapped_column(String, nullable=True)
    witness1_name: Mapped[str | None] = mapped_column(String, nullable=True)
    witness1_village: Mapped[str | None] = mapped_column(String, nullable=True)
    witness2_name: Mapped[str | None] = mapped_column(String, nullable=True)
    witness2_village: Mapped[str | None] = mapped_column(String, nullable=True)

    subsidy_rate_id: Mapped[int | None] = mapped_column(
        ForeignKey("scheme_subsidy_rates.id"), nullable=True
    )
    last_saved_at: Mapped[str | None] = mapped_column(String, nullable=True)

    joint_holders: Mapped[list["JointHolder"]] = relationship(
        back_populates="scheme_file", cascade="all, delete-orphan"
    )
    design = relationship(
        "Design", back_populates="scheme_file", cascade="all, delete-orphan", uselist=False
    )
    boq_items = relationship(
        "BoqItem", back_populates="scheme_file", cascade="all, delete-orphan"
    )
    presanction_recorded_by = relationship("User", foreign_keys=[presanction_recorded_by_user_id])


class JointHolder(TimestampedBase):
    __tablename__ = "joint_holders"

    scheme_file_id: Mapped[int] = mapped_column(ForeignKey("scheme_files.id"))
    name: Mapped[str] = mapped_column(String)
    share_note: Mapped[str | None] = mapped_column(String, nullable=True)
    # pending | consented | declined -- whether this other account holder
    # has actually signed the Appendix-19 consent letter (papers.py's
    # render_pmksy_joint_holder_consent) yet. Tracked per holder since a
    # gat number can have several, and they don't all consent at once.
    consent_status: Mapped[str] = mapped_column(String, default="pending")

    scheme_file: Mapped[SchemeFile] = relationship(back_populates="joint_holders")
