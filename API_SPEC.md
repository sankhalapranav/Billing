# API Spec — Pushkar Irrigation

Base path `/api`. JSON in/out. Errors: `{"detail": "human message"}` with
appropriate HTTP status — government-link/geometry failures always return
a structured, user-safe message (Section 37), never a raw traceback.

Every route below requires a valid session cookie except the three named
in "Auth" as public. See "Auth" for what that means in practice.

## Auth
- `POST /auth/login` `{username, password}` — sets an httpOnly session
  cookie (`session_token`, 30-day expiry, DB-backed via `user_sessions`,
  `SameSite=Lax`) and, in the response body (`MeOut.token`), the raw
  session token itself, so a non-browser client (the Android app, which
  can't rely on cross-origin cookies) can capture and send it back as an
  `Authorization: Bearer` header or `?token=` query param instead; see
  "Auth fallback" below. Public (no existing session needed). The
  cookie's `Secure` attribute is off unless `PUSHKAR_SECURE_COOKIES=1` is
  set (`app/services/auth.py::SECURE_COOKIES`) — the deployed cloud
  backend (`render.yaml`) sets it, since it's always served over HTTPS;
  it defaults off only so a plain local/offline run over HTTP still
  works (a `Secure` cookie is silently dropped by the browser over HTTP,
  which would make login impossible there).
- `POST /auth/register` `{username, name, password}` — public self-signup
  from the Login screen, no existing session needed. Always creates an
  `operator` account: the payload has no `role` field at all (any `role`
  sent is simply ignored by the schema, `UserRegisterIn`), so granting
  the owner role stays an owner-only action via `POST /auth/users`. 400
  on a duplicate username or a password under 6 characters. On success,
  starts a session immediately — same cookie contract as `POST
  /auth/login` — so registering signs you in without a separate login
  step.
- `POST /auth/logout` — clears the session, both the cookie and the
  `user_sessions` row. Public, so logging out never itself 401s once a
  session has already lapsed.
- `GET /auth/me` — the current user, or 401 if not signed in.
- `PUT /auth/change-password` `{current_password, new_password}` — the
  only way to change a password; requires the current one and a new one
  ≥ 6 characters. Settings → Account in the UI.
- `GET /auth/users` — list every account. **Owner-only**: 403 for an
  `operator`.
- `POST /auth/users` `{username, name, password, role}` (`role` defaults
  to `"operator"`, must be `"owner"` or `"operator"`) — creates an
  account. **Owner-only**; 400 on a duplicate username or a password
  under 6 characters.
- `PUT /auth/users/{id}/deactivate` — **owner-only**. 400 if `{id}` is the
  caller's own account (can't lock yourself out), or if it's the last
  remaining active `owner` account (can't lock everyone out). Kills that
  user's existing sessions immediately, not just future logins.
- `PUT /auth/users/{id}/activate` — **owner-only**. Re-enables login and
  any brand-new session for that account (its old sessions were already
  deleted at deactivation, so this doesn't resurrect them).
- Every other route in this document requires the session cookie
  (`app/main.py`'s `require_session` middleware, checked before the
  request reaches any router) — a request without one gets a bare
  `401 {"detail": "Not authenticated"}`, not a redirect (the frontend's
  `AuthProvider` does the redirect to `/login` on seeing a 401). Frontend
  calls must be made with `credentials: "include"` (the shared
  `api` client already does this) since the dev frontend and backend run
  on different ports/origins.

## Locations
- `GET /locations/districts`
- `GET /locations/talukas?district_id=`
- `GET /locations/villages?taluka_id=`
- `POST /locations/districts` / `POST /locations/talukas` /
  `POST /locations/villages` — `{name_en, name_mr}` (talukas/villages also
  take `district_id`/`taluka_id`). Get-or-create by name within the
  parent, so adding "the same" one twice never creates a duplicate; if the
  match already exists but its `name_mr` is a placeholder (equal to
  `name_en` — see the location master note below), re-adding it with the
  real Marathi spelling upgrades it in place instead of no-op'ing. The
  seeded location master now covers the full hierarchy (36 districts,
  ~355 talukas, ~44,600 villages — see `TEST_REPORT.md` §4x), so this is
  mainly the escape hatch for anything hyper-local it doesn't have, e.g.
  a brand new revenue village, and for fixing a taluka whose Marathi name
  fell back to English (no verified spelling was found for it).

## Farmers
- `POST /farmers` / `GET /farmers?search=` / `GET /farmers/{id}` /
  `PUT /farmers/{id}`
- `POST /farmers/{id}/documents?scheme_file_id=` (multipart) /
  `GET /farmers/{id}/documents?scheme_file_id=` / `DELETE /documents/{id}`
  — `scheme_file_id` is optional on both; omitted means a farmer-level
  document (Aadhaar, 7/12); set it to scope a document to one specific
  filing (e.g. that filing's pre-sanction letter).

## Land parcels
- `POST /land-parcels` / `GET /land-parcels/{id}` / `PUT /land-parcels/{id}`
- `PUT /land-parcels/{id}/corners` — body: list of `{corner, lat, lon}`;
  server computes side lengths + area via `services/geometry.py`
  (geodesic, pyproj) and returns them — never trusts client-side area math.
- `POST /land-parcels/{id}/seven-twelve` (multipart PDF upload)
- `GET /govt-record-links` — the configurable external-link list (Scheme
  Settings owns writes to this).

## Scheme files (farmer filing)
- `POST /scheme-files` (creates farmer+parcel+file in one step 1 submit,
  or attaches to existing farmer/parcel)
- `GET /scheme-files?scheme_id=&status=&search=`
- `GET /scheme-files/{id}` — full nested payload (farmer, parcel, design,
  boq, papers-readiness checklist)
- `PUT /scheme-files/{id}` — partial update, auto-save friendly (every
  field independently PATCH-able; frontend debounces and posts the whole
  step's JSON, sets `last_saved_at`)
- `DELETE /scheme-files/{id}`
- `GET /scheme-files/{id}/checklist` — the "Still to Complete" validation
  list. Returns translation *keys* (`farmer_identity_number`,
  `pump_capacity`, `manufacturing_company`, `field_corners`), not display
  text — the frontend renders each one via `t("checklist." + key)`
  (en.json/mr.json) so it's genuinely bilingual, not raw English sent
  straight from the backend.
- `POST /scheme-files/{id}/presanction` (multipart form:
  `presanction_number`, `presanction_date`, optional `file`) — records
  pre-sanction, sets `status="presanction_received"`, stamps
  `presanction_recorded_by_user_id` with whichever account is actually
  signed in, and if a letter file is attached, saves it as a
  `farmer_documents` row (`doc_type="presanction_letter"`) scoped to this
  scheme file. The response (`SchemeFileOut`) includes live-computed
  `presanction_valid_until` (30 days from `presanction_date`) and
  `presanction_days_remaining` (negative once expired) — neither is
  stored, both are recomputed on every read — plus a nested
  `presanction_recorded_by: {id, name} | null` alongside the raw
  `presanction_recorded_by_user_id`.

## Designs
- `POST /scheme-files/{id}/design` — create/replace the design shell
  (orientation, scale, submain count/direction, water source)
- `POST /designs/{id}/generate` — runs `design_engine.py`: builds the
  local metric frame from the parcel's corner lat/lons, generates
  laterals/submains/zones/valves, returns geometry + the
  lateral-length/plant/dripper suggestion numbers (validated formulas in
  REFERENCE_ANALYSIS.md)
- `POST /designs/{id}/recalculate` — re-run with edited spacing/orientation
  without discarding manual overrides on individual design_lines
- `PUT /designs/{id}/components` — add/move/delete valves, filters,
  takeoffs, water source position

## BOQ / material list
- `GET /scheme-files/{id}/boq`
- `PUT /scheme-files/{id}/boq` — full replace of line items (Fixed Cost +
  PVC Fittings sections), recomputes totals server-side
- `POST /scheme-files/{id}/boq/from-area-lookup?lateral_spacing=1.20x0.60`
  — fills the Fixed Cost pipe/lateral/valve rows straight from Area (ha)
  via the dealer's own reference table (`services/pipe_lookup.py`); no
  map/design required. `lateral_spacing` is `1.50x0.60` or `1.20x0.60`.
  Called automatically by the frontend whenever Area + a recognized
  spacing are set (DESIGN_ENGINE.md "Two independent sizing paths"). Pipe,
  Control Ball Valve and Flush Valve rows are also auto-linked to a
  catalog product here (`routers/boq.py::_find_product`) — an *exact*
  size_spec + category-name match only, using the product's real
  `default_rate_paise` for the row's rate rather than the lookup table's
  own reference figure. The Lateral row is deliberately left unlinked: a
  spacing label (e.g. `1.20x0.60`) has no honest correspondence to a
  lateral product's own dripper-class dimensions, so this never guesses
  one.
- `POST /scheme-files/{id}/boq/use-calculated` — copies the polygon-based
  design engine's suggested quantities into the editable BOQ rows ("Use
  calculated counts") — requires the field to have been marked on the map
  and a design generated first.
- Each BOQ row's `batch_no`/`cml_no` (see DATABASE_SCHEMA.md) print as
  the बॅच नं./सीएमएल नं. columns on the Tax Invoice paper
  (`GET /scheme-files/{id}/papers/tax-invoice`) — a Quotation's own line
  items never carry either.
- A BOQ row's `product_id` links it to a real catalog product (the BOQ
  table's own Product column, sourced from `GET /products/categories`) —
  picking one fills `unit`/`rate_paise`/`size_spec` from the product and,
  when that product's category maps to `pvc_pipe`/`lateral`/`filter` and
  the file's Manufacturing Company has a matching CML on file, suggests
  it into `cml_no` too (only if that field is still empty). A row can
  also stay unlinked and be typed freely, same as before this existed.

## Products / catalog
- `GET /products?category=` / `POST /products` / `PUT /products/{id}`
- `GET /products/categories` — each category now also carries
  `component_category` (nullable), used for the CML-auto-suggest above.

## Quotations
- `GET /quotations/materials-by-area?area_ha=&lateral_spacing=` — the
  **Quick Quotation** flow's material list: the same dealer Area(ha)
  reference table `boq.py`'s `from-area-lookup` uses
  (`services/pipe_lookup.py`), returned as ready-to-save
  `QuotationItemIn` rows instead of BOQ rows, since a Quick Quotation has
  no scheme file to attach a BOQ to. `lateral_spacing` is `1.50x0.60` or
  `1.20x0.60`. Pipe/Control Ball Valve/Flush Valve rows are auto-linked to
  a real catalog product on an exact size+category match
  (`services/catalog_lookup.py::find_product`, the same helper
  `boq.py` uses — one shared implementation, not two copies); the Lateral
  row is deliberately never auto-linked (a spacing label has no honest
  correspondence to a lateral product's own dripper-class size). This is
  a read-only preview — it writes nothing; the caller still has to
  `POST /farmers` (for a brand-new walk-in farmer) and `POST /quotations`
  itself. Registered ahead of `GET /{quotation_id}` in `routers/quotations.py`
  so the literal path `materials-by-area` is never swallowed as a
  (non-numeric) quotation id.
- `POST /quotations` (from a scheme_file, standalone, or Quick
  Quotation) — takes both `scheme_file_id` (nullable) and `scheme_id`
  (nullable). A quotation created from a scheme file gets its scheme via
  that file and `scheme_id` should be set to the same file's `scheme_id`
  for consistency; a standalone quotation (no scheme file at all) can
  declare its own `scheme_id` directly, so a walk-in quote can say "this
  is a PoCRA quote" or "this is a PMKSY quote" without needing a full
  farmer filing record. Picking a scheme with a `SchemeSettings` row also
  suggests that scheme's `cgst_pct`/`sgst_pct` as the quotation's
  defaults (frontend-side convenience, not enforced server-side). Also
  takes an optional `area_ha` — set by the Quick Quotation flow (there's
  no land parcel to read an area from) so the printed paper still shows a
  real area instead of a blank dash.
- `GET /quotations?search=&status=&scheme_file_id=` — `scheme_file_id`
  fetches the quotation(s) generated for one specific filing (used by the
  Farmer Filing wizard's Step 3 to show the already-generated quotation's
  amounts instead of creating a second one on every visit) / `GET
  /quotations/{id}`
- `PUT /quotations/{id}` — recomputes subtotal/CGST/SGST/subsidy/payable
  server-side on every save (client never trusted for totals)
- `GET /quotations/{id}/print` — server-rendered print HTML; shows the
  quotation's scheme name (`quotation.scheme_id`, falling back to the
  linked scheme file's scheme for quotations created before this field
  existed) or "Not set" if neither is present — never a guess. Also shows
  an "AUTHORIZED DEALER" badge with the manufacturing company's name when
  the quotation came from a scheme file that has one set
  (`scheme_file.manufacturing_company_id`); a standalone quotation has no
  known company, so the badge is left off entirely rather than shown
  blank.
- `POST /quotations/{id}/convert-to-invoice`

## Invoices
- `GET /invoices?search=` / `GET /invoices/{id}` / `POST /invoices`
- `GET /invoices/{id}/print`
- Creating/finalizing an invoice posts `stock_movements` (type=out) per
  line item.

## Suppliers / purchases
- `POST /suppliers` / `GET /suppliers?search=`
- `POST /purchases` (creates purchase + items, posts `stock_movements`
  type=in) / `GET /purchases?financial_year=&company_id=`. `items` is the
  shop's own priced catalog lines (feeds the simple stock widget), each
  optionally carrying a `batch_no` — the moment a physical lot's batch
  number gets recorded, right when it comes into stock, on the Purchase
  page's "Products & Batch Numbers" section;
  `component_quantities` is a `{category_code: quantity}` map against the
  nine fixed BIS categories below (feeds Annexure 5A/D/Stock Book) — the
  two are entirely separate concerns on the same bill.
- `GET /purchases/batches?product_id=` — real, already-recorded batch
  numbers, most recent bill first, deduplicated:
  `[{batch_no, total_quantity, allocated_quantity, remaining_quantity}]`.
  Backs the BOQ table's Batch No. picker (never a freely-typed value, so
  a Tax Invoice line can only ever cite a lot that was actually purchased
  in) and shows the picker's "(N left)" label.
  `total_quantity` sums `purchase_items.quantity` for that batch;
  `allocated_quantity` sums `boq_items.quantity` currently citing it
  across every filing (a unit stays "allocated" once put on a BOQ row,
  whether or not that filing's ever actually invoiced -- there's no
  batch-level tracking on `invoice_items` yet); `remaining_quantity` is
  the live difference, never stored, and can go negative (shown as a real
  discrepancy, not clamped) if more has been allocated than purchased.
  `product_id` is optional and scopes both the list and the quantities to
  one product's own purchases/allocations; omitted, every recorded batch
  is returned instead (with quantities counted across all products
  sharing that batch string).
- `GET /purchases/annexure-5a?company_id=&financial_year=` — the Purchase
  Register (Annexure 5A): **one authorised company's** register, opening
  balance (carried or typed) per BIS category + each month's bills + a
  running closing total, computed live from `purchases`/
  `purchase_component_items` on every call (see "Ledger arithmetic" below)
  — never cached, so correcting an old bill moves every later month's
  total automatically. A month with no bills still returns a total
  (`is_nil: true`, closing unchanged from the month before, plus a
  `carry_forward_text` matching the reference form's own banner wording).
  `company_id` is required.
- `GET /purchases/opening-balance?company_id=&financial_year=` — the
  typed-or-carried opening balance per BIS category for one company/year
  (`{quantities: {category_code: qty}, is_explicit}`).
- `PUT /purchases/opening-balance` `{company_id, financial_year, quantities}`
  — types the one figure of the year that's ever hand-entered per
  category; every later month is carried from the month before it,
  automatically.
- `GET /purchases/gstr-filing?company_id=&financial_year=&month=` /
  `PUT /purchases/gstr-filing` `{company_id, financial_year, month,
  gstr3b_filed_on, gstr1_filed_on}` — one row per company per calendar
  month of a financial year, matching the Purchase Register's own
  per-month (not per-bill) filing fields.
- `GET /purchases/annexure-5a/print?company_id=&financial_year=` —
  server-rendered A4-landscape HTML (browser Print/Save-as-PDF, same
  pattern as `papers.py`/`print_templates.py` — never a server-side PDF
  library) of the same figures `annexure-5a` returns, laid out one page
  per financial-year month (12 pages) to match the real government
  Parishisht 5(अ) form exactly — title "परिशिष्ट ५ (अ)", तालुका/जिल्हा
  header fields left blank (the register spans many farmers/villages, so
  there's no single honest value; the shop's own name is filled into
  "वितरकाचे नाव" from Settings), a "{month} निरंकर" banner on a month
  with no bills, Devanagari-numbered rows padded to a minimum of eleven
  (matching the reference form's own row count), and a "महिना अखेर
  शिल्लक" (month-end closing balance) row per category at the bottom of
  each page. Wired to the Purchase page's "Print / PDF — whole year"
  button.
- `GET /purchases/annexure-5a/csv?company_id=&financial_year=` — CSV
  export of the same register: one row per bill (`bill_no`, `bill_date`,
  `supplier`, then one column per BIS category code), built from the
  exact same `purchase_register()` figures as the print view — a CSV can
  never disagree with what's on screen.
- `POST /purchases/annexure-5a/import?company_id=&supplier_id=&financial_year=`
  (multipart form: `file`, a CSV) — bulk-adds historical bills at the
  category-quantity level the register tracks (columns: `bill_no`,
  `bill_date`, and any of the 9 BIS category codes — same shape the CSV
  export produces, so export-then-edit-then-reimport round-trips
  cleanly). Never priced items or stock movements — a CSV of old bills
  has no honest per-line rate to invent; the priced "Add Bill" form is
  still the only way to record those. Every row in one upload shares the
  one `supplier_id` given for the whole batch, since the register itself
  doesn't track supplier per bill. A `bill_no` already on file for that
  company + financial year is skipped, never overwritten, so re-
  uploading the same file (or one with a few new rows appended) is
  always safe. Returns `{created, skipped_duplicates, total_rows}`. 400
  on a malformed CSV (missing `bill_no`/`bill_date` columns, or a
  non-numeric quantity cell, naming the exact row); 404 if `supplier_id`
  doesn't exist.

## Sales
- `GET /sales/annexure-d?company_id=&financial_year=` — the Sales
  Register (Annexure D): per bill, scheme/farmer/village/taluka/area plus
  quantities against the same nine BIS categories (derived from
  `invoice_items` via each product's `component_category`, never
  hand-entered), with a running **TOTAL SALES** that's a year-to-date
  cumulative figure (brought forward from the month before + this
  month's sales), not a monthly one. April always brings forward nil.
  `company_id` is optional here (filters via `scheme_files
  .manufacturing_company_id`); omitting it reports across all companies.
- `GET /sales/annexure-d/print?company_id=&financial_year=` —
  server-rendered print HTML of the same register, one page per
  financial-year month, built directly against a real government
  Parishisht ड PDF the shop owner supplied as a reference: title
  "परिशिष्ट ड", the same तालुका/जिल्हा/वितरकाचे नाव header fields as
  Purchase's print view, a "{month} निरंकर" banner on a month with no
  sales, Devanagari-numbered rows padded to eleven, and a "TOTAL SALES"
  row per page showing that month's year-to-date running total (not a
  monthly figure). "सूक्ष्म सिंचनाखालील क्षेत्र" prints
  `SchemeFile.irrigation_area_ha` — deliberately not the 7/12 parcel
  area, which is a different figure this app always keeps separate (see
  DATABASE_SCHEMA.md).
- `GET /sales/annexure-d/csv?company_id=&financial_year=` — CSV export
  of the same register: one row per invoice (invoice number, date,
  farmer, village, taluka, area, amount, then the 9 BIS category
  quantities), from the exact same `sales_register()` figures as the
  print view. No import counterpart — an invoice is only ever created
  through the real quotation → convert-to-invoice flow (numbering, GST,
  stock-out), never bulk-loaded from a spreadsheet.

## Stock
- `GET /stock` (current balance per product, from `stock_movements` —
  unrelated to the Stock Book below, used by the simple stock/low-stock
  widgets)
- `GET /stock/book?company_id=&financial_year=` — the Stock Book: one
  authorised company's goods-in bills (from the Purchase Register),
  goods-out bills (from the Sales Register) and a derived closing balance
  per category, entirely computed — nothing is typed on this endpoint.
  The three sprinkler BIS categories collapse into one merged
  `sprinkler_set` column here, matching the reference app's own Stock
  Book (Purchase/Sales keep them separate). This is the one place the
  Purchase and Sales registers are checked against each other.
- `GET /stock/book/print?company_id=&financial_year=` —
  server-rendered print HTML of the Stock Book (opening/closing balance
  rows plus every purchase and sale bill), fully Marathi-labelled
  ("साठा नोंदवही", "आवक माल — खरेदी", "जावक माल — विक्री"). Stays a
  single page, not paginated per month like Purchase/Sales — there's no
  government Parishisht form for the Stock Book specifically (see
  REFERENCE_ANALYSIS.md section 9) and its on-screen page has no month
  tabs either.
- `GET /stock/book/csv?company_id=&financial_year=` — CSV export of the
  Stock Book's balance table: two rows (Opening balance, Closing
  balance) with one column per category, from the exact same
  `stock_book()` figures the print view uses. No import — a stock
  balance is always a live-computed figure (opening + purchases - sales),
  never something typed in directly.
- `GET /stock/ledger?product_id=&financial_year=` — raw append-only
  movement history for one product (current-stock/low-stock widgets)
- `GET /stock/low` (below reorder threshold)

## The nine fixed BIS component categories

Defined once in `app/services/bis_categories.py`, copied verbatim (codes,
BIS standard numbers, grouping) from the real government Parishisht
5(अ)/ड forms and the reference application's own screens — never derived
from this shop's own arbitrary product catalog:

PVC pipe · Lateral (BIS 12786) · Emitter online (BIS 13487) · Emitter
inline (BIS 13488) · Filter (BIS 12785) · Dripper — grouped as "Drip
irrigation component" — and Sprinkler pipe polyethylene (BIS 14151
Part-I) · Sprinkler pipe QCPP (BIS 14151 Part-II) · Rotating sprinkler
nozzle (BIS 12232) — grouped as "Sprinkler irrigation component".

A catalog `ProductCategory` maps to one of these via its
`component_category` field only where the correspondence is honest (seed
data maps "Pipe"→`pvc_pipe`, "Lateral"→`lateral`,
"Filter"/"Sand Filter"→`filter`); everything else is left unmapped rather
than guessed, so Sales quantities for Dripper/Emitter/Sprinkler stay
honestly nil until the shop's own catalog actually stocks those items.

## Ledger arithmetic (Purchase Register / Sales Register / Stock Book)

All three endpoints above are computed fresh on every request from
`purchases`/`purchase_component_items`/`invoice_items` rows in
`app/services/ledger.py` — nothing is materialized or cached, so editing
an old purchase or invoice changes every later month's numbers
automatically, with nothing to go stale:

- **Purchase**: a month's Total = that month's opening (the previous
  month's Total) + that month's own bills. Only one figure a year is ever
  typed per company/category (`component_opening_balances`); every later
  month's opening is just carried forward.
- **Sales**: TOTAL SALES is a running year-to-date figure, not a monthly
  one — brought forward from the month before, plus this month's sales.
  It starts at nil every April; nothing is typed here at all, it's derived
  from invoices.
- **Stock Book**: never typed. Balance = opening stock + everything
  purchased so far this year − everything sold so far this year.
- **Opening balance carry-forward across years**: if no explicit figure
  was typed for a financial year, it's computed as the previous
  financial year's own closing balance (recursively, capped at 25 years
  back), or 0 if that year had no purchase/sale activity and no explicit
  figure either.

## Schemes
- `GET /schemes` / `GET /schemes/{id}/dashboard` — stats, pipeline stage
  counts, by-village/by-crop breakdown
- `GET /schemes/{id}/settings` / `PUT /schemes/{id}/settings`
- `GET /schemes/{id}/subsidy-rates` / `POST /schemes/{id}/subsidy-rates`
  `{revision_label, sc_st_pct, small_farmer_pct, other_pct,
  small_farmer_threshold_ha, effective_from}` — adds a new revision, never
  edits an existing one; the new row becomes `is_active` and the previous
  active one is retired (not deleted — an old file keeps printing the
  figures it was actually claimed under). 404s for an unknown scheme,
  422s if a required percentage is missing — this shop never guesses a
  government rate, so the Scheme Settings page's "Add subsidy rate" form
  is the only way one enters the system, deliberately with no suggested
  default. Scoped to whichever scheme the operator picks on that page's
  own dropdown (not hardcoded to PoCRA).

## Manufacturing companies
- `GET /manufacturing-companies` / `POST /manufacturing-companies` /
  `PUT /manufacturing-companies/{id}` `{name,
  technical_representative_name, cml_pipe, cml_lateral, cml_filter,
  gstin, address}` — the technical representative prints on Annexure 5/6;
  the three CML numbers back the BOQ table's CML No. auto-suggestion (see
  "BOQ / material list"). All fields but `name` are optional and print/
  suggest as a blank line rather than a guess when unset. Managed from
  Scheme Settings' "Manufacturing Companies" card.

## Reports
- `GET /reports/sales?date_from=&date_to=&format=` — one row per invoice
  (invoice number, date, farmer name, total), `date_from`/`date_to` are
  both inclusive ISO dates (`YYYY-MM-DD`) filtering `Invoice.date`.
- `GET /reports/purchase?date_from=&date_to=&format=` — one row per
  purchase bill (bill no, date, supplier name, total), filtering
  `Purchase.bill_date`.
- `GET /reports/quotations?status=&date_from=&date_to=&format=` — one
  row per quotation (number, date, status, grand total), filtering
  `Quotation.date`.
- `GET /reports/stock?format=` — current balance per product (no date
  range — it's a live snapshot, not a per-record history).
- `GET /reports/farmers?village_id=&format=` — one row per farmer (no
  date range — a farmer record has no "issued on" date the way a
  bill/invoice/quotation does).
- `GET /reports/scheme?scheme_id=` / `GET /reports/design-materials?design_id=`
  — unchanged, no `format` support (not tabular in the same row-per-record
  shape as the five above).
- `format` is `json` (default), `csv` (download, `Content-Disposition:
  attachment`) or `print` (server-rendered browser Print-to-PDF HTML,
  same pattern as `papers.py`/`register_print.py` — never a server-side
  PDF library; the `print` view's subtitle shows the date range only when
  one was actually given). The Reports page's date pickers and Print/PDF
  buttons are per-report — only Sales/Purchase/Quotations get a
  date-range UI, all five get Print/PDF.
- Not built: an `xlsx` format, and pagination on these endpoints — a
  report is a single bounded pull (typically scoped by financial year or
  a chosen date range already), not a browsing list.

## Settings
- `GET /settings` / `PUT /settings`
- `PUT /settings/ui-language` — persists the shop-wide default language

All list endpoints are paginated (`?page=&page_size=`, default 25) and
support `?search=` where a human would plausibly search (name, mobile,
village, gat/survey no., file number, quotation/invoice number) per
Section 43.
