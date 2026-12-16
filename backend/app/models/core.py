from sqlalchemy import Boolean, Float, ForeignKey, Integer, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TenantBase, TimestampedBase


class Settings(TenantBase):
    __tablename__ = "settings"

    shop_name: Mapped[str] = mapped_column(String, default="Pushkar Irrigation")
    mobile: Mapped[str | None] = mapped_column(String, nullable=True)
    address: Mapped[str | None] = mapped_column(String, nullable=True)
    gstin: Mapped[str | None] = mapped_column(String, nullable=True)
    email: Mapped[str | None] = mapped_column(String, nullable=True)
    # The shop owner's own name, printed on the Company Profile screen and
    # wherever a document's header wants it -- separate from
    # Business.owner_name (set once at business registration, see
    # models/business.py's own docstring on why operational/document
    # fields live here instead of there, not on Business).
    proprietor_name: Mapped[str | None] = mapped_column(String, nullable=True)
    # logo_path now holds just the original filename (display only, e.g.
    # "shop_logo.png") -- the actual bytes live in logo_data. Stored in
    # the database rather than as a file on disk so the logo survives the
    # cloud deployment's ephemeral filesystem (every restart/redeploy
    # wipes anything saved outside the database -- see README/
    # desktop_app.py's own DATA_DIR comment for the equivalent concern on
    # the desktop build, which this sidesteps entirely by never touching
    # disk for uploads at all, cloud or desktop).
    logo_path: Mapped[str | None] = mapped_column(String, nullable=True)
    logo_data: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    logo_content_type: Mapped[str | None] = mapped_column(String, nullable=True)
    default_cgst_pct: Mapped[float] = mapped_column(Float, default=6.0)
    default_sgst_pct: Mapped[float] = mapped_column(Float, default=6.0)
    fy_start_month: Mapped[int] = mapped_column(Integer, default=4)
    # Tax Invoice's own prefix -- e.g. "PSH" -> "PSH/2026-27/0001" (see
    # app/services/numbering.py). Quotation and Delivery Challan each
    # have their own prefix below rather than sharing this one: a dealer
    # printing a Quotation badge reading "PSH/..." when PSH is really the
    # invoice series reads as a typo, not a design choice, to a farmer
    # comparing the two papers side by side.
    invoice_prefix: Mapped[str] = mapped_column(String, default="PSH")
    quotation_prefix: Mapped[str] = mapped_column(String, default="QUO")
    # Matches the fixed "DC" this used to be hardcoded as (see
    # next_delivery_challan_number's own history) -- an existing shop's
    # already-printed challan numbers keep looking the same after this
    # became configurable, not just a default dreamed up for new ones.
    delivery_challan_prefix: Mapped[str] = mapped_column(String, default="DC")
    # Walk-in cash-and-carry bills for miscellaneous products -- its own
    # series, same reasoning as the other three (never shares a prefix
    # with Quotation/Invoice/Delivery Challan).
    cash_sale_prefix: Mapped[str] = mapped_column(String, default="CASH")
    ui_language: Mapped[str] = mapped_column(String, default="mr")
    # Bill Format -- what prints at the foot of every Tax Invoice (the
    # reference app's own Bill Format screen), separate from
    # QuotationSettings.terms_text, which only applies to quotations.
    bill_terms: Mapped[str | None] = mapped_column(String, nullable=True)
    show_bank_details: Mapped[bool] = mapped_column(Boolean, default=False)
    bank_name: Mapped[str | None] = mapped_column(String, nullable=True)
    bank_account_number: Mapped[str | None] = mapped_column(String, nullable=True)
    bank_ifsc: Mapped[str | None] = mapped_column(String, nullable=True)
    # Off by default -- a Delivery Challan is refused rather than letting
    # stock go negative, unless an owner explicitly turns this on.
    allow_negative_stock: Mapped[bool] = mapped_column(Boolean, default=False)
    # Optional "fetch field corners from survey number" shortcut
    # (app/services/survey_lookup.py) -- null/empty provider means the
    # feature is off and every scheme file falls back to the existing
    # manual map-tapping flow, unaffected. Never required.
    survey_lookup_provider: Mapped[str | None] = mapped_column(String, nullable=True)
    survey_lookup_api_key: Mapped[str | None] = mapped_column(String, nullable=True)
    # Printed on every Quotation/Tax Invoice header when set (omitted
    # otherwise, same as gstin/logo above) -- a shop's own HSN code for
    # drip irrigation equipment and its own "Subject to ... jurisdiction"
    # line are fixed per shop, never per document, so they live here
    # rather than being re-entered on every quotation.
    hsn_code: Mapped[str | None] = mapped_column(String, nullable=True)
    jurisdiction: Mapped[str | None] = mapped_column(String, nullable=True)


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


class ManufacturerMasterEntry(TimestampedBase):
    """The shared, cross-business manufacturer reference list (brief
    §5.3) -- global like District/Taluka/Village, never TenantBase: one
    business authorising a manufacturer must never create or alter a row
    another business can see, and nobody invented GST/CML/district data
    for any of these on import (app/seed.py's own `_seed_manufacturer_master`
    docstring has the full provenance) -- `review_status`/`active_status`
    stay exactly "Ready for review"/"Pending verification" until a human
    verifies a given manufacturer, which this app has no workflow for yet
    and does not fake."""

    __tablename__ = "manufacturer_master_entries"

    source_sr_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    name: Mapped[str] = mapped_column(String)
    address: Mapped[str | None] = mapped_column(String, nullable=True)
    contact_person: Mapped[str | None] = mapped_column(String, nullable=True)
    mobile: Mapped[str | None] = mapped_column(String, nullable=True)
    email: Mapped[str | None] = mapped_column(String, nullable=True)
    pan: Mapped[str | None] = mapped_column(String, nullable=True)
    pin_code_candidates: Mapped[str | None] = mapped_column(String, nullable=True)
    review_status: Mapped[str] = mapped_column(String, default="Ready for review")
    active_status: Mapped[str] = mapped_column(String, default="Pending verification")


class ManufacturerRequest(TimestampedBase):
    """A business asking for a manufacturer that isn't in
    ManufacturerMasterEntry yet (app/routers/manufacturer_requests.py).
    Global, not TenantBase, for the same reason the master itself is
    global -- the review queue is a cross-business concern (a
    super-admin reviews every business's requests in one place), even
    though each individual request remembers which business asked.

    Deliberately the ONLY way a brand-new manufacturer enters the
    master list from a shop's own use of the app -- a shop account can
    never insert directly into ManufacturerMasterEntry, only request
    and wait for review (brief: "these requests must go through Super
    Admin approval"). Approving one creates (or reuses, matched by
    name) a ManufacturerMasterEntry row and links it here via
    master_entry_id; approval alone does NOT authorise it for the
    requesting business -- that's still a separate, explicit step
    (app/routers/manufacturer_master.py), same as picking any other
    already-existing master entry."""

    __tablename__ = "manufacturer_requests"

    name: Mapped[str] = mapped_column(String)
    address: Mapped[str | None] = mapped_column(String, nullable=True)
    contact_person: Mapped[str | None] = mapped_column(String, nullable=True)
    mobile: Mapped[str | None] = mapped_column(String, nullable=True)
    email: Mapped[str | None] = mapped_column(String, nullable=True)
    requested_by_business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"))
    requested_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String, default="pending")  # pending | approved | rejected
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[str | None] = mapped_column(String, nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(String, nullable=True)
    master_entry_id: Mapped[int | None] = mapped_column(ForeignKey("manufacturer_master_entries.id"), nullable=True)


class AuthorizedSchemeDistrict(TenantBase):
    """A business's own authorised-district list for government scheme
    filing (brief §5.4), keyed to its current GST registration (checked
    against Settings.gstin at write time, not stored redundantly here).
    Capped at 2 per business in the router, never here, so the cap stays
    one place to read and change."""

    __tablename__ = "authorized_scheme_districts"

    district_id: Mapped[int] = mapped_column(ForeignKey("districts.id"))
    authorized_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)


class ManufacturingCompany(TenantBase):
    __tablename__ = "manufacturing_companies"

    name: Mapped[str] = mapped_column(String)
    # Set only when this company was created by authorising an entry from
    # the shared manufacturer master (brief §5.3) rather than typed in
    # freehand -- null for every row that predates this feature or was
    # entered before the business had a GSTIN, which is deliberately left
    # alone rather than retrofitted (a past purchase/scheme file's own
    # manufacturing_company_id reference never changes either way).
    manufacturer_master_id: Mapped[int | None] = mapped_column(
        ForeignKey("manufacturer_master_entries.id"), nullable=True
    )
    technical_representative_name: Mapped[str | None] = mapped_column(String, nullable=True)
    layout_prepared_by: Mapped[str | None] = mapped_column(String, nullable=True)
    mobile: Mapped[str | None] = mapped_column(String, nullable=True)
    cml_pipe: Mapped[str | None] = mapped_column(String, nullable=True)
    # A pipe's own submain run is sometimes certified separately from the
    # main line by the company -- kept distinct from cml_pipe (which
    # covers the main line) rather than folded into it, matching the
    # reference recording's own Scheme Settings screen.
    cml_sub_main_line: Mapped[str | None] = mapped_column(String, nullable=True)
    cml_lateral: Mapped[str | None] = mapped_column(String, nullable=True)
    cml_filter: Mapped[str | None] = mapped_column(String, nullable=True)
    cml_sand_filter: Mapped[str | None] = mapped_column(String, nullable=True)
    gstin: Mapped[str | None] = mapped_column(String, nullable=True)
    address: Mapped[str | None] = mapped_column(String, nullable=True)


class QuotationSettings(TenantBase):
    """Singleton, same pattern as `Settings` -- what a brand-new
    quotation opens with, and the terms text printed at the foot of
    every one, editable in one place instead of retyped on each
    quotation (matching the reference recording's own "Quotation
    Settings" screen)."""

    __tablename__ = "quotation_settings"

    terms_text: Mapped[str | None] = mapped_column(String, nullable=True)
    default_crop_id: Mapped[int | None] = mapped_column(ForeignKey("crops.id"), nullable=True)
    default_spacing_label: Mapped[str | None] = mapped_column(String, nullable=True)
    default_irrigation_set_type: Mapped[str | None] = mapped_column(String, nullable=True)
    default_cgst_pct: Mapped[float] = mapped_column(Float, default=2.5)
    default_sgst_pct: Mapped[float] = mapped_column(Float, default=2.5)
    default_file_expense_paise: Mapped[int] = mapped_column(Integer, default=0)


class GovtRecordLink(TimestampedBase):
    __tablename__ = "govt_record_links"

    label_mr: Mapped[str] = mapped_column(String)
    label_en: Mapped[str] = mapped_column(String)
    url: Mapped[str] = mapped_column(String)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
