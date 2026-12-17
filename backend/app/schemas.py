"""Pydantic request/response models. Kept in one module for this build's
pace; grouped by resource with comments matching API_SPEC.md."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from pydantic import BaseModel, ConfigDict, model_validator


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- Locations ----
class DistrictOut(ORMModel):
    id: int
    name_mr: str
    name_en: str


class TalukaOut(ORMModel):
    id: int
    district_id: int
    name_mr: str
    name_en: str


class VillageOut(ORMModel):
    id: int
    taluka_id: int
    name_mr: str
    name_en: str


class ManufacturerMasterEntryOut(ORMModel):
    id: int
    source_sr_no: int | None
    name: str
    address: str | None
    contact_person: str | None
    mobile: str | None
    email: str | None
    pan: str | None
    pin_code_candidates: str | None
    review_status: str
    active_status: str


class AuthorizeManufacturerIn(BaseModel):
    manufacturer_master_id: int


class AuthorizedDistrictIn(BaseModel):
    district_id: int


class AuthorizedDistrictOut(ORMModel):
    id: int
    district_id: int
    district_name_en: str
    district_name_mr: str


class ManufacturerRequestIn(BaseModel):
    name: str
    address: str | None = None
    contact_person: str | None = None
    mobile: str | None = None
    email: str | None = None


class ManufacturerRequestOut(ORMModel):
    id: int
    name: str
    address: str | None
    contact_person: str | None
    mobile: str | None
    email: str | None
    requested_by_business_id: int
    requesting_business_name: str | None = None
    status: str
    reviewed_at: str | None
    rejection_reason: str | None
    master_entry_id: int | None


class ManufacturerRequestRejectIn(BaseModel):
    reason: str


# The seeded location master only covers a starter subset (see
# app/seed.py's own docstring) -- a real shop will constantly hit
# districts/talukas/villages that aren't in it, so filing a farmer can't
# be blocked on that. These let a signed-in user add the one missing row
# they actually need, right from the filing wizard; get-or-create by name
# so re-adding the same one twice (e.g. two operators, same village) never
# creates a duplicate.
class DistrictCreateIn(BaseModel):
    name_en: str
    name_mr: str


class TalukaCreateIn(BaseModel):
    district_id: int
    name_en: str
    name_mr: str


class VillageCreateIn(BaseModel):
    taluka_id: int
    name_en: str
    name_mr: str


# ---- Farmers ----
class FarmerIn(BaseModel):
    name: str
    mobile: str | None = None
    alt_mobile: str | None = None
    aadhaar_number: str | None = None
    farmer_identity_number: str | None = None
    category: str = "General"
    address: str | None = None
    district_id: int | None = None
    taluka_id: int | None = None
    village_id: int | None = None


class FarmerOut(FarmerIn, ORMModel):
    id: int
    # The offline outbox's own conflict check sends this straight back as
    # expected_updated_at on its next PUT -- see app/services/conflict.py.
    updated_at: datetime


# ---- Land parcel ----
class CornerIn(BaseModel):
    corner: str
    latitude: float
    longitude: float
    sequence: int = 0


class CornerOut(CornerIn, ORMModel):
    id: int


class LandParcelIn(BaseModel):
    farmer_id: int
    district_id: int | None = None
    taluka_id: int | None = None
    village_id: int | None = None
    survey_gat_no: str | None = None
    subdivision: str | None = None
    area_712_ha: float | None = None
    joint_holding: bool = False


class LandParcelOut(ORMModel):
    id: int
    farmer_id: int
    district_id: int | None
    taluka_id: int | None
    village_id: int | None
    survey_gat_no: str | None
    subdivision: str | None
    area_712_ha: float | None
    area_map_ha: float | None
    joint_holding: bool
    seven_twelve_pdf_path: str | None
    boundary_source: str | None = None
    boundary_verification_status: str | None = None
    boundary_retrieved_at: datetime | None = None
    boundary_provider_name: str | None = None
    original_boundary_locked: bool = False
    corners: list[CornerOut] = []
    # Transient, non-blocking plausibility warnings from the most recent
    # save (coordinate-swap suspicion, outside-Maharashtra, implausible
    # size/displacement) -- see boundary_validation.py. Never persisted;
    # empty whenever this parcel is simply fetched rather than just saved.
    boundary_warnings: list[str] = []
    # Sent back as expected_updated_at on the next save -- app/services/conflict.py.
    updated_at: datetime


class SetCornersIn(BaseModel):
    corners: list[CornerIn]
    # Caller must say where these corners came from -- never defaults to
    # "official"/"verified" (see LandParcel.boundary_source's own comment).
    boundary_source: str | None = None
    boundary_verification_status: str | None = None
    boundary_provider_name: str | None = None
    # Set only after the operator has explicitly acknowledged a material
    # area mismatch against area_712_ha -- see boundary_validation.py and
    # land_parcels.py::set_corners. Never set by this app itself.
    confirm_area_mismatch: bool = False


class SelectionVertexIn(BaseModel):
    """A selection polygon's own vertex -- unlike CornerIn, not labeled
    NW/NE/SE/SW, since a selection can be an arbitrary N-sided polygon,
    not a fixed 4-corner rectangle."""

    latitude: float
    longitude: float
    sequence: int = 0


class SelectionVertexOut(SelectionVertexIn, ORMModel):
    id: int


class DesignSelectionPolygonIn(BaseModel):
    name: str
    corners: list[SelectionVertexIn]
    allow_overlap: bool = False


class DesignSelectionPolygonOut(ORMModel):
    id: int
    land_parcel_id: int
    name: str
    selected_area_ha: float
    status: str
    overlap_authorized: bool
    created_by_user_id: int | None
    corners: list[SelectionVertexOut] = []
    updated_at: datetime


class GovtRecordLinkOut(ORMModel):
    id: int
    label_mr: str
    label_en: str
    url: str
    sort_order: int


# ---- Scheme files ----
class SchemeFileIn(BaseModel):
    farmer_id: int
    land_parcel_id: int | None = None
    scheme_id: int
    crop_id: int | None = None
    irrigation_area_ha: float | None = None
    row_spacing_m: float | None = None
    plant_spacing_m: float | None = None
    irrigation_set_type: str | None = None
    lateral_size: str | None = None
    irrigation_source: str | None = None
    power_source: str | None = None
    soil_type: str | None = None
    pump_capacity_hp: float | None = None
    manufacturing_company_id: int | None = None
    application_date: str | None = None
    application_number: str | None = None
    portal_reference: str | None = None
    presanction_number: str | None = None
    presanction_date: str | None = None
    bill_number: str | None = None
    bill_date: str | None = None
    completion_date: str | None = None
    witness1_name: str | None = None
    witness1_village: str | None = None
    witness2_name: str | None = None
    witness2_village: str | None = None


# ---- Joint holders (sahdharak) on a shared gat number ----
class JointHolderIn(BaseModel):
    name: str
    share_note: str | None = None
    # pending | consented | declined
    consent_status: str = "pending"


class JointHolderOut(JointHolderIn, ORMModel):
    id: int
    scheme_file_id: int


PRESANCTION_VALIDITY_DAYS = 30


# ---- Required documents / document checklist ----
class RequiredDocumentTypeIn(BaseModel):
    scheme_id: int | None = None
    doc_type: str
    label: str
    gates_delivery: bool = True
    sort_order: int = 0


class RequiredDocumentTypeOut(RequiredDocumentTypeIn, ORMModel):
    id: int


class DocumentChecklistItemOut(ORMModel):
    doc_type: str
    label: str
    gates_delivery: bool
    uploaded: bool
    verification_status: str | None = None
    verification_date: str | None = None
    rejection_reason: str | None = None
    document_id: int | None = None


class FilingStatusSummaryOut(BaseModel):
    """7 independent status dimensions + a financial summary for one
    filing -- see app/services/filing_summary.py for how each is derived.
    filing_status is the same value as SchemeFileOut.status; it's
    repeated here so this one response is a complete at-a-glance view."""

    quotation_status: str
    filing_status: str
    filing_status_label: str
    documents_status: str
    delivery_status: str
    invoice_status: str
    payment_status: str
    subsidy_status: str

    quotation_amount_paise: int | None = None
    tax_invoice_amount_paise: int | None = None
    farmer_payment_received_paise: int | None = None
    farmer_balance_paise: int | None = None
    expected_subsidy_paise: int | None = None
    subsidy_claimed_paise: int | None = None
    subsidy_received_paise: int | None = None
    subsidy_pending_paise: int | None = None


class StatusPipelineStageOut(BaseModel):
    status: str
    label: str


class StatusAdvanceIn(BaseModel):
    date: str | None = None
    # Only meaningful for the subsidy_claimed/subsidy_received stages --
    # the actual rupee amount claimed/received, never a cost estimate.
    amount_paise: int | None = None


class UserBrief(ORMModel):
    """Just enough to display who did something -- never the password
    hash or even the username, so this is safe to nest into a response
    any signed-in user can read (not just an owner)."""

    id: int
    name: str


class SchemeFileOut(ORMModel):
    id: int
    farmer_id: int
    land_parcel_id: int | None
    scheme_id: int
    file_number: str
    financial_year: str
    status: str
    crop_id: int | None
    irrigation_area_ha: float | None
    row_spacing_m: float | None
    plant_spacing_m: float | None
    irrigation_set_type: str | None
    lateral_size: str | None
    irrigation_source: str | None
    power_source: str | None
    soil_type: str | None
    pump_capacity_hp: float | None
    manufacturing_company_id: int | None
    application_date: str | None
    application_number: str | None = None
    portal_reference: str | None = None
    presanction_number: str | None
    presanction_date: str | None
    bill_number: str | None
    bill_date: str | None
    completion_date: str | None
    witness1_name: str | None
    witness1_village: str | None
    witness2_name: str | None
    witness2_village: str | None
    last_saved_at: str | None
    presanction_recorded_by_user_id: int | None = None
    presanction_recorded_by: UserBrief | None = None
    selection_date: str | None = None
    documents_verified_date: str | None = None
    tax_invoice_issued_date: str | None = None
    set_installed_date: str | None = None
    subsidy_claimed_date: str | None = None
    subsidy_received_date: str | None = None
    subsidy_claimed_amount_paise: int | None = None
    subsidy_received_amount_paise: int | None = None
    # Never stored -- computed fresh on every read from presanction_date,
    # same "never trust a cached figure" rule as the rest of this app
    # (stock balances, area calculations, ...).
    presanction_valid_until: str | None = None
    presanction_days_remaining: int | None = None
    # Sent back as expected_updated_at on the next save -- app/services/conflict.py.
    updated_at: datetime

    @model_validator(mode="after")
    def _compute_presanction_window(self):
        if self.presanction_date:
            try:
                start = datetime.strptime(self.presanction_date, "%Y-%m-%d").date()
            except ValueError:
                return self
            valid_until = start + timedelta(days=PRESANCTION_VALIDITY_DAYS)
            self.presanction_valid_until = valid_until.isoformat()
            self.presanction_days_remaining = (valid_until - date.today()).days
        return self


# ---- Design ----
class DesignIn(BaseModel):
    orientation_mode: str = "auto"
    orientation_angle_deg: float = 0.0
    water_source_type: str = "well"
    water_source_x_m: float = 0.0
    water_source_y_m: float = 0.0
    water_source_set: bool = False
    scale_cm_to_m: float = 10.0
    submain_count: int = 1
    submain_direction: str = "vertical"
    lateral_max_length_m: float = 60.0
    design_selection_polygon_id: int | None = None


class DesignOut(DesignIn, ORMModel):
    id: int
    scheme_file_id: int
    status: str


class DesignComponentIn(BaseModel):
    component_type: str
    x_m: float
    y_m: float
    spec: str | None = None
    qty: int = 1


class DesignComponentOut(DesignComponentIn, ORMModel):
    id: int
    design_id: int


# ---- BOQ ----
class BoqItemIn(BaseModel):
    name: str
    batch_no: str | None = None
    cml_no: str | None = None
    size_spec: str | None = None
    quantity: float = 0.0
    unit: str = "No."
    govt_rate_paise: int | None = None
    rate_paise: int = 0
    section: str = "fixed_cost"
    sort_order: int = 0
    product_id: int | None = None


class BoqItemOut(BoqItemIn, ORMModel):
    id: int
    amount_paise: int


# ---- Products ----
class ProductOut(ORMModel):
    id: int
    category_id: int
    size_spec: str
    unit: str
    govt_rate_paise: int | None
    default_rate_paise: int
    # Purchase-side GST suggestion only -- never read on the sale/quotation
    # path, which stays at its own flat rate regardless of product.
    gst_pct: float
    sort_order: int
    is_active: bool


class ProductCategoryOut(ORMModel):
    id: int
    name: str
    section: str
    sort_order: int
    component_category: str | None = None
    products: list[ProductOut] = []


# ---- Quotation ----
class QuotationItemIn(BaseModel):
    product_id: int | None = None
    description: str
    quantity: float
    unit: str = "No."
    rate_paise: int
    sort_order: int = 0
    cml_no: str | None = None
    # "fixed_cost" (main drip components) or "pvc_fittings" -- see
    # app/services/batch_categories.py for why this exists.
    section: str = "fixed_cost"


class QuotationItemOut(QuotationItemIn, ORMModel):
    id: int
    amount_paise: int


class QuotationIn(BaseModel):
    scheme_file_id: int | None = None
    scheme_id: int | None = None
    farmer_id: int
    date: str
    crop_id: int | None = None
    spacing_label: str | None = None
    irrigation_set_type: str | None = None
    area_ha: float | None = None
    # Land location + total land area, captured at intake before any
    # LandParcel/SchemeFile exists -- see Quotation's own model docstring.
    land_district_id: int | None = None
    land_taluka_id: int | None = None
    land_village_id: int | None = None
    survey_gat_no: str | None = None
    land_area_ha: float | None = None
    lateral_size: str | None = None
    manufacturing_company_id: int | None = None
    cgst_pct: float = 2.5
    sgst_pct: float = 2.5
    subsidy_pct: float = 0.0
    file_expense_paise: int = 0
    amount_deposited_paise: int = 0
    items: list[QuotationItemIn] = []


class QuotationOut(ORMModel):
    id: int
    scheme_file_id: int | None
    scheme_id: int | None
    farmer_id: int
    quotation_number: str
    date: str
    crop_id: int | None
    spacing_label: str | None
    irrigation_set_type: str | None
    area_ha: float | None
    land_district_id: int | None = None
    land_taluka_id: int | None = None
    land_village_id: int | None = None
    survey_gat_no: str | None = None
    land_area_ha: float | None = None
    lateral_size: str | None = None
    manufacturing_company_id: int | None = None
    cgst_pct: float
    sgst_pct: float
    subsidy_pct: float
    file_expense_paise: int
    amount_deposited_paise: int
    subtotal_paise: int
    cgst_paise: int
    sgst_paise: int
    grand_total_paise: int
    subsidy_paise: int
    indicative_cost_paise: int | None = None
    subsidy_capped: bool = False
    farmer_payable_paise: int
    status: str
    items: list[QuotationItemOut] = []
    # The offline outbox's own conflict check sends this straight back as
    # expected_updated_at on its next PUT -- see app/services/conflict.py.
    updated_at: datetime


# ---- Invoice ----
class InvoiceItemOut(ORMModel):
    id: int
    product_id: int | None
    description: str
    quantity: float
    unit: str
    rate_paise: int
    amount_paise: int
    batch_no: str | None = None
    cml_no: str | None = None
    section: str = "fixed_cost"


class InvoiceItemBatchIn(BaseModel):
    batch_no: str | None = None
    # Both optional and independent of batch_no -- the endpoint only ever
    # touches a field that's actually present in the request body, so an
    # older client sending just {"batch_no": ...} still works unchanged.
    cml_no: str | None = None


class InvoiceOut(ORMModel):
    id: int
    quotation_id: int | None
    scheme_file_id: int | None
    farmer_id: int
    manufacturing_company_id: int | None = None
    invoice_number: str
    date: str
    subtotal_paise: int
    cgst_paise: int
    sgst_paise: int
    total_paise: int
    paid_paise: int
    balance_paise: int
    status: str
    items: list[InvoiceItemOut] = []


# ---- Delivery Challan ----
# Deliberately no rate/amount anywhere here -- a delivery challan records
# what left the shop for the farmer, never what it costs (that stays on
# the Quotation/Invoice).
class DeliveryChallanItemIn(BaseModel):
    product_id: int | None = None
    # Which quotation line this is actually delivering against -- lets
    # the delivered-vs-ordered reconciliation work, and is checked
    # server-side so a challan can never deliver more than what's left
    # un-delivered on that line.
    quotation_item_id: int | None = None
    description: str
    quantity: float
    unit: str = "No."
    sort_order: int = 0
    # Picked from the same real purchase-batches lookup BoqTable already
    # uses -- never typed freely. CML No. is free text, same as on BOQ.
    batch_no: str | None = None
    cml_no: str | None = None


class DeliveryChallanItemOut(DeliveryChallanItemIn, ORMModel):
    id: int


class DeliveryChallanIn(BaseModel):
    scheme_file_id: int
    date: str
    note: str | None = None
    # An owner can explicitly push a challan through even when it would
    # take a product negative -- off by default (Settings.allow_negative_
    # stock already governs the default; this lets one specific challan
    # override it without changing the shop-wide setting).
    allow_negative_stock: bool = False
    items: list[DeliveryChallanItemIn] = []


class DeliveryChallanOut(ORMModel):
    id: int
    scheme_file_id: int
    farmer_id: int
    challan_number: str
    date: str
    note: str | None
    items: list[DeliveryChallanItemOut] = []


class CashSaleItemIn(BaseModel):
    # Set only for a line picked from Products -- the only kind that
    # moves stock (see stock_engine.post_cash_sale_stock_out). A free-
    # typed line (no product_id) is priced and described on the spot.
    product_id: int | None = None
    description: str
    quantity: float
    unit: str = "No."
    rate_paise: int = 0
    # Left out (None) for a product-picked line -- the router fills it
    # in from Product.gst_pct. A free-typed line has no product to
    # infer from, so the frontend must send an explicit rate for one
    # (brief: "custom items require an applicable GST selection").
    gst_pct: float | None = None
    sort_order: int = 0


class CashSaleItemOut(CashSaleItemIn, ORMModel):
    id: int
    gst_pct: float
    amount_paise: int
    taxable_value_paise: int
    gst_paise: int


class CashSaleIn(BaseModel):
    date: str
    customer_name: str | None = None
    customer_mobile: str | None = None
    village_id: int | None = None
    payment_mode: str = "Cash"
    # True for every bill created from here on (the frontend no longer
    # offers an exclusive-of-GST rate entry at all) -- kept as an
    # explicit field, not hardcoded in the router, only so a test can
    # exercise the old exclusive path without needing a second endpoint.
    gst_inclusive: bool = True
    is_interstate: bool = False
    # Only read when is_interstate is True; ignored (CGST/SGST computed
    # per item instead) otherwise. Defaults to the shop's Settings.
    # default_cgst_pct*2 when left out and is_interstate is True.
    igst_pct: float | None = None
    # Exclusive-of-GST path only (gst_inclusive=False) -- defaults to
    # the shop's Settings.default_cgst_pct/sgst_pct when left out, same
    # as a Quotation. Ignored when gst_inclusive is True, since GST is
    # then computed per item from each line's own gst_pct instead of
    # one flat bill-level rate.
    cgst_pct: float | None = None
    sgst_pct: float | None = None
    items: list[CashSaleItemIn] = []


class CashSaleOut(ORMModel):
    id: int
    bill_number: str
    date: str
    customer_name: str | None
    customer_mobile: str | None
    village_id: int | None
    # Resolved from village_id the same way farmers.py's /directory
    # resolves Farmer.village_id -- set by the router, not a real column.
    village: str | None = None
    payment_mode: str
    gst_inclusive: bool
    is_interstate: bool
    cgst_pct: float
    sgst_pct: float
    igst_pct: float
    subtotal_paise: int
    taxable_value_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_paise: int
    items: list[CashSaleItemOut] = []


class DeliveryReconciliationLineOut(ORMModel):
    quotation_item_id: int
    product_id: int | None = None
    description: str
    unit: str
    ordered: float
    delivered: float
    balance: float


# ---- Suppliers / purchases ----
class SupplierIn(BaseModel):
    name: str
    mobile: str | None = None
    gstin: str | None = None
    address: str | None = None
    state: str | None = None
    contact_person: str | None = None


class SupplierOut(SupplierIn, ORMModel):
    id: int


class SupplierScanTemplateIn(BaseModel):
    qty_x_frac: float
    rate_x_frac: float | None = None
    amount_x_frac: float | None = None


class SupplierScanTemplateOut(SupplierScanTemplateIn, ORMModel):
    id: int
    supplier_id: int


class PurchaseItemIn(BaseModel):
    product_id: int
    quantity: float
    rate_paise: int
    gst_pct: float = 0.0
    # The physical lot this stock-in belongs to -- captured here, at the
    # moment stock actually arrives, so it's a real recorded lot by the
    # time a Tax Invoice line later needs to cite one (see
    # GET /purchases/batches).
    batch_no: str | None = None


class PurchaseItemOut(PurchaseItemIn, ORMModel):
    id: int
    amount_paise: int


class PurchaseIn(BaseModel):
    supplier_id: int
    manufacturing_company_id: int | None = None
    bill_no: str
    bill_date: str
    financial_year: str
    items: list[PurchaseItemIn] = []
    # BIS-category quantities (app.services.bis_categories) for the
    # Annexure 5(A) / Stock Book register -- separate from `items` above,
    # which feeds the shop's own priced product/stock widgets.
    component_quantities: dict[str, float] = {}


class PurchaseOut(ORMModel):
    id: int
    supplier_id: int
    manufacturing_company_id: int | None
    bill_no: str
    bill_date: str
    financial_year: str
    total_paise: int
    items: list[PurchaseItemOut] = []


class OpeningBalancesIn(BaseModel):
    company_id: int
    financial_year: str
    quantities: dict[str, float]


class GstrFilingIn(BaseModel):
    company_id: int
    financial_year: str
    month: int
    gstr3b_filed_on: str | None = None
    gstr1_filed_on: str | None = None


# ---- Schemes ----
class SchemeOut(ORMModel):
    id: int
    code: str
    name_mr: str
    name_en: str
    description_mr: str | None
    description_en: str | None
    authority_note: str | None
    reference_url: str | None
    is_built: bool
    is_active: bool


class SubsidyRateIn(BaseModel):
    revision_label: str
    sc_st_pct: float
    small_farmer_pct: float
    other_pct: float
    small_farmer_threshold_ha: float = 2.0
    effective_from: str


class SubsidyRateOut(ORMModel):
    id: int
    scheme_id: int
    revision_label: str
    sc_st_pct: float
    small_farmer_pct: float
    other_pct: float
    small_farmer_threshold_ha: float
    is_active: bool
    effective_from: str


# ---- Settings ----
class SettingsOut(ORMModel):
    id: int
    shop_name: str
    mobile: str | None
    address: str | None
    gstin: str | None
    email: str | None
    proprietor_name: str | None
    logo_path: str | None
    default_cgst_pct: float
    default_sgst_pct: float
    fy_start_month: int
    invoice_prefix: str
    quotation_prefix: str
    delivery_challan_prefix: str
    cash_sale_prefix: str
    ui_language: str
    bill_terms: str | None
    show_bank_details: bool
    bank_name: str | None
    bank_account_number: str | None
    bank_ifsc: str | None
    survey_lookup_provider: str | None
    survey_lookup_api_key: str | None
    allow_negative_stock: bool
    hsn_code: str | None
    jurisdiction: str | None


class SettingsIn(BaseModel):
    shop_name: str | None = None
    mobile: str | None = None
    address: str | None = None
    gstin: str | None = None
    email: str | None = None
    proprietor_name: str | None = None
    default_cgst_pct: float | None = None
    default_sgst_pct: float | None = None
    fy_start_month: int | None = None
    invoice_prefix: str | None = None
    quotation_prefix: str | None = None
    delivery_challan_prefix: str | None = None
    cash_sale_prefix: str | None = None
    ui_language: str | None = None
    bill_terms: str | None = None
    show_bank_details: bool | None = None
    bank_name: str | None = None
    bank_account_number: str | None = None
    bank_ifsc: str | None = None
    survey_lookup_provider: str | None = None
    survey_lookup_api_key: str | None = None
    allow_negative_stock: bool | None = None
    hsn_code: str | None = None
    jurisdiction: str | None = None


# ---- Quotation Settings ----
class QuotationSettingsOut(ORMModel):
    id: int
    terms_text: str | None
    default_crop_id: int | None
    default_spacing_label: str | None
    default_irrigation_set_type: str | None
    default_cgst_pct: float
    default_sgst_pct: float
    default_file_expense_paise: int


class QuotationSettingsIn(BaseModel):
    terms_text: str | None = None
    default_crop_id: int | None = None
    default_spacing_label: str | None = None
    default_irrigation_set_type: str | None = None
    default_cgst_pct: float | None = None
    default_sgst_pct: float | None = None
    default_file_expense_paise: int | None = None


# ---- Auth ----
class LoginIn(BaseModel):
    username: str
    password: str


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str


class UserOut(ORMModel):
    id: int
    username: str
    name: str
    role: str
    is_active: bool
    photo_path: str | None = None


class MeOut(UserOut):
    # Only computed for the signed-in user's own /auth/me response, never
    # exposed on another account via list_users -- whether someone else's
    # password happens to match a specific string isn't this app's
    # business to reveal.
    has_default_password: bool = False
    # Whether this account can review the manufacturer-request queue
    # (app/routers/manufacturer_requests.py) -- app-wide, never settable
    # through any API, so this is purely informational for the frontend
    # to decide whether to show that screen at all; the real enforcement
    # is server-side on every request-review endpoint.
    is_superadmin: bool = False
    # Only set on login/register, never on plain /auth/me -- a native
    # client (the Android app) has nowhere else to learn its own session
    # token from, since it can't rely on the cookie the browser-based
    # desktop build uses instead (see app/main.py's require_session).
    token: str | None = None


class UserCreateIn(BaseModel):
    username: str
    name: str
    password: str
    role: str = "operator"


class VoucherIn(BaseModel):
    voucher_type: str
    date: str
    party_type: str = "other"
    party_id: int | None = None
    party_name: str
    amount_paise: int
    payment_mode: str = "Cash"
    reference_no: str | None = None
    narration: str | None = None


class VoucherOut(VoucherIn, ORMModel):
    id: int
    voucher_number: str


class CreditDebitNoteItemIn(BaseModel):
    description: str
    quantity: float = 1.0
    unit: str = "No."
    rate_paise: int = 0


class CreditDebitNoteItemOut(CreditDebitNoteItemIn, ORMModel):
    id: int
    amount_paise: int


class CreditDebitNoteIn(BaseModel):
    note_type: str
    date: str
    invoice_id: int | None = None
    purchase_id: int | None = None
    party_name: str
    reason: str | None = None
    cgst_paise: int = 0
    sgst_paise: int = 0
    items: list[CreditDebitNoteItemIn] = []


class CreditDebitNoteOut(ORMModel):
    id: int
    note_type: str
    note_number: str
    date: str
    invoice_id: int | None
    purchase_id: int | None
    party_name: str
    reason: str | None
    subtotal_paise: int
    cgst_paise: int
    sgst_paise: int
    total_paise: int
    items: list[CreditDebitNoteItemOut] = []


class UserRegisterIn(BaseModel):
    """Public self-registration -- deliberately has no `role` field, so a
    self-registered account can never be anything but the default
    operator. Granting the owner role stays an owner-only action
    (POST /auth/users), never something the signup form itself can do."""

    username: str
    name: str
    password: str


# ---- Multi-business (brief §2) ----
class BusinessRegisterIn(BaseModel):
    """Brief §2.1 -- registering a brand new, independent business. The
    user making this call becomes its owner (one BusinessMembership row,
    role="owner"), never anyone else's business."""

    name: str
    owner_name: str | None = None
    mobile: str | None = None
    email: str | None = None
    address: str | None = None
    state: str = "Maharashtra"
    district: str | None = None
    taluka: str | None = None
    village: str | None = None
    pin_code: str | None = None
    gstin: str | None = None
    pan: str | None = None
    business_type: str | None = None
    preferred_language: str = "mr"


class BusinessOut(ORMModel):
    id: int
    name: str
    owner_name: str | None
    mobile: str | None
    email: str | None
    address: str | None
    state: str
    district: str | None
    taluka: str | None
    village: str | None
    pin_code: str | None
    gstin: str | None
    pan: str | None
    business_type: str | None
    preferred_language: str
    is_active: bool


class MyBusinessOut(BusinessOut):
    """What GET /api/businesses/mine returns -- a business plus the
    caller's own role in it, so the frontend's Business Switcher can
    show "Pushkar Irrigation (Owner)" without a second round-trip."""

    role: str


class BusinessMemberOut(ORMModel):
    id: int
    user_id: int
    username: str
    name: str
    role: str
    is_active: bool
    # The role's own default capabilities plus/minus this membership's
    # individual overrides, already resolved server-side (see
    # app.services.permissions.effective_capabilities) -- the frontend
    # renders this directly rather than re-implementing the role/
    # override matrix itself.
    capabilities: list[str] = []


class AddStaffIn(BaseModel):
    """Brief §2.2 -- adding staff to an EXISTING business, never a new
    one. `username` must already exist (created via the ordinary
    self-registration/owner-created-user flows) -- this only ever
    creates a BusinessMembership row, linking that account into this
    business, never a User row. Real invitation-token/email delivery is
    Phase 3's own "Multi-user and security" scope; this is the
    membership mechanism Phase 3 builds that on top of."""

    username: str
    role: str = "operator"


# ---- Multi-user and security (brief §3) ----
class InviteCreateIn(BaseModel):
    role: str = "operator"
    expires_in_hours: int = 168  # 7 days


class InviteOut(ORMModel):
    id: int
    code: str
    role: str
    expires_at: datetime
    is_revoked: bool
    redeemed_by_user_id: int | None
    redeemed_at: datetime | None
    created_at: datetime


class JoinBusinessIn(BaseModel):
    """Brief §3.1's "allow staff to join an existing business using the
    same Business ID" -- the self-service counterpart to AddStaffIn:
    here the staff member themselves, not the owner, supplies the
    business id plus a code someone with manage_staff generated for
    them (POST .../invitations)."""

    business_id: int
    code: str


class MembershipUpdateIn(BaseModel):
    """Owner/manage_staff-only. role, is_active and capabilities are all
    independent -- a None field leaves that part untouched. `capabilities`
    is the FULL desired effective-capability set for this person (not an
    incremental grant/revoke patch) -- app.services.permissions.compute_
    overrides diffs it against the role's own default and stores only
    the difference, so the UI never has to know that representation at
    all. If `role` is also set in the same request, it's applied first,
    so `capabilities` is diffed against the NEW role, not the old one."""

    role: str | None = None
    is_active: bool | None = None
    capabilities: list[str] | None = None


class AuditLogOut(ORMModel):
    id: int
    user_id: int | None
    user_name: str | None = None
    action: str
    detail: str | None
    occurred_at: datetime
