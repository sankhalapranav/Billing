export interface District { id: number; name_mr: string; name_en: string }
export interface Taluka { id: number; district_id: number; name_mr: string; name_en: string }
export interface Village { id: number; taluka_id: number; name_mr: string; name_en: string }

export interface Farmer {
  id: number;
  // Sent back as expected_updated_at on the next save so the server can
  // reject (409) an edit that's gone stale against someone else's --
  // see api/client.ts's withExpectedUpdatedAt and app/services/conflict.py.
  updated_at: string;
  name: string;
  mobile: string | null;
  alt_mobile: string | null;
  aadhaar_number: string | null;
  farmer_identity_number: string | null;
  category: string;
  address: string | null;
  district_id: number | null;
  taluka_id: number | null;
  village_id: number | null;
}

export interface Corner {
  id?: number;
  corner: string;
  latitude: number;
  longitude: number;
  sequence: number;
}

export interface LandParcel {
  id: number;
  // Sent back as expected_updated_at on the next save so the server can
  // reject (409) an edit that's gone stale against someone else's --
  // see api/client.ts's withExpectedUpdatedAt and app/services/conflict.py.
  updated_at: string;
  farmer_id: number;
  district_id: number | null;
  taluka_id: number | null;
  village_id: number | null;
  survey_gat_no: string | null;
  subdivision: string | null;
  area_712_ha: number | null;
  area_map_ha: number | null;
  joint_holding: boolean;
  seven_twelve_pdf_path: string | null;
  boundary_source?: string | null;
  boundary_verification_status?: string | null;
  boundary_retrieved_at?: string | null;
  boundary_provider_name?: string | null;
  original_boundary_locked?: boolean;
  // Transient, never persisted (see backend/app/schemas.py::LandParcelOut) --
  // only ever present right after a successful PUT .../corners, carrying
  // that save's own non-blocking boundary_validation.py warnings (e.g.
  // "outside Maharashtra", "implausibly large"). Always [] otherwise.
  boundary_warnings?: string[];
  corners: Corner[];
}

export interface SelectionVertex {
  id?: number;
  latitude: number;
  longitude: number;
  sequence: number;
}

export interface DesignSelectionPolygon {
  id: number;
  land_parcel_id: number;
  name: string;
  selected_area_ha: number;
  status: string;
  overlap_authorized: boolean;
  created_by_user_id: number | null;
  corners: SelectionVertex[];
  updated_at: string;
}

export interface GovtRecordLink {
  id: number;
  label_mr: string;
  label_en: string;
  url: string;
  sort_order: number;
}

export interface SchemeFile {
  id: number;
  // Sent back as expected_updated_at on the next save so the server can
  // reject (409) an edit that's gone stale against someone else's --
  // see api/client.ts's withExpectedUpdatedAt and app/services/conflict.py.
  updated_at: string;
  farmer_id: number;
  land_parcel_id: number | null;
  scheme_id: number;
  file_number: string;
  financial_year: string;
  status: string;
  crop_id: number | null;
  irrigation_area_ha: number | null;
  row_spacing_m: number | null;
  plant_spacing_m: number | null;
  irrigation_set_type: string | null;
  lateral_size: string | null;
  irrigation_source: string | null;
  power_source: string | null;
  soil_type: string | null;
  pump_capacity_hp: number | null;
  manufacturing_company_id: number | null;
  application_date: string | null;
  application_number: string | null;
  portal_reference: string | null;
  presanction_number: string | null;
  presanction_date: string | null;
  bill_number: string | null;
  bill_date: string | null;
  completion_date: string | null;
  witness1_name: string | null;
  witness1_village: string | null;
  witness2_name: string | null;
  witness2_village: string | null;
  last_saved_at: string | null;
  presanction_recorded_by_user_id: number | null;
  presanction_recorded_by: { id: number; name: string } | null;
  presanction_valid_until: string | null;
  presanction_days_remaining: number | null;
  selection_date: string | null;
  documents_verified_date: string | null;
  tax_invoice_issued_date: string | null;
  set_installed_date: string | null;
  subsidy_claimed_date: string | null;
  subsidy_claimed_amount_paise: number | null;
  subsidy_received_date: string | null;
  subsidy_received_amount_paise: number | null;
}

export interface JointHolder {
  id: number;
  scheme_file_id: number;
  name: string;
  share_note: string | null;
  // pending | consented | declined
  consent_status: string;
}

export interface FilingStatusSummary {
  quotation_status: string;
  filing_status: string;
  filing_status_label: string;
  documents_status: string;
  delivery_status: string;
  invoice_status: string;
  payment_status: string;
  subsidy_status: string;
  quotation_amount_paise: number | null;
  tax_invoice_amount_paise: number | null;
  farmer_payment_received_paise: number | null;
  farmer_balance_paise: number | null;
  expected_subsidy_paise: number | null;
  subsidy_claimed_paise: number | null;
  subsidy_received_paise: number | null;
  subsidy_pending_paise: number | null;
}

export interface DeliveryChallanItem {
  id: number;
  product_id: number | null;
  quotation_item_id: number | null;
  description: string;
  quantity: number;
  unit: string;
  sort_order: number;
  batch_no: string | null;
  cml_no: string | null;
}

export interface DeliveryReconciliationLine {
  quotation_item_id: number;
  product_id: number | null;
  description: string;
  unit: string;
  ordered: number;
  delivered: number;
  balance: number;
}

export interface DocumentChecklistItem {
  doc_type: string;
  label: string;
  gates_delivery: boolean;
  uploaded: boolean;
  verification_status: string | null;
  verification_date: string | null;
  rejection_reason: string | null;
  document_id: number | null;
}

export interface DeliveryChallan {
  id: number;
  scheme_file_id: number;
  farmer_id: number;
  challan_number: string;
  date: string;
  note: string | null;
  items: DeliveryChallanItem[];
}

export interface AppUser {
  id: number;
  username: string;
  name: string;
  role: string;
  is_active: boolean;
}

export interface Scheme {
  id: number;
  code: string;
  name_mr: string;
  name_en: string;
  description_mr: string | null;
  description_en: string | null;
  authority_note: string | null;
  reference_url: string | null;
  is_built: boolean;
  is_active: boolean;
}

export interface BoqItem {
  id: number;
  name: string;
  batch_no: string | null;
  cml_no: string | null;
  size_spec: string | null;
  quantity: number;
  unit: string;
  govt_rate_paise: number | null;
  rate_paise: number;
  amount_paise: number;
  section: string;
  sort_order: number;
  product_id: number | null;
}

export interface Product {
  id: number;
  category_id: number;
  size_spec: string;
  unit: string;
  govt_rate_paise: number | null;
  default_rate_paise: number;
  // Purchase-side GST suggestion only (what the shop is charged buying
  // this product) -- never used on the sale/quotation side, which stays
  // at its own flat rate regardless of product.
  gst_pct: number;
  sort_order: number;
  is_active: boolean;
}

export interface ProductCategory {
  id: number;
  name: string;
  section: string;
  sort_order: number;
  component_category: string | null;
  products: Product[];
}

export interface CashSaleItem {
  id: number;
  product_id: number | null;
  description: string;
  quantity: number;
  unit: string;
  rate_paise: number;
  gst_pct: number;
  amount_paise: number;
  taxable_value_paise: number;
  gst_paise: number;
  sort_order: number;
}

export interface CashSale {
  id: number;
  bill_number: string;
  date: string;
  customer_name: string | null;
  customer_mobile: string | null;
  village_id: number | null;
  village: string | null;
  payment_mode: string;
  gst_inclusive: boolean;
  is_interstate: boolean;
  cgst_pct: number;
  sgst_pct: number;
  igst_pct: number;
  subtotal_paise: number;
  taxable_value_paise: number;
  cgst_paise: number;
  sgst_paise: number;
  igst_paise: number;
  total_paise: number;
  items: CashSaleItem[];
}

export interface QuotationSettings {
  id: number;
  terms_text: string | null;
  default_crop_id: number | null;
  default_spacing_label: string | null;
  default_irrigation_set_type: string | null;
  default_cgst_pct: number;
  default_sgst_pct: number;
  default_file_expense_paise: number;
}

export interface ManufacturingCompany {
  id: number;
  name: string;
  technical_representative_name: string | null;
  layout_prepared_by: string | null;
  mobile: string | null;
  cml_pipe: string | null;
  cml_sub_main_line: string | null;
  cml_lateral: string | null;
  cml_filter: string | null;
  cml_sand_filter: string | null;
  gstin: string | null;
  address: string | null;
  manufacturer_master_id: number | null;
}

export interface Quotation {
  id: number;
  // Sent back as expected_updated_at on the next save so the server can
  // reject (409) an edit that's gone stale against someone else's --
  // see api/client.ts's withExpectedUpdatedAt and app/services/conflict.py.
  updated_at: string;
  scheme_file_id: number | null;
  scheme_id: number | null;
  farmer_id: number;
  quotation_number: string;
  date: string;
  crop_id: number | null;
  spacing_label: string | null;
  irrigation_set_type: string | null;
  area_ha: number | null;
  land_district_id: number | null;
  land_taluka_id: number | null;
  land_village_id: number | null;
  survey_gat_no: string | null;
  land_area_ha: number | null;
  lateral_size: string | null;
  // Drives the printed "AUTHORIZED DEALER" badge -- see
  // print_templates.py's render_quotation.
  manufacturing_company_id: number | null;
  cgst_pct: number;
  sgst_pct: number;
  subsidy_pct: number;
  file_expense_paise: number;
  amount_deposited_paise: number;
  subtotal_paise: number;
  cgst_paise: number;
  sgst_paise: number;
  grand_total_paise: number;
  subsidy_paise: number;
  indicative_cost_paise: number | null;
  subsidy_capped: boolean;
  farmer_payable_paise: number;
  status: string;
  items: QuotationItem[];
}

export interface QuotationItem {
  id?: number;
  product_id: number | null;
  description: string;
  quantity: number;
  unit: string;
  rate_paise: number;
  amount_paise?: number;
  sort_order: number;
  cml_no?: string | null;
  // "fixed_cost" (main drip components -- eligible for a batch number)
  // or "pvc_fittings" (joiners/elbows/grommets/... -- never is).
  section?: "fixed_cost" | "pvc_fittings";
}

export interface InvoiceItem {
  id: number;
  product_id: number | null;
  description: string;
  quantity: number;
  unit: string;
  rate_paise: number;
  amount_paise: number;
  batch_no: string | null;
  cml_no: string | null;
  section: "fixed_cost" | "pvc_fittings";
}

export interface Invoice {
  id: number;
  quotation_id: number | null;
  scheme_file_id: number | null;
  farmer_id: number;
  manufacturing_company_id: number | null;
  invoice_number: string;
  date: string;
  subtotal_paise: number;
  cgst_paise: number;
  sgst_paise: number;
  total_paise: number;
  paid_paise: number;
  balance_paise: number;
  status: string;
  items: InvoiceItem[];
}

export interface Voucher {
  id: number;
  voucher_number: string;
  voucher_type: "receipt" | "payment";
  date: string;
  party_type: string;
  party_id: number | null;
  party_name: string;
  amount_paise: number;
  payment_mode: string;
  reference_no: string | null;
  narration: string | null;
}

export interface Business {
  id: number;
  name: string;
  owner_name: string | null;
  mobile: string | null;
  email: string | null;
  address: string | null;
  state: string | null;
  district: string | null;
  taluka: string | null;
  village: string | null;
  pin_code: string | null;
  gstin: string | null;
  pan: string | null;
  business_type: string | null;
  preferred_language: string | null;
  is_active: boolean;
}

export interface MyBusiness extends Business {
  role: string;
}

export interface BusinessMember {
  id: number;
  user_id: number;
  username: string;
  name: string;
  role: string;
  is_active: boolean;
  capabilities: string[];
}

export interface BusinessInvite {
  id: number;
  code: string;
  role: string;
  expires_at: string;
  is_revoked: boolean;
  redeemed_by_user_id: number | null;
  redeemed_at: string | null;
  created_at: string;
}

export interface AuditLogRow {
  id: number;
  user_id: number | null;
  user_name: string | null;
  action: string;
  detail: string | null;
  occurred_at: string;
}

export interface ManufacturerMasterEntry {
  id: number;
  source_sr_no: number | null;
  name: string;
  address: string | null;
  contact_person: string | null;
  mobile: string | null;
  email: string | null;
  pan: string | null;
  pin_code_candidates: string | null;
  review_status: string;
  active_status: string;
}

export interface AuthorizedManufacturer {
  manufacturing_company_id: number;
  manufacturer_master_id: number;
  name: string;
}

export interface AuthorizedDistrict {
  id: number;
  district_id: number;
  district_name_en: string;
  district_name_mr: string;
}

export interface ManufacturerRequest {
  id: number;
  name: string;
  address: string | null;
  contact_person: string | null;
  mobile: string | null;
  email: string | null;
  requested_by_business_id: number;
  requesting_business_name: string | null;
  status: "pending" | "approved" | "rejected";
  reviewed_at: string | null;
  rejection_reason: string | null;
  master_entry_id: number | null;
}

export interface VersionInfo {
  version: string;
  git_commit: string;
  build_timestamp: string;
}

// Keep in sync with backend/app/services/permissions.py::ROLES.
// "operator" is kept only for pre-Phase-3 memberships/legacy data --
// never offered as a choice for a NEW staff member or invite.
export const BUSINESS_ROLES = [
  { value: "manager", label: "Manager" },
  { value: "accountant", label: "Accountant" },
  { value: "sales_executive", label: "Sales Executive" },
  { value: "storekeeper", label: "Storekeeper" },
  { value: "data_entry_operator", label: "Data Entry Operator" },
] as const;

// Keep in sync with backend/app/services/permissions.py::CAPABILITIES.
// Not every role's default includes every one of these -- a member row's
// own `capabilities` (effective_capabilities, resolved server-side) is
// what's actually in effect, this is just the fixed list of names a
// per-person override can grant/revoke.
export const CAPABILITIES = [
  { value: "manage_staff", label: "Manage staff", description: "Invite/add/remove staff, change roles" },
  { value: "manage_settings", label: "Manage settings", description: "Settings, GST registration, manufacturer/scheme configuration" },
  { value: "view_audit_log", label: "View audit log", description: "" },
  { value: "void_documents", label: "Void documents", description: "Cancel/delete a posted invoice, purchase, etc. (reserved for future use)" },
] as const;
