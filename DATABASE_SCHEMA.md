# Database Schema — Pushkar Irrigation

SQLite via SQLAlchemy. All tables have `id INTEGER PRIMARY KEY`,
`created_at`, `updated_at`. FKs enforced (`PRAGMA foreign_keys=ON`).
Money stored as integer paise (`amount_paise`) to avoid float rounding in
GST/subsidy math; exposed to the API/UI as rupees with 2 decimals.

## Settings & lookups

- **settings** — singleton-ish key/value shop config: shop_name, mobile,
  address, gstin, logo_path, default_cgst_pct, default_sgst_pct,
  fy_start_month, invoice_prefix (e.g. `DRP`), ui_language.
- **users** (id, username unique, name, password_hash, role, is_active) —
  a real, enforced login now (`app/services/auth.py`, `app/routers/auth.py`).
  `password_hash` is `salt$pbkdf2_hex` (PBKDF2-HMAC-SHA256, 260,000
  iterations, stdlib `hashlib` only, no bcrypt/passlib dependency). Seeded
  once with a starter `admin` account (README "Default login") — never
  reset on a later seed run, so a shop's own chosen password is never
  silently overwritten. `role` is `"owner"` or `"operator"`; only an owner
  can reach the user-management endpoints (`require_owner` dependency in
  `app/routers/auth.py`). A second way to get a row into this table:
  public self-signup (`POST /auth/register`, no session required) from
  the Login screen — always `role="operator"`, since that request schema
  (`UserRegisterIn`) has no `role` field at all; granting the owner role
  stays something only an existing owner can do, via `POST /auth/users`.
  `is_active` defaults to `True`; a deactivated
  account is rejected both at login and on every existing session
  (`get_user_for_token` checks it on each request, not just at login), and
  an owner can't deactivate themselves or the last remaining active owner.
- **user_sessions** (id, token unique+indexed, user_id FK, expires_at) —
  the session cookie's value is this `token`; DB-backed rather than
  in-memory so a server restart doesn't silently sign everyone out.
  Checked (and expired rows pruned) on every request by
  `app/main.py`'s `require_session` middleware, which protects every
  `/api/*` route except `/api/health`, `/api/auth/login` and
  `/api/auth/logout`.
- **manufacturing_companies.cml_pipe/cml_lateral/cml_filter/gstin/address**
  were columns on the model from early on but the create/update endpoints
  never actually accepted them, so they could never be set — fixed
  alongside the CML-auto-suggest feature below.
- **districts** (id, name_mr, name_en, lgd_code, state) — seeded for
  Maharashtra.
- **talukas** (id, district_id FK, name_mr, name_en, lgd_code).
- **villages** (id, taluka_id FK, name_mr, name_en, lgd_code,
  bhunakasha_code nullable) — display uses name_mr/name_en, all joins use
  the numeric id/lgd_code, never string matching (Section 6).
- **crops** (id, name_mr, name_en, default_row_spacing_m,
  default_plant_spacing_m).
- **manufacturing_companies** (id, name, cml_pipe, cml_lateral,
  cml_filter, gstin, address) — "the two makes this shop is registered
  for" (Scheme Settings).
- **govt_record_links** (id, label_mr, label_en, url, sort_order) — seeded
  with the 4 confirmed URLs in REFERENCE_ANALYSIS.md §7.

## Schemes

- **schemes** (id, code [POCRA/PMKSY/RKVY/…], name_mr, name_en,
  description_mr, description_en, authority_note, reference_url,
  is_built boolean, is_active boolean).
- **scheme_subsidy_rates** (id, scheme_id FK, revision_label e.g.
  "2024-06", sc_st_pct, small_farmer_pct, other_pct,
  small_farmer_threshold_ha default 2.0, is_active boolean,
  effective_from date). Never edited in place once referenced by a file —
  new rows only ("rates are added, never edited").
- **scheme_settings** (id, scheme_id FK, hsn_no, financial_year,
  jurisdiction_town, cgst_pct, sgst_pct) — one row per scheme.

## Farmers & land

- **farmers** (id, name, mobile, alt_mobile, aadhaar_number,
  farmer_identity_number, category [General/SC/ST/OBC/…], address,
  district_id FK nullable, taluka_id FK nullable, village_id FK nullable).
- **land_parcels** (id, farmer_id FK, district_id FK, taluka_id FK,
  village_id FK, survey_gat_no, subdivision, area_712_ha *[the recorded
  7/12 area, entered by the operator]*, area_map_ha *[nullable — only
  populated if a polygon is drawn]*, joint_holding boolean,
  seven_twelve_pdf_path nullable).
- **land_parcel_corners** (id, land_parcel_id FK, corner
  [NW/NE/SW/SE or a generic vertex_index for >4-point polygons], latitude,
  longitude, sequence). Stores exactly what the operator clicked — never
  a government-fetched vertex (Section 9/11: no fabricated geometry).
- **farmer_documents** (id, farmer_id FK, scheme_file_id FK nullable
  *[which specific filing this document belongs to — a farmer can file
  more than one over the years; null means it's a farmer-level document
  like Aadhaar/7-12, not tied to one filing]*, doc_type [aadhaar/712/8a/
  passbook/farmer_id/caste_cert/scheme_doc/quotation/invoice/design/
  presanction_letter], file_path, uploaded_at, status).

## Scheme files (the "farmer filing" case file)

- **scheme_files** (id, farmer_id FK, land_parcel_id FK, scheme_id FK,
  file_number [e.g. `POCRA/2026/001`], financial_year, status
  [being_prepared/presanction_received/set_installed/subsidy_claimed/
  subsidy_received], crop_id FK, irrigation_area_ha, row_spacing_m,
  plant_spacing_m, irrigation_set_type, irrigation_source, power_source,
  soil_type, pump_capacity_hp, manufacturing_company_id FK,
  application_date, presanction_number, presanction_date,
  presanction_recorded_by_user_id FK -> users.id *[nullable]*, bill_number,
  bill_date, completion_date, witness1_name, witness1_village,
  witness2_name, witness2_village, subsidy_rate_id FK *[snapshot pointer
  — the revision this file was claimed under]*, last_saved_at).
  `status` only ever moves to `presanction_received` via
  `POST /scheme-files/{id}/presanction` (app/routers/scheme_files.py),
  which also stamps `presanction_number`/`presanction_date`,
  `presanction_recorded_by_user_id` (whichever account was actually
  signed in when the call was made — real per-user accountability, set
  once and never reassigned by a later edit of the same filing) and, if a
  file was attached, saves the actual pre-sanction letter as a
  `farmer_documents` row against this specific file. The API nests a
  `presanction_recorded_by: {id, name}` view alongside the raw FK
  (`app/schemas.py::UserBrief`) — deliberately just id+name, never the
  username/role/password_hash, so any signed-in user can see who recorded
  it without needing owner-level access. Pre-sanction validity (30 days
  from `presanction_date`) is never stored — the API response computes
  `presanction_valid_until` and `presanction_days_remaining` fresh on
  every read (`app/schemas.py::SchemeFileOut`), the same "never trust a
  cached figure" rule the rest of this app follows for balances/areas.
- **joint_holders** (id, scheme_file_id FK, name, share_note).

## Drip design

- **designs** (id, scheme_file_id FK, orientation_mode [auto/horizontal/
  vertical/custom], orientation_angle_deg, water_source_type, water_source_x_m,
  water_source_y_m, scale_cm_to_m, submain_count, submain_direction,
  lateral_max_length_m, status).
- **design_zones** (id, design_id FK, zone_no, lateral_count,
  lateral_length_m, flow_lph, valve_ref).
- **design_lines** (id, design_id FK, line_type [mainline1/mainline2/
  submain/lateral], geometry_json *[list of {x_m,y_m} in the local metric
  frame]*, length_m, size_spec, zone_id FK nullable).
- **design_components** (id, design_id FK, component_type [valve/filter/
  grommet/takeoff/...], x_m, y_m, spec, qty).

## Material catalog & BOQ

- **product_categories** (id, name [Pipe/Lateral/Filter/Sand Filter/
  Control Ball Valve/Flush Valve/Grommet & Take Off/End Cap/Joiner/Elbow/
  Tee/Reducer/FTA/Solvent Cement/HDPE Pipe/Riser Pipe/Nozzle/…], section
  [fixed_cost/pvc_fittings]).
- **products** (id, category_id FK, size_spec [e.g. "75mm X 4 KG", "12mm
  X 4 X 40cm X 2 Class"], unit [m/No.], govt_rate_paise nullable,
  default_rate_paise, sort_order, is_active).
- **product_rates** (id, product_id FK, customer_id nullable FK →
  farmers, rate_paise, effective_from) — supports customer-specific
  rates (Section 21) while `products.default_rate_paise` remains the
  shop-wide rate card (Quotation Settings).
- **boq_items** (id, scheme_file_id FK, design_id FK, product_id FK,
  batch_no, cml_no, quantity, unit, rate_paise, amount_paise, section
  [fixed_cost/pvc_fittings], sort_order). `batch_no` is picked in the BOQ
  table from real, already-recorded `purchase_items.batch_no` values (see
  `GET /purchases/batches` below) rather than typed — it's what shows up
  in the Tax Invoice's बॅच नं. column once BOQ items become that
  document's line items. `cml_no` is free text (सीएमएल नं. column), though
  it now suggests itself from the linked product's Manufacturing Company
  CML (see "Catalog → BIS category mapping" below) rather than always
  being typed cold. Quotations deliberately don't carry either — a
  quotation is a pre-sale estimate, no physical batch has been assigned
  yet. `product_id` links a row to the real catalog (Products page) when
  the operator picks one from the BOQ table's Product column, which also
  fills `unit`/`rate_paise`/`size_spec` from that product; a row can also
  stay unlinked (`product_id` null) and be typed freely, same as before.
  `GET /purchases/batches?product_id=` reports each real batch's
  `total_quantity` (from `purchase_items`) and `allocated_quantity`
  (summed live from every `boq_items` row across every filing currently
  citing that batch) so `remaining_quantity` is always derived, never
  stored -- it can go negative, shown as a real discrepancy rather than
  clamped, if more has been allocated than was ever purchased.

## Quotations & invoices

- **quotations** (id, scheme_file_id FK nullable *[quotations can also be
  drafted standalone, see REFERENCE_ANALYSIS.md §4]*, scheme_id FK
  nullable, farmer_id FK, quotation_number [`DRP/2026-27/0001`], date,
  crop_id FK, spacing_label, irrigation_set_type, area_ha nullable,
  cgst_pct, sgst_pct, subsidy_pct, subtotal_paise, cgst_paise, sgst_paise,
  grand_total_paise, subsidy_paise, farmer_payable_paise, status
  [open/billed/expired], expires_at). `scheme_id` is set directly by the
  operator for a standalone quotation (no scheme file yet); for one
  drafted from a scheme file it's set to that file's own scheme, kept in
  sync rather than derived through the join every time. `area_ha` is set
  by the **Quick Quotation** flow (`GET /quotations/materials-by-area` +
  `POST /quotations` — a brand-new farmer typed directly, not picked from
  the existing list, plus village/mobile/area/lateral-spacing, with no
  scheme file or land parcel created at all) so the printed paper still
  shows a real area instead of a blank dash; a quotation drafted from a
  scheme file instead reads its area from that file's land parcel
  (`land_parcels.area_712_ha`), same as before.
- **quotation_items** (id, quotation_id FK, product_id FK, description,
  quantity, unit, rate_paise, amount_paise, sort_order).
- **invoices** (id, quotation_id FK nullable, scheme_file_id FK nullable,
  farmer_id FK, invoice_number, date, subtotal_paise, cgst_paise,
  sgst_paise, total_paise, paid_paise, balance_paise, status).
- **invoice_items** (id, invoice_id FK, product_id FK, description,
  quantity, unit, rate_paise, amount_paise).

## Purchases, suppliers, stock

- **suppliers** (id, name, mobile, gstin, address, state, contact_person).
- **purchases** (id, supplier_id FK, manufacturing_company_id FK
  nullable, bill_no, bill_date, financial_year, total_paise).
- **purchase_items** (id, purchase_id FK, product_id FK, quantity,
  rate_paise, gst_pct, amount_paise, batch_no nullable). The shop's own
  priced catalog lines — feeds the simple current-stock/low-stock widgets
  via `stock_movements`, entirely separate from the BIS-category register
  below. `batch_no` is where a physical lot's batch number is first
  recorded, at the moment stock actually arrives (Purchase page's
  "Products & Batch Numbers" section); `GET /purchases/batches` reads it
  back out for the BOQ table's Batch No. picker.
- **purchase_component_items** (id, purchase_id FK, category_code,
  quantity). A bill's quantities against the nine fixed BIS categories
  (`app/services/bis_categories.py`) — the Annexure 5A/Stock Book side of
  a purchase.
- **stock_movements** (id, product_id FK, movement_type [in/out],
  reference_type [purchase/invoice/adjustment], reference_id, quantity,
  balance_after, financial_year, moved_at). Derived/append-only — never
  hand-edited. Used only for the simple current-balance/low-stock
  widgets; the Purchase/Sales/Stock Book registers below are computed
  independently, live, from `purchases`/`purchase_component_items`/
  `invoice_items` on every request.
- **component_opening_balances** (id, manufacturing_company_id FK,
  financial_year, category_code, quantity). The one figure of the year
  that is typed, per authorised company and BIS category — see
  `app/services/ledger.py`. If a company has no explicit row for a
  financial year and category, its opening balance is computed as the
  previous financial year's own closing balance (recursively, capped at
  25 years back), or 0 if that year had no activity either.
- **gstr_filings** (id, manufacturing_company_id FK, financial_year,
  month, gstr3b_filed_on nullable, gstr1_filed_on nullable). One row per
  company per calendar month of a financial year, matching the Purchase
  Register's own per-month (not per-bill) filing fields.

## Catalog → BIS category mapping

- **product_categories.component_category** (nullable string): one of
  the nine fixed BIS codes (`app/services/bis_categories.py`) this
  catalog category corresponds to, when the correspondence is honest.
  Seed data maps "Pipe"→`pvc_pipe`, "Lateral"→`lateral`,
  "Filter"/"Sand Filter"→`filter`; every other catalog category (Control
  Ball Valve, Flush Valve, HDPE Pipe, Nozzle, Sprinkler Assembly, all
  `pvc_fittings`) is left unmapped rather than guessed, since this
  build's catalog doesn't stock Dripper/Emitter/Sprinkler-pipe items as
  distinct, purchasable SKUs. The Sales Register derives its per-category
  quantities from this mapping via each `invoice_item`'s product; an
  unmapped category simply contributes nothing, honestly, rather than a
  fabricated figure. This same mapping now also drives the BOQ table's
  CML No. auto-suggestion: a row linked to a product in a mapped category
  (`pvc_pipe`/`lateral`/`filter`) suggests that scheme file's
  Manufacturing Company's matching `cml_*` value into the row's CML No.
  field, only when it's still empty.

## Indexes / constraints worth calling out

- `(village_id, survey_gat_no, subdivision)` indexed on `land_parcels` for
  fast search.
- `scheme_files.file_number` unique.
- `quotations.quotation_number` / `invoices.invoice_number` unique.
- `stock_movements(product_id, moved_at)` indexed for ledger queries.
- `users.username` unique; `user_sessions.token` unique+indexed (looked
  up on every request).
- All `*_id` FKs `ON DELETE RESTRICT` except child line-item tables
  (`*_items`, `design_lines`, `design_components`, `land_parcel_corners`)
  which cascade with their parent.
