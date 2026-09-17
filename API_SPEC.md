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
- `POST /farmers/{id}/documents` (multipart) / `GET /farmers/{id}/documents`
  / `DELETE /documents/{id}`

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

## Products / catalog
- `GET /products?category=` / `POST /products` / `PUT /products/{id}`
- `GET /products/categories`

## Quotations
- `POST /quotations` (from a scheme_file, or standalone)
- `GET /quotations?search=&status=` / `GET /quotations/{id}`
- `PUT /quotations/{id}` — recomputes subtotal/CGST/SGST/subsidy/payable
  server-side on every save (client never trusted for totals)
- `GET /quotations/{id}/print` — server-rendered print HTML
- `POST /quotations/{id}/convert-to-invoice`

## Invoices
- `GET /invoices?search=` / `GET /invoices/{id}` / `POST /invoices`
- `GET /invoices/{id}/print`
- Creating/finalizing an invoice posts `stock_movements` (type=out) per
  line item.

## Suppliers / purchases
- `POST /suppliers` / `GET /suppliers?search=`
- `POST /purchases` (creates purchase + items, posts `stock_movements`
  type=in) / `GET /purchases?financial_year=&company_id=`
- `GET /purchases/annexure-5a?company_id=&financial_year=` — the Purchase
  Register: per product, opening balance (carried or typed) + each
  month's bills + a running closing total, computed live from `purchases`
  on every call (see "Ledger arithmetic" below) — never cached, so
  correcting an old bill moves every later month's total automatically. A
  month with no bills still returns a total (`is_nil: true`, closing
  unchanged from the month before).
- `GET /purchases/opening-balance?product_id=&financial_year=` — the
  single typed-or-carried opening balance for one product/year
  (`{quantity, is_explicit}`).
- `PUT /purchases/opening-balance` `{product_id, financial_year, quantity}`
  — types the one figure of the year that's ever hand-entered; every
  later month is carried from the month before it, automatically.

## Sales
- `GET /sales/annexure-d?financial_year=` — the Sales Register: per bill,
  farmer/village/taluka/scheme/area plus per-product quantities, with a
  running **TOTAL SALES** that's a year-to-date cumulative figure (brought
  forward from the month before + this month's sales), not a monthly one.
  April always brings forward nil. Derived from `invoices`/`scheme_files`,
  never hand-entered.

## Stock
- `GET /stock` (current balance per product, from `stock_movements`)
- `GET /stock/book?company_id=&financial_year=` — the Stock Book: per
  product per month, goods in (from the Purchase Register) minus goods out
  (from the Sales Register) against the same opening balance, entirely
  derived — nothing is typed on this endpoint. This is the one place the
  Purchase and Sales registers are checked against each other.
- `GET /stock/ledger?product_id=&financial_year=` — raw append-only
  movement history for one product (current-stock/low-stock widgets)
- `GET /stock/low` (below reorder threshold)

## Ledger arithmetic (Purchase Register / Sales Register / Stock Book)

All three endpoints above are computed fresh on every request from
`purchases`/`invoices` rows in `app/services/ledger.py` — nothing is
materialized or cached, so editing an old purchase or invoice changes
every later month's numbers automatically, with nothing to go stale:

- **Purchase**: a month's Total = that month's opening (the previous
  month's Total) + that month's own bills. Only one figure a year is ever
  typed (`stock_opening_balances`); every later month's opening is just
  carried forward.
- **Sales**: TOTAL SALES is a running year-to-date figure, not a monthly
  one — brought forward from the month before, plus this month's sales.
  It starts at nil every April; nothing is typed here at all, it's derived
  from invoices.
- **Stock Book**: never typed. Balance = opening stock + everything
  purchased so far this year − everything sold so far this year.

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
