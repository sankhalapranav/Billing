# API Spec — Pushkar Irrigation

Base path `/api`. JSON in/out. Errors: `{"detail": "human message"}` with
appropriate HTTP status — government-link/geometry failures always return
a structured, user-safe message (Section 37), never a raw traceback.

## Locations
- `GET /locations/districts`
- `GET /locations/talukas?district_id=`
- `GET /locations/villages?taluka_id=`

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
  list
- `POST /scheme-files/{id}/presanction` (multipart form:
  `presanction_number`, `presanction_date`, optional `file`) — records
  pre-sanction, sets `status="presanction_received"`, and if a letter file
  is attached, saves it as a `farmer_documents` row
  (`doc_type="presanction_letter"`) scoped to this scheme file. The
  response (`SchemeFileOut`) includes live-computed
  `presanction_valid_until` (30 days from `presanction_date`) and
  `presanction_days_remaining` (negative once expired) — neither is
  stored, both are recomputed on every read.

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
  spacing are set (DESIGN_ENGINE.md "Two independent sizing paths").
- `POST /scheme-files/{id}/boq/use-calculated` — copies the polygon-based
  design engine's suggested quantities into the editable BOQ rows ("Use
  calculated counts") — requires the field to have been marked on the map
  and a design generated first.
- Each BOQ row's `batch_no`/`cml_no` (see DATABASE_SCHEMA.md) print as
  the बॅच नं./सीएमएल नं. columns on the Tax Invoice paper
  (`GET /scheme-files/{id}/papers/tax-invoice`) — a Quotation's own line
  items never carry either.

## Products / catalog
- `GET /products?category=` / `POST /products` / `PUT /products/{id}`
- `GET /products/categories`

## Quotations
- `POST /quotations` (from a scheme_file, or standalone) — takes both
  `scheme_file_id` (nullable) and `scheme_id` (nullable). A quotation
  created from a scheme file gets its scheme via that file and
  `scheme_id` should be set to the same file's `scheme_id` for
  consistency; a standalone quotation (no scheme file at all) can declare
  its own `scheme_id` directly, so a walk-in quote can say "this is a
  PoCRA quote" or "this is a PMKSY quote" without needing a full farmer
  filing record. Picking a scheme with a `SchemeSettings` row also
  suggests that scheme's `cgst_pct`/`sgst_pct` as the quotation's
  defaults (frontend-side convenience, not enforced server-side).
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
  numbers (`[{batch_no}]`), most recent bill first, deduplicated. Backs
  the BOQ table's Batch No. picker (never a freely-typed value, so a Tax
  Invoice line can only ever cite a lot that was actually purchased in).
  `product_id` is optional and, since BOQ rows don't yet link to a
  catalog product (see "BOQ / material list" above), usually omitted —
  every recorded batch is then returned rather than an empty,
  over-scoped list.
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
- `POST /schemes/{id}/subsidy-rates` (adds a new revision, never edits)

## Reports
- `GET /reports/sales?from=&to=`
- `GET /reports/purchase?from=&to=&supplier_id=`
- `GET /reports/stock`
- `GET /reports/farmers?village_id=`
- `GET /reports/quotations?status=`
- `GET /reports/scheme?scheme_id=`
- `GET /reports/design-materials?design_id=`
- Each accepts `?format=csv|xlsx|pdf`

## Settings
- `GET /settings` / `PUT /settings`
- `PUT /settings/ui-language` — persists the shop-wide default language

All list endpoints are paginated (`?page=&page_size=`, default 25) and
support `?search=` where a human would plausibly search (name, mobile,
village, gat/survey no., file number, quotation/invoice number) per
Section 43.
