# Test Report — Pushkar Irrigation

Honest account of what was actually run, when, and what it proved. No
claim below is made without the command/output that backs it.

## 1. Backend: automated end-to-end test

`backend/tests/test_reference_numbers.py`, run via `pytest`, exercises
the full backend through the real FastAPI app (not internal function
calls) for the exact test case in the master specification and the
reference recording:

village kekatnibhora → taluka Jamner → district Jalgaon → Gat 152/2 →
7/12 area 1.21 ha → crop Cotton → spacing 1.2×0.6 m → scheme PoCRA.

It asserts, against the numbers actually shown in the reference
recording (see `REFERENCE_ANALYSIS.md` "Validated formulas"):

| Check | Reference value | Assertion |
|---|---|---|
| 7/12 area preserved after marking corners | 1.21 ha | unchanged, stored separately from map area |
| Map-derived area (from 4 corners) | 1.21 ha | within 0.01 ha |
| Side lengths from corners | 142 m / 85 m | matches to the metre |
| Suggested lateral length | 10,083 m | within 1 m |
| Estimated plants | 16,806 | exact |
| Estimated drippers | 16,805 | exact |
| Quotation subtotal | ₹1,50,393.50 | within ₹0.05 |
| Quotation grand total (incl. 2.5%+2.5% GST) | ₹1,57,913.18 | within ₹0.05 |
| Subsidy at 80% | ₹1,26,330.54 | within ₹0.05 |
| Farmer payable | ₹31,582.64 | within ₹0.05 |
| Quotation print view renders | — | HTTP 200, contains "QUOTATION" |
| Convert to invoice | — | returns an invoice number |
| Purchase → stock balance | 500 units | exact |

Run:
```
cd backend && python3 -m pytest tests/ -q
```
Result at last run: **48 passed** (this file plus pipe-lookup, papers,
ledger, quotation-scheme, pre-sanction, purchase-batch, subsidy-rate,
manufacturing-company and auth tests added later — see §4a through §4h).

## 2. Backend: module-level validation

Before wiring the API, `app/services/design_engine.py` and
`app/services/quotation_engine.py` were validated in isolation against
the reference recording's numbers (this is what led to documenting the
formulas in `DESIGN_ENGINE.md`):

- `generate_design()` on a 142.009 × 85.206 m rectangle at 1.2 m row /
  0.6 m plant spacing produced `suggested_lateral_length_m = 10083.35`,
  `estimated_plants = 16806`, `estimated_drippers = 16805` — all exact
  matches.
- `compute_totals()` on the reference recording's own five priced line
  items reproduced its printed subtotal/CGST/SGST/grand total/subsidy/
  farmer-payable to within rounding.

## 3. Frontend: TypeScript build

```
cd frontend && npx tsc --noEmit -p tsconfig.app.json   # no errors
cd frontend && npm run build                            # succeeds, see below
```
Output: `dist/index.html`, `dist/assets/index-*.css` (19.8 kB),
`dist/assets/index-*.js` (571 kB / 168.5 kB gzipped). Vite warns about
chunk size (>500 kB) — noted, not yet addressed (see "Known gaps" below).

## 4. Full-stack browser test (Playwright against live servers)

Backend (`uvicorn`, port 8000) and frontend (`vite dev`, port 5173) were
started for real, then driven with headless Chromium (Playwright) —
not a mock, the actual rendered app. Screenshots were captured at each
step and reviewed.

Steps actually driven and confirmed by screenshot + DOM assertions:

1. Dashboard loads in Marathi by default (सidebar, stat cards, quick
   actions all in Marathi) — confirms the bilingual default.
2. Clicking **English** switches every visible label instantly, sidebar
   included.
3. **Farmer Filing → New**: filled farmer name/mobile, opened "Land /
   Farm Details," confirmed all 4 government-record buttons are present,
   filled Gat No./7/12 area/crop/area, clicked **Continue** — file was
   created and the wizard advanced to Step 2 with the new file number in
   the header.
4. **Step 2**: typed the field's 4 corner lat/lons directly (the map's
   satellite tiles don't load in this sandbox — no outbound access to
   Esri's tile server from this build environment; the map container,
   click handling, and coordinate wiring were exercised, but a live
   internet connection is needed to visually confirm imagery, which is
   an environment constraint, not an application bug), clicked **Save**,
   then **Generate Design**.
5. The generated stats matched the automated test exactly: *Suggested
   Lateral 10083 m, Estimated Plants 16806, Number of Drippers 16805,
   Laterals 213* — and the SVG schematic rendered visibly (teal laterals,
   dashed dark-green submains).
6. **Use calculated counts** populated the Fixed Cost / PVC Fittings BOQ
   table with real quantities (Sub Main Line 85.2 m, Lateral 10083.4 m,
   Grommet & Take Off / End Cap / Joiner 213 each) — confirmed via the
   rendered `<input>` values in the screenshot, not just the API
   response.
7. Advanced to **Step 3 — Review & Papers**; clicked **New Quotation →**;
   the quotation screen opened pre-filled with all 9 BOQ line items and
   the correct numbering (`PSH/2026-27/0001`).
8. Opened the quotation's **Preview / Print** view directly (the same
   URL a "Print" click opens): the A4 layout rendered with the ॥ अर्हम् ॥
   header, shop name/address from seeded Settings, the farmer/crop/area
   block, the full line-item table, and the GST/subsidy/total block —
   confirming Section 23's "must actually work, not a broken popup"
   requirement.
9. Opened the printable **drip design drawing** directly: farmer/village/
   gat/area/crop/scale table, the laterals-and-submains SVG (this caught
   and fixed a real bug — the SVG's Y-axis flip wasn't matched by its
   viewBox, so the first version rendered a blank drawing; fixed and
   re-verified by screenshot).
10. `console --errors` equivalent (Playwright `pageerror`/console
    listener) showed **zero JavaScript errors** at every step above; the
    only console noise was `ERR_TUNNEL_CONNECTION_FAILED` for the Esri/
    OpenStreetMap tile requests, which is the sandbox's lack of outbound
    network access, not an application error.

Screenshots from this run are not committed to the repository (they're
build-verification artifacts, not application assets); the steps above
are reproducible by running the app per `README.md` and following
`USER_GUIDE.md` §1–4 with the test farmer's data.

## 4a. Scheme papers (Annexure 5/6/7 + Tax Invoice)

`backend/tests/test_papers.py`, run via `pytest` against the real FastAPI
app, builds the same test farmer/parcel/design/BOQ and asserts on the
rendered HTML of each document (after collapsing whitespace, since the
Marathi source text wraps across lines):

- Annexure 6 contains the farmer name, area, and design-derived plant/
  dripper counts and BOQ valve quantities.
- Annexure 5 contains the scheme name and crop.
- Annexure 7 contains all 13 undertaking clauses and the farmer identity
  number.
- The Tax Invoice contains the BOQ rows (falls back through
  Invoice → Quotation → raw BOQ with rate 0, matching whichever exists).
- The combined `/papers/all` document contains all four.
- A manufacturing company with no technical representative set prints a
  blank line for that field rather than a guess or placeholder text.

Run: `cd backend && python3 -m pytest tests/ -q` → **10 passed** (includes
the 4 tests above plus the pre-existing reference-numbers and pipe-lookup
tests).

Separately, a full browser flow (headless Chromium via Playwright,
against the real dev servers) drove: filling the wizard through Step 3,
confirming the Papers panel renders with "All papers" plus one button
per document, clicking "All papers" and confirming the opened tab's text
contains all four documents' Marathi headers (`परिशिष्ट - ६`,
`परिशिष्ट ५`, `परिशिष्ट -७`, `TAX INVOICE`), then creating a quotation
from the generated BOQ and clicking **Convert to Invoice** — confirming
the combined papers document opens automatically in a new tab (not
blocked as a popup, since it's opened synchronously inside the click
handler) with the same four documents present. Zero console errors were
observed throughout. Screenshots from this run are not committed, for
the same reason as section 4's.

## 4b. Purchase Register (Annexure 5A), Sales Register (Annexure D), Stock Book

The shop owner supplied a screen recording of the real reference
application's own Purchase/Sales/Stock Book screens
(`Recording_2026-09-18_114718.mp4`, reviewed via extracted frames — see
git history for the analysis) alongside a real blank government
Parishisht 5(अ) form opened in the same recording. That superseded an
earlier, less accurate first pass at this feature (a generic per-catalog-
product ledger with no company scoping), which was fully replaced by the
company-scoped, fixed-BIS-category design described in `API_SPEC.md`.

`backend/tests/test_ledger.py`, run via `pytest` against the real FastAPI
app, exercises `app/services/ledger.py` end to end (6 tests, each using a
dedicated company — and, where relevant, a catalog product tied to a real
`component_category` — so bills posted by one test can never leak into
another's carry-forward math):

| Test | Proves |
|---|---|
| `test_purchase_register_carries_opening_balance_month_to_month_and_marks_nil` | A month's Total = that month's opening + that month's bills; May (no bills) still shows a total, unchanged from April's closing, marked `is_nil`, with a `carry_forward_text` naming the carried figure |
| `test_correcting_an_earlier_bill_moves_every_later_balance` | Editing an already-posted bill's category quantity directly in the DB changes every later month's opening/closing the next time the register is fetched — nothing is cached |
| `test_sales_register_total_is_cumulative_not_monthly_and_april_starts_nil` | TOTAL SALES is brought-forward + this month (year-to-date) in both quantity and amount, not a monthly figure; April's brought-forward is always 0 |
| `test_stock_book_is_fully_derived_and_reconciles_purchase_and_sales` | Stock Book balance = opening + cumulative purchases − cumulative sales, matching the same purchase/sale bills exactly, with the raw bill lists (`purchase_bills`/`sales_bills`) present for the goods-in/goods-out panels |
| `test_stock_book_merges_the_three_sprinkler_columns_into_one` | The Stock Book's `sprinkler_set` category sums the three separate Purchase/Sales sprinkler BIS columns, matching the reference app's own merged Stock Book column |
| `test_opening_balance_auto_carries_from_previous_financial_year_when_not_typed` | A financial year with nothing typed for a company/category carries its opening balance from the previous year's own computed closing balance, not zero |
| `test_carry_forward_text_reads_nothing_for_a_truly_nil_month` | A month whose carried-forward balance is genuinely all-zero reads "nothing" in the banner text, matching the reference form's own wording |

Run: `cd backend && python3 -m pytest tests/ -q` → **17 passed**.

Separately, a full browser flow (headless Chromium via Playwright, against
real dev servers with a freshly seeded database) drove: selecting an
Authorised Company on `/purchase` and confirming the exact reference
layout renders (ANNEXURE 5(A) header, month tabs each with a Nil badge,
CARRY-FORWARD banner, "Drip irrigation component"/"Sprinkler irrigation
component" grouped column headers, Opening balance row, Balance register
table, "How it adds up" notes verbatim); adding a real bill with PVC
pipe/Lateral quantities and confirming it appears in the table and the
Balance register carries it forward through every later nil month;
clicking the May tab and confirming the carry-forward banner reads
"April closing → May opening: PVC pipe …"; setting an explicit opening
balance for Filter and confirming it's reflected immediately; visiting
`/sales` with the same company selected and confirming the SOLD TO DATE
banner, Total sales/Grand total rows, Stock position panel (correctly
showing the same PVC pipe/Lateral/Filter balances set on the Purchase
page) and "How it adds up" notes all render; visiting the Stock Book
section on `/stock-register` and confirming the goods-in/goods-out/stock-
left three-panel table renders with the posted bill under goods-in, the
"Opening stock 2026-27" row, and the footer note verbatim. Zero console
errors were observed throughout. Screenshots from this run are not
committed, for the same reason as section 4's.

## 4c. PMKSY (Per Drop More Crop) enabled as a second scheme

The shop owner supplied a real MahaDBT-generated Annexure 5/6/7 + tax
invoice set for PMKSY (`DBT-scheme.pdf`), which surfaced a real bug: the
papers renderer had PoCRA's scheme name hardcoded into Annexure 5's
template text (`app/services/papers.py`), so every file printed "नानाजी
देशमुख कृषि संजीवनी प्रकल्प" regardless of which scheme it was actually
filed under. Fixed by resolving the file's own `Scheme` row and
substituting its name dynamically. It also surfaced that the Farmer
Filing wizard had no scheme picker at all — `scheme_id` silently always
fell back to whichever scheme had `is_built = true`, so a second built
scheme could never actually be selected. A "Scheme" field was added to
Step 1 (Field and Crop card).

`backend/tests/test_papers.py::test_annexure_5_uses_the_actual_scheme_not_a_hardcoded_one`
builds a file under PMKSY and asserts Annexure 5 contains PMKSY's own
name (transcribed verbatim, anusvara-normalized, from the reference PDF)
and does **not** contain PoCRA's — a regression guard against the bug
above reappearing. Run: `cd backend && python3 -m pytest tests/ -q` →
**18 passed**.

A full browser flow (headless Chromium via Playwright, against real dev
servers with a freshly seeded database) confirmed: the Scheme Dashboard
lists PMKSY without the "not set up yet" badge; the Farmer Filing
wizard's new Scheme dropdown lists all three schemes, with RKVY correctly
still marked "(not set up yet)"; picking PMKSY and completing a file
through to Step 3 works end to end (design generation, BOQ, quotation);
and the printed papers show PMKSY's real Marathi name, not PoCRA's. Zero
console errors were observed. Screenshots from this run are not
committed, for the same reason as section 4's.

`SchemeSubsidyRate` was deliberately **not** seeded for PMKSY — the
government pages that would confirm the current category-by-category
subsidy percentages (`mahadbt.maharashtra.gov.in` and its Google-Translate
mirror) are network-blocked from this build environment (`EGRESS_BLOCKED`
via both direct fetch and the translate.goog proxy), and a rough web
search summary ("45–55%, small farmers higher") isn't precise enough to
hardcode as a calculation a farmer's actual subsidy depends on. The
`scheme_files.py` router already handles a scheme with no active subsidy
rate gracefully (`subsidy_rate_id` stays `null`), so this doesn't block
using PMKSY — the operator just enters the subsidy % by hand on the
quotation, same as the BOQ-rate gap already documented.

## 4d. Quotations can declare their own scheme (PoCRA or PMKSY)

Enabling PMKSY (§4c) surfaced a second gap: a standalone quotation
(`/quotations/new` — not drafted from a farmer filing) had no scheme
association at all, so there was no way to say "this walk-in quote is a
PMKSY quote" versus PoCRA. Added `quotations.scheme_id` (nullable FK,
independent of `scheme_file_id`) plus a "Scheme" dropdown on the
Quotation page, disabled and showing the correct value when the
quotation came from a scheme file (its scheme is fixed by that file),
editable for a standalone one. Picking a scheme also suggests that
scheme's CGST/SGST from `SchemeSettings` as the quotation's tax-rate
defaults, only for a not-yet-saved quotation.

`backend/tests/test_quotation_scheme.py` (2 tests): a standalone
quotation created with `scheme_id` set to PMKSY round-trips through
create/fetch and prints PMKSY's real name on the quotation PDF; one
created with no scheme at all prints "Scheme: Not set" rather than
guessing or silently defaulting to PoCRA. Run: `cd backend && python3 -m
pytest tests/ -q` → **20 passed**.

A full browser flow (headless Chromium via Playwright) confirmed: the
standalone New Quotation form shows the same three-scheme dropdown as
the Farmer Filing wizard (RKVY marked "(not set up yet)"); picking PMKSY
auto-fills CGST/SGST from its `SchemeSettings` (2.5% each, matching the
reference tax invoice); and the printed quotation shows "Scheme:
Pradhan Mantri Krishi Sinchayee Yojana — Per Drop More Crop" in its
header. Zero console errors were observed. Screenshots from this run are
not committed, for the same reason as section 4's.

## 4e. Papers fixes (FY format, Tax Invoice GST/header) + pre-sanction workflow

The shop owner tested the live app themselves and supplied its actual
generated output (`Papers___PMKSY_2026_001.pdf`), which surfaced four real
defects plus a missing workflow step:

- **Financial year printed as just "2026"** instead of "2026-27".
  `_context()` in `app/services/papers.py` was deriving a single
  `fy_start_year` and formatting from that; fixed to pass through the
  scheme file's own `financial_year` string (already stored correctly as
  `"2026-27"`) unchanged.
- **CGST/SGST printed as 0.00 on the Tax Invoice** even when the BOQ
  subtotal was nonzero. `render_tax_invoice_marathi` computed the subtotal
  from the file's own `BoqItem` rows but only pulled `cgst`/`sgst` from an
  `Invoice` or `Quotation` row if one already existed — printing a
  hardcoded 0 otherwise. This happens whenever the Tax Invoice paper is
  printed directly from the BOQ, before a Quotation→Invoice conversion.
  Fixed to fall back to the scheme's own `SchemeSettings.cgst_pct`/
  `sgst_pct` against the real subtotal in that case, with the GST
  percentage labels themselves now rendered dynamically
  (`सी.जी.एस.टी. ({pct}%)`) instead of a hardcoded "2.5%" that could
  silently mismatch the actual number below it.
- **Tax Invoice was missing the shop's own header** — shop name, GSTIN,
  and mobile number, so the printed invoice didn't identify who issued
  it. Added a header block sourced from `Settings` (`shop_name`, `gstin`,
  `mobile`), plus an invoice date resolved from `Invoice.date` →
  `Quotation.date` → `scheme_file.bill_date`, whichever is set.
- **Witness name and date fields "not showing"** — investigated and
  confirmed this was **not** a code bug: `witness1_name`,
  `witness1_village`, `witness2_name`, `witness2_village`,
  `application_date`, and `completion_date` were already modeled, already
  had inputs in Step 3's "Numbers & Dates" card, and were already read
  correctly by the Annexure 5/7 templates. The blank output in the
  supplied PDF was simply because that test filing had never had these
  fields filled in. Added
  `backend/tests/test_papers.py::test_witness_and_date_fields_substitute_when_set`
  as a regression guard (asserts all six fields appear correctly in
  Annexure 5/7 once set) rather than making speculative changes.

The missing workflow step: the real process is Tax Invoice generation
happens *after* pre-sanction is approved, and once a pre-sanction letter
arrives it needs to be kept against that farmer's specific filing, the
filing's status needs to reflect it, and the office needs to see how many
of the 30 valid days are left before it lapses. None of this was tracked
anywhere. Added:

- `farmer_documents.scheme_file_id` (nullable FK) so a document can be
  scoped to one specific filing rather than only ever the farmer in
  general — a farmer can have more than one filing over the years.
- `POST /scheme-files/{id}/presanction` (multipart: number, date,
  optional letter file) — stamps `presanction_number`/`presanction_date`,
  sets `status="presanction_received"` (an existing `STATUS_STAGES` value
  that was never actually reachable before), and saves an attached letter
  as a `farmer_documents` row against this filing.
- `SchemeFileOut.presanction_valid_until` /
  `.presanction_days_remaining` — computed live on every read (30 days
  from `presanction_date`, going negative once expired), never stored,
  matching this app's existing rule against caching figures that can
  drift (balances, areas).
- A `PresanctionPanel` card in the Farmer Filing wizard's Step 3, showing
  a color-coded countdown badge (teal → amber at ≤7 days → red once
  expired) and the recording form.
- A soft warning (not a hard block, since the intent wasn't fully certain
  either way) on Convert-to-Invoice when no pre-sanction is on file yet.

`backend/tests/test_presanction.py` (4 tests): no countdown before
pre-sanction is recorded; recording it sets status and a 30-day countdown;
the countdown goes negative past day 30; an uploaded letter is saved
against the correct scheme file and stays separate from another filing by
the same farmer. `backend/tests/test_papers.py` gained 2 more tests: the
FY-string passthrough (covered incidentally by existing paper tests) and
`test_tax_invoice_shows_shop_header_and_computes_gst_without_a_quotation`
(asserts shop name/mobile appear, GST labels are dynamic, and the CGST
value is not "0.00" for a BOQ with a real nonzero rate). Run:
`cd backend && python3 -m pytest tests/ -q` → **26 passed**.

A full browser flow (headless Chromium via Playwright) confirmed: the
Step 3 Pre-sanction card shows "Record pre-sanction" before anything is
saved; entering a number and today's date and submitting flips it to a
"Pre-sanction approved · 30 days remaining" badge and relabels the button
"Update pre-sanction"; the Scheme Dashboard's stage counts (already
generic, no dashboard code changes needed) now show a real
`presanction_received` count. Zero console errors were observed.
Screenshots from this run are not committed, for the same reason as
section 4's.

## 4f. Farmer Filing Step 3 now shows the quotation-before-invoice order

Follow-up feedback: "when we added farmer to list there should be
quotation generated first, amount should be shown, total amount subsidy
less, and then tax invoice" -- i.e. the real workflow order (generate the
quotation, see its subtotal -> GST -> grand total -> subsidy-deducted
farmer-payable amount, *then* move on to pre-sanction and the Tax
Invoice) wasn't visible in the UI. The "New Quotation" card in Step 3 was
just a bare button below Documents/near Papers, with no amount shown
until you navigated away to the Quotation page, and clicking it twice
created a second quotation for the same filing (no way to see whether
one already existed).

Fixed:
- `GET /quotations` gained an optional `scheme_file_id` filter
  (`app/routers/quotations.py`) so a filing's own quotation can be looked
  up rather than guessed or duplicated.
- The Quotation card moved to right after "Company and Dealer" (before
  Pre-sanction), and now fetches this filing's quotation on entering Step
  3. Once one exists, it shows the real, server-computed Subtotal / CGST
  / SGST / Grand Total / Subsidy (shown as a deduction) / Farmer Payable
  -- the exact `subtotal -> grand_total -> subsidy -> farmer_payable`
  chain `services/quotation_engine.py` already computed -- plus
  Open/Print actions, instead of a bare button. Re-entering the step
  re-fetches and shows the same quotation rather than creating a
  duplicate.
- Before a quotation exists, the card shows a plain (GST/subsidy-free)
  running subtotal from the current material list, and the "Generate
  Quotation" button, with copy stating the order explicitly ("Generate
  this first, then record pre-sanction below, then issue the Tax
  Invoice").
- The quotation summary's own footnote now says the Tax Invoice is
  issued from this quotation after pre-sanction is recorded, pointing at
  the Pre-sanction card directly below it.

No new backend tests were needed -- `_recompute_and_save` /
`compute_totals` (subsidy-deducted totals) already had coverage; this
was purely a UI-ordering and duplicate-avoidance fix. Verified with a
full Playwright run against live servers: Step 3's card order is Company
& Dealer -> New Quotation -> Pre-sanction -> Numbers & Dates -> Still to
Complete -> Documents -> Papers; generating a quotation shows all six
amount rows immediately in place; leaving Step 3 and coming back shows
the same quotation (no duplicate created). Zero console errors. Run:
`cd backend && python3 -m pytest tests/ -q` -> **26 passed** (unchanged,
no new tests needed for this pass).

## 4g. Batch No. / CML No. on the Tax Invoice, batch capture at stock-in, and an "AUTHORIZED DEALER" badge

Follow-up feedback, worked out against the reference Tax Invoice layout
(REFERENCE_ANALYSIS.md §3, which lists बॅच नं. / सीएमएल नं. as real line-item
columns and a header badge "AUTHORIZED DEALER"): the Tax Invoice's Batch
No./CML No. columns already existed in the template and `BoqItem` already
had `batch_no`/`cml_no` columns, but the renderer always printed them
blank, there was no UI to set them, and the badge never showed which
company was the actual authorized dealer. Separately, batch numbers need
to originate somewhere real -- at the moment stock is purchased in -- not
be invented per invoice, and Purchase.tsx's Add Bill form had no
per-product line-item entry at all (only the 9 fixed BIS-category
totals), so `purchase_items` -- and therefore `stock_movements` --  was
never actually populated by any UI action, a latent gap surfaced while
building this.

Decisions (confirmed with the shop owner over four clarifying questions,
since the request read two ways): Batch No. is picked from real,
already-recorded purchase batches (a dropdown, never free text); CML No.
is Tax-Invoice-only, not on the Quotation, and typed manually per line
(not auto-filled from the Manufacturing Company's own per-category CML
numbers, despite that data already existing); the AUTHORIZED DEALER badge
shows the manufacturing company's name on both the Tax Invoice and the
Quotation print.

Added:
- `purchase_items.batch_no` (nullable) plus a "Products & Batch Numbers"
  section on the Purchase page's Add Bill form -- a real per-product
  quantity/rate/GST%/batch-number entry, submitted as real `items` for
  the first time, which also fixes the dormant stock-tracking gap above.
- `GET /purchases/batches?product_id=` -- real recorded batch numbers,
  most recent bill first, deduplicated; optionally scoped to a product
  (usually left off today since BOQ rows don't yet link to a catalog
  product -- see README).
- The BOQ table (`BoqTable.tsx`) gained Batch No. (a dropdown backed by
  the endpoint above) and CML No. (free text) columns; `render_tax_invoice_marathi`
  (`app/services/papers.py`) now actually reads `item.batch_no`/
  `item.cml_no` into those two previously-always-blank columns.
- Both `render_tax_invoice_marathi` and the Quotation's
  `render_quotation` (`app/services/print_templates.py`) now show
  "AUTHORIZED DEALER" with `अधिकृत वितरक: {company name}` beneath it when
  a manufacturing company is known (via `scheme_file.manufacturing_company_id`);
  left off entirely, not shown blank, when it isn't -- e.g. a standalone
  quotation with no scheme file. This also caught and removed a leftover
  hardcoded "॥ अर्हम् ॥" line in the Quotation print header, missed in the
  earlier UI-rebrand pass since that one only touched the React frontend,
  not this server-rendered template.

`backend/tests/test_purchase_batches.py` (4 tests): a purchase's
`batch_no` round-trips; the batches endpoint is scoped to a product and
ordered most-recent-bill-first when a `product_id` is given, and returns
every recorded batch across products when it's omitted; a product with no
purchases returns an empty list, never a guess. `backend/tests/test_papers.py`
gained 2 tests: Batch No./CML No. show up on a Tax Invoice line once set
on the BOQ row; the AUTHORIZED DEALER badge shows the seeded test
company's name. `backend/tests/test_quotation_scheme.py` gained 2 tests:
a quotation drafted from a scheme file with a company set shows the same
badge; a standalone quotation shows no badge at all. Run:
`cd backend && python3 -m pytest tests/ -q` → **34 passed**.

A full Playwright run against live servers confirmed the whole chain end
to end: a bill entered on the Purchase page with a product row and batch
number "BATCH-E2E-777" immediately shows up in
`GET /purchases/batches`; the BOQ table's Batch No. dropdown for a fresh
Farmer Filing offers that same recorded batch; setting it plus a typed
CML No. and opening the Tax Invoice print shows both values on the
correct line, alongside the AUTHORIZED DEALER badge (shown plain, with no
company line, for this run's file since no Manufacturing Company was
selected in Step 3 -- confirmed as the correct graceful behavior, not a
bug, and separately locked in by the pytest company-set case). Zero
console errors. Screenshots from this run are not committed, for the same
reason as section 4's.

## 4h. The 8 "possible next features" from §4g, all developed

Follow-up: "develop all the new feature 8 listed in this session now" --
the README "Possible next features" list §4g itself had just written.
Worked through in order, each with its own tests:

**1. Link BOQ rows to real catalog products.** `BoqTable.tsx` gained a
Product column (sourced from `GET /products/categories`); picking one
sets `product_id` and fills `unit`/`rate_paise`/`size_spec` from the
product, closing the "BOQ rows don't auto-link to a catalog product/rate"
gap named in §4g's own "Known simplifications" entry. A row can still be
left unlinked and typed freely.

**2. Remaining quantity per batch.** `GET /purchases/batches` now also
reports `total_quantity` (from `purchase_items`) and `allocated_quantity`
(summed live from every `boq_items` row across every filing currently
citing that batch), so `remaining_quantity` is a real, derived figure —
never stored, and allowed to go negative as an honest discrepancy signal
rather than clamped at zero. The BOQ table's batch dropdown shows it as
"BATCH-123 (6 left)".
`backend/tests/test_purchase_batches.py::test_batches_report_remaining_quantity_from_real_boq_allocation`
purchases 10 units into a batch, allocates 4 on a BOQ row, and checks the
endpoint reports exactly 10/4/6.

**3. A verified PMKSY subsidy rate.** Re-checked network access first —
`mahadbt.maharashtra.gov.in` is still `EGRESS_BLOCKED` in this build
environment, so no rate was fabricated, honoring the same rule §4c and
§4g already established. What *was* a real, buildable gap: Scheme
Settings had no UI to add a subsidy rate for **any** scheme (the backend
endpoint existed but nothing called it, and the page was hardcoded to
PoCRA only) — so even a shop owner who had the real MahaDBT percentage in
hand had no way to enter it. Fixed: Scheme Settings gained a scheme
picker (no longer PoCRA-only) and a real "Add subsidy rate" form, and
`POST /schemes/{id}/subsidy-rates` gained a validated `SubsidyRateIn`
schema (previously a raw untyped `dict`) plus a 404 for an unknown
scheme. `backend/tests/test_subsidy_rates.py` (3 tests): adding a rate
retires the previous active one (rates are still never edited); an
unknown scheme 404s; a missing required field 422s.

**4. Auto-fill CML No. from Manufacturing Company.** `cml_pipe`/
`cml_lateral`/`cml_filter` were columns on `ManufacturingCompany` from
early in the project but the create/update endpoints never accepted them
— a real, silent dead end, since there was no way to ever set them.
Fixed the endpoints (`crops.py`) and gave Scheme Settings' Manufacturing
Companies table three more columns. Picking a product on a BOQ row whose
catalog category maps to `pvc_pipe`/`lateral`/`filter` now suggests that
company's matching CML into the row's CML No. field, only when it's
still empty (never overwriting a manual edit).
`backend/tests/test_manufacturing_company_cml.py` (2 tests): the three
CML fields plus GSTIN round-trip through create/update/list; a product
category exposes its `component_category`.

**5. Print/PDF views for Purchase/Sales/Stock registers.** New
`app/services/register_print.py` (A4-landscape browser-print HTML, same
"browser's own Print/Save-as-PDF, never a server PDF library" pattern as
`papers.py`), wired to three new endpoints
(`/purchases/annexure-5a/print`, `/sales/annexure-d/print`,
`/stock/book/print`) and the previously-disabled Print/PDF buttons on
all three pages. `backend/tests/test_ledger.py` gained 3 render-smoke
tests (each asserts 200 + the real bill/invoice number appears in the
HTML).

**6. Basic login/auth layer.** Real accounts now, not the merely
documented-but-never-implemented `users` table: `users`
(username/password_hash — PBKDF2-HMAC-SHA256, 260k iterations, stdlib
`hashlib` only, no new dependency) and `user_sessions` (DB-backed
session tokens, so a restart doesn't sign everyone out). A FastAPI
middleware (`require_session` in `app/main.py`) now protects every
`/api/*` route except `/api/health`, `/api/auth/login` and
`/api/auth/logout`. Frontend gained a `Login` page, an `AuthProvider` +
`RequireAuth` route guard, a logout button in the TopBar, and a
change-password form under Settings → Account. A default `admin` /
`admin123` account is seeded once (never reset on a later seed run)
— README says so prominently.
Two real bugs were caught building this, one by a unit test and one only
by live-browser E2E:
- `PUT /auth/change-password` originally mutated the `User` object the
  auth middleware had attached to `request.state` — but that object
  belonged to the *middleware's own*, already-closed DB session, so
  committing the endpoint's own (different) session silently persisted
  nothing. `backend/tests/test_auth.py::test_change_password_requires_correct_current_password`
  caught this immediately (logging in with the "changed" password still
  worked) by actually attempting a fresh login with the old password
  afterward, rather than just checking the endpoint returned 200. Fixed
  by re-fetching the user by id inside the endpoint's own session.
- The auth middleware was registered *after* `CORSMiddleware`, which in
  Starlette makes the later-added middleware the outer layer — so every
  cross-origin request from the Vite dev server hit the auth check
  before CORS ever added its headers, and the browser's own preflight
  OPTIONS request got a 401 with no `Access-Control-Allow-Origin` header
  and failed as an opaque CORS error, not the intended 401. All 43
  backend tests passed throughout, because `TestClient` talks ASGI-to-
  ASGI and never issues a real preflight — this was only caught by
  driving an actual Chromium browser against the live dev servers via
  Playwright and reading the console errors. Fixed by registering the
  auth middleware before `CORSMiddleware` instead, making CORS the
  outermost layer.
`backend/tests/test_auth.py` (5 tests): unauthenticated requests 401;
`/api/health` stays public; a wrong password is rejected and grants no
session; login → `/auth/me` → an ordinary route → logout → the same
route 401s again; change-password rejects a wrong current password and
genuinely persists a correct change. `backend/tests/conftest.py`'s
shared `client` fixture now logs in once at session start, exactly like
a real browser session, so the other 43 tests didn't need touching.

**7. Pre-sanction expiry dashboard widget.** Dashboard gained a
"Pre-sanction expiring soon" card, querying
`GET /scheme-files?status=presanction_received` and filtering to
`presanction_days_remaining <= 7` (including already-expired, negative
values), sorted soonest-first, linking each straight to its filing.
Reuses the `presanction_days_remaining` field `SchemeFileOut` already
computed live (§4e) — no new backend endpoint needed.

**8. Full Marathi coverage for Purchase/Sales/Stock pages.** These three
pages were the last major English-only surfaces (the Farmer Filing
wizard and most of the rest of the app were already bilingual). Replaced
every hardcoded UI string — labels, buttons, table headers, the
paragraph-length "How it adds up" explanations on both registers — with
`t()` calls and new `purchase.*`/`sales.*`/`stock.*`/expanded `common.*`
i18n keys (232 keys total now, en/mr in exact parity, checked by
`json.load` + set-difference before every commit in this batch). Three
header lines that mix Devanagari and English by design (e.g. "आवक माल —
goods in") were deliberately left as-is — they already match the
reference form's own bilingual convention, and translating just the
English half would reduce fidelity rather than improve it. The
"Still to Complete" checklist text stays English-only (server-generated
strings, not covered by this pass) — noted honestly rather than claimed
done.

Run: `cd backend && python3 -m pytest tests/ -q` → **48 passed**. `tsc
--noEmit` and `npm run build` both clean throughout. Verified end to end
with Playwright against live servers: the full login → wrong-password
→ correct-login → protected-page-navigation → reload-keeps-session →
logout → protected-page-redirects-to-login chain; a purchase's batch
appears with its real remaining quantity in the BOQ picker; the Scheme
Settings subsidy-rate form and Manufacturing Companies CML columns
render and submit; a direct browser navigation to a backend print URL
(the `window.open` pattern every Preview/Print button uses) correctly
carries the session cookie. Screenshots from this run are not committed,
for the same reason as section 4's.

## 4i. Remaining items from §4h's own "Possible next features", worked through

Follow-up: "what feature are remaining now list down?" then "start all" --
the README list §4h itself had just rewritten down to 7 items. Three are
genuinely built this round; the rest are covered below or explicitly not
buildable.

**Auto-link BOQ rows to a matching catalog product.**
`POST /scheme-files/{id}/boq/from-area-lookup` (the "fill from Area (ha)"
path, §4h item 1's sibling) now calls a new
`routers/boq.py::_find_product(db, category_name, size_spec)` helper for
the Pipe, Control Ball Valve and Flush Valve rows it generates — an exact
`size_spec` + category-name string match against `products`, nothing
fuzzy. A match sets `product_id` and uses the product's real
`default_rate_paise` instead of the lookup table's own reference rate; no
match leaves the row exactly as before (rate 0.00, typed by hand). The
Lateral row is deliberately never auto-linked: `pipe_lookup.py`'s spacing
label (`1.20x0.60`) describes plant spacing, which has no honest
correspondence to a lateral *product's* own dripper-class dimensions —
guessing one would be a fabricated match, not a real one, so it stays
unlinked and manual, same as before. `backend/tests/test_boq_product_linking.py`
(3 tests): a 63mm Pipe row links to the seeded 63mm Pipe product at its
real ₹90.00/unit rate; a 63mm Control Ball Valve row links at ₹851.00;
the Lateral row's `product_id` stays `None`.

**HTTPS/secure cookies for real deployment.** The session cookie's
`Secure` attribute was hardcoded off (necessary for local plain-HTTP use,
per §4h item 6, but wrong once this runs behind real TLS). Made it a
runtime toggle instead: `app/services/auth.py::SECURE_COOKIES` reads
`PUSHKAR_SECURE_COOKIES` from the environment (`"1"`/`"true"`/`"yes"`),
defaulting to off, and both `set_cookie`/`delete_cookie` calls in
`routers/auth.py` use it. `backend/tests/test_auth.py::test_session_cookie_is_not_secure_by_default`
asserts the unset-env-var default still omits `Secure` from the
`Set-Cookie` header, so local HTTP logins can never silently break as a
side effect of this change.

**Multi-user accounts with real roles + per-user accountability.** `users`
gained `role` (already existed, now enforced) and a new `is_active`
column. `require_owner` (`routers/auth.py`) gates four new endpoints —
`GET/POST /auth/users`, `PUT /auth/users/{id}/deactivate`,
`PUT /auth/users/{id}/activate` — at 403 for anyone whose role isn't
`"owner"`. Guards: an owner can't deactivate their own account or the
last remaining active owner (both 400s, checked server-side, not just
hidden in the UI); deactivating kills that user's *existing* sessions
immediately (`get_user_for_token` now checks `is_active` on every
request) as well as blocking future logins (`login` was only checking
`is_active` via the session path before this — a real gap, since a
just-deactivated account could still log in fresh until this was added).
Settings gained an owner-only "Users" card (list, add, deactivate/
activate); `SchemeFile` gained `presanction_recorded_by_user_id`, set by
`POST /scheme-files/{id}/presanction` from whichever account is actually
signed in, with a nested `presanction_recorded_by: {id, name}` in the API
response (`schemas.py::UserBrief` — deliberately just id+name, so any
signed-in user can see who recorded something without owner-level
access) and a small "Recorded by ..." line added to the wizard's
`PresanctionPanel`.
`backend/tests/test_users.py` (7 tests): an operator gets 403 from every
user-management endpoint; an owner can list/create users (response never
carries `password`/`password_hash`); duplicate usernames 400; a
deactivated account's live session dies immediately and a fresh login
attempt 401s, both reversed by reactivation; an owner can't deactivate
themselves; a second owner *can* deactivate the first, but the same guard
then blocks emptying the owner role entirely; short passwords and unknown
roles 400 on create. `backend/tests/test_presanction.py` gained
`test_recording_presanction_tracks_which_user_did_it`, checking the FK,
the nested `{id, name}`, and that a fresh `GET` (not just the recording
call's own response) carries the same attribution.
Caught one real bug building this: `POST /auth/login` never checked
`is_active` at all — only sessions created *before* a deactivation were
being killed (`get_user_for_token`), but a deactivated account could still
log in and mint a brand-new session afterward. Caught by
`test_deactivated_user_cannot_login_or_use_existing_session` (asserted a
fresh login attempt after deactivation returns 401, not just that the old
session dies) rather than assumed from the `get_user_for_token` fix alone.
Fixed by adding the same `is_active` check to `login` directly.

Run: `cd backend && python3 -m pytest tests/ -q` → **60 passed**. `tsc
--noEmit` clean. Verified end to end with Playwright against live
servers (fresh seeded DB, real login as `admin`): opened Settings, the
owner-only Users card rendered, created an `e2eop1` operator account
through the actual form, watched it appear in the table as Active,
clicked Deactivate and confirmed the row flipped to "Deactivated" with
its action button relabeled "Activate" — all against the real API, not
mocked. `presanction_recorded_by` rendering in `PresanctionPanel` was
verified by the passing backend test (the nested payload shape) plus
direct inspection of the JSX, which is a single trivial conditional
render already covered by `tsc --noEmit`; a full wizard-to-pre-sanction
click-through was not re-run live in this round since the underlying
component and endpoint were both already covered by earlier §4e/§4h E2E
passes and this change only adds one field to an existing response.

**Left for a future round, honestly:**
- **A verified PMKSY subsidy rate** — `mahadbt.maharashtra.gov.in`
  re-checked again this round, still `EGRESS_BLOCKED` in this build
  environment. Not fabricated, per §4c/§4g/§4h.
- **Full Marathi coverage for the "Still to Complete" checklist**,
  **PDF/Excel/date-range UI for Reports**, and **Import/Export/Email for
  the three registers** — not started this round; see README "Possible
  next features" for what each still needs. Email specifically needs real
  SMTP credentials this build doesn't have.

## 4j. Quick Quotation — generate a quotation directly from Area (ha)

Follow-up: "In this only quotation I want to generate direct I should
create the quotation. Ask for farmer name new not from the list, ask for
village name, mobil number and area. List down the quotation accoriding
to area." The "+ New Quotation" link (Dashboard, Quotations, Quotation
Drafting) already routed to `QuotationDetail` in `isNew` mode, but that
mode only ever offered a dropdown of *existing* farmers plus manual,
one-by-one item entry — never what was actually asked for.

Built: `GET /quotations/materials-by-area?area_ha=&lateral_spacing=`, a
new read-only endpoint returning the dealer's own Area(ha) reference
table (`services/pipe_lookup.py` — the exact table `boq.py`'s
`from-area-lookup` already uses for scheme-file BOQs) as ready-to-save
quotation line items, auto-linked to real catalog products/rates on an
exact size+category match. That auto-linking logic was previously
duplicated verbatim in `boq.py` as a private `_find_product` — pulled out
into a shared `services/catalog_lookup.py::find_product`, used by both
routers now (one implementation, not two copies that could drift).
`Quotation` gained a nullable `area_ha` column (and `QuotationIn`/
`QuotationOut` schema fields) so a Quick Quotation — which has no scheme
file or land parcel to read an area from — still prints a real area
instead of a blank dash; the print template falls back to it only when
there's no linked land parcel, and the farmer's `address` (reused to hold
the free-text village name, since a Quick Quotation deliberately skips
the district/taluka/village cascading picker) now prints on the farmer
block too.

`QuotationDetail.tsx`'s `isNew` case now defaults to a "New Farmer (Quick
Quotation)" mode: Farmer's Name / Village / Mobile Number / Area (ha) /
Lateral Spacing fields plus a "Generate materials from area" button that
calls the new endpoint and fills the existing (already-editable) items
table — an "Existing Farmer" toggle switches back to the original
pick-from-list + manual-entry flow unchanged, so nothing already relied
upon was removed. Saving creates the farmer (`POST /farmers`, `address`
set to the typed village) and the quotation together through the
existing `POST /quotations` endpoint — no new farmer- or
quotation-creation endpoint was needed for that half, only the material-
list preview.

`backend/tests/test_quick_quotation.py` (4 tests): materials-by-area
links the same real products/rates as the BOQ path (63mm Pipe at
₹90.00/unit, 63mm Control Ball Valve at ₹851.00, Lateral stays unlinked
at rate 0 — same honest-match-only rule); an unknown spacing 400s; the
route is confirmed to never be swallowed by `GET /{quotation_id}`
(registration-order regression guard, since both live under
`/api/quotations` and Starlette tries routes in registration order); and
a full end-to-end run (farmer created fresh, materials fetched, quotation
posted) asserts the farmer/quotation link, `area_ha` round-trips through
a fresh `GET`, GST is genuinely added on top of the subtotal, and the
printed paper shows the real area, village and farmer name.

Run: `cd backend && python3 -m pytest tests/ -q` → **64 passed**. `tsc
--noEmit` clean; i18n parity held (238 keys, en/mr exact match — 6 new
keys added: `quotation.newFarmerMode`, `.existingFarmerMode`,
`.quickQuotationHint`, `.lateralSpacing`, `.generateMaterials`,
`.generating`). Verified end to end with Playwright against live
servers, in English (the app defaults to Marathi; switched language
first so English-text selectors would match — a script quirk, not a
finding, since the same page in Marathi rendered every new label
correctly too): logged in, opened `/quotations/new`, confirmed the "New
Farmer" mode is the default and its fields render, filled
name/village/mobile/area, clicked "Generate materials from area" and got
5 real material rows (₹10,080.00 / ₹7,670.00 / ₹0.00 / ₹2,553.00 /
₹0.00), clicked Save, landed on the new quotation's own page with a
correct Grand Total / Farmer Payable breakdown. Cross-checked directly
against the database and a fetched print view afterward: farmer row has
`address="Kekatnibhora"`; quotation row has `area_ha=1.21`,
`subtotal_paise=2030300`, `cgst_paise=50758`, `sgst_paise=50758`,
`grand_total_paise=2131816` (`2030300+50758+50758`, confirmed by hand);
the print HTML contains `Playwright Test Farmer`, `Kekatnibhora`, and
`1.21 ha`.

## 4k. Public self-signup from the Login screen + a login lockout fix

Two follow-ups from the same conversation. First, a real bug report:
"Login is not successfully username or password is incorrect" — traced
to `run_light_migrations()` (app/db.py) adding `users.is_active` via a
bare `ALTER TABLE ADD COLUMN` with no `DEFAULT`. SQLite refuses a NOT
NULL column added without one to a table that already has rows, so every
pre-existing account (including the seeded admin) got `is_active = NULL`
the moment the multi-user feature's migration first ran against an
existing database. `login()`'s `if not user.is_active` then treated that
NULL as falsy and rejected a correct password. Fixed by backfilling any
newly-added column's plain scalar default onto existing rows right after
`ALTER TABLE ADD COLUMN` runs (skipping callable defaults like
`datetime.utcnow`, which aren't meaningful to backfill statically) —
self-heals on the next server restart, no manual SQL needed.
`backend/tests/test_migrations.py` reproduces the exact bug against a
raw old-schema `users` table (confirmed it fails with `assert None == 1`
against the pre-fix code, then passes against the fix).

Second: "in this login should like create new user. And keep one default
for testing DB" — clarified as: an existing user logs in directly, a new
user registers a fresh account themselves from the Login screen, and the
seeded test account stays available (`admin` / `admin123` — changed from
`changeme123` per this request, since the old value was still in every
test/doc reference and this was the natural moment to make it match).
Built `POST /auth/register` `{username, name, password}` — public (added
to `PUBLIC_API_PATHS`, no session required), always creates an
`operator` account (`UserRegisterIn` has no `role` field at all, so
there's no way to request anything else, even if a request smuggles one
in — see `test_register_cannot_grant_owner_role`), and starts a session
immediately on success so registering signs you straight in. Granting
the owner role stays exclusively an owner's own action via the existing
`POST /auth/users`. `Login.tsx` gained a Sign In / Sign Up toggle;
`AuthContext.tsx` gained a matching `register()` alongside `login()`.

One real usability bug caught while writing the Playwright check for
this, not by pytest: the Sign Up toggle button and the form's own submit
button both read "Create Account" (case aside), so `page.click('button:
has-text("Create account")')` resolved to two elements and clicked the
wrong one, leaving the form unsubmitted with no visible error — a script
bug, but one that reflects a real, if minor, UX ambiguity for anyone
scanning the page (mouse users are fine since the buttons look
different, but it is needless duplicate wording). Fixed by renaming the
toggle to "Sign Up" so the two are never near-identical text.

`backend/tests/test_register.py` (5 tests): registering creates the
account, starts a real session (`GET /auth/me` immediately reflects it,
no separate login call needed), and the same credentials also work
through a fresh `POST /auth/login` afterward; a `role: "owner"` field in
the request body is silently ignored (`role` comes back `"operator"`
regardless); duplicate usernames 400, including trying to squat "admin"
itself; a password under 6 characters 400s; registration needs no
existing session (checked from a client that never logged in first, the
same way `test_auth.py`'s unauthenticated tests are structured).

Run: `cd backend && python3 -m pytest tests/ -q` → **70 passed**. `tsc
--noEmit` clean; i18n parity untouched (`Login.tsx` was already
plain-English before this, same as the rest of that file — not
retrofitted to i18n here, matching its existing convention rather than
scope-creeping a translation pass onto an unrelated fix). Verified end
to end with Playwright against live servers on a freshly seeded
database: logged in as `admin`/`admin123` (confirms the new default
credential works, not just that the code compiles), logged out, switched
to Sign Up, filled username/name/password for a brand-new account,
submitted, and landed on the Dashboard already signed in as that new
user (page body confirmed to contain the new account's name) — with zero
JavaScript console errors beyond the two expected pre-login 401s already
seen in every other auth-flow check in this report.

## 4l. The last three items from §4i's own "left for a future round" list

Follow-up request naming all three remaining items directly: "Marathi
coverage for Still to Complete checklist / PDF views + date-range UI for
Reports / CSV Export/Import for Purchase/Sales/Stock registers / E2E
verify + document remaining-features batch work on this."

**Still to Complete checklist, now bilingual.**
`GET /scheme-files/{id}/checklist` (`routers/scheme_files.py`) sent raw
English strings straight from the backend — no amount of frontend i18n
work could ever translate that. Changed to return translation *keys*
(`farmer_identity_number`, `pump_capacity`, `manufacturing_company`,
`field_corners`); `FarmerFilingWizard.tsx` now renders each one through
`t(\`checklist.${c}\`)`, with the four new keys added to en.json/mr.json
(reusing the exact same Marathi phrasing already used elsewhere for the
same concepts — `farmer.farmerId`, `farmer.pumpCapacity`, `map.corners`
— rather than retranslating from scratch). `backend/tests/test_checklist.py`
(3 tests): a blank filing lists exactly the 4 expected keys (and asserts
none of them look like raw English — no spaces, all lowercase); filling
in fields drops the matching keys one at a time; a fully-complete filing
returns an empty list.

**Reports: date-range UI + Print/PDF for every report.**
Reports.tsx previously offered only a disabled-looking CSV link per
report and no way to bound it by date at all. `reports.py` gained
`date_from`/`date_to` (inclusive ISO dates, same lexicographic-comparison
convention `services/ledger.py` already uses) on Sales/Purchase/
Quotations — the three report types with a real per-record date; Stock
(a live snapshot) and Farmers (no "issued on" date) don't get one, by
design, not by omission. Sales/Purchase/Quotations rows were also
enriched with a real farmer/supplier name (previously just a raw,
unjoined `farmer_id`) while this file was open anyway. Every report
(including Stock/Farmers) gained a `format=print` browser Print-to-PDF
view via a new, shared `services/reports_print.py::render_tabular_report`
— one generic renderer taking `(title, rows, columns, date_from, date_to)`
rather than five bespoke templates, since every report here is just
"rows with an optional date range." `Reports.tsx` was rewritten: a
From/To date picker per date-rangeable report, a CSV and a Print/PDF
button on all five, and a "no date filter for this report" note on
Stock/Farmers instead of pickers that would silently do nothing.
`backend/tests/test_reports.py` (6 tests): date-range filtering is exact
for all three report types (a bill/quotation/invoice outside the range
never appears); the print view respects the same range and shows it in
its subtitle; all five reports' print views render a `<table>`; an
empty-range print view shows "No records for this range," not a blank
table.

**CSV Export/Import for Purchase/Sales/Stock registers.**
The three registers' Import/Export/Email buttons had been rendered but
disabled since the "8 features" batch (§4h), honestly flagged as not
built rather than faked. Export is now real for all three: `GET
/purchases/annexure-5a/csv`, `/sales/annexure-d/csv`, `/stock/book/csv`,
all built from the exact same `services/ledger.py` figures the on-screen
register and its own PDF view already use (new `services/register_csv.py`,
parallel to `register_print.py`). Import is real for Purchase only —
`POST /purchases/annexure-5a/import` bulk-adds historical bills at the
category-quantity level the register tracks (`bill_no`, `bill_date`, any
of the 9 BIS codes — the same columns the CSV export produces, so
export → edit → reimport round-trips), explicitly never priced items or
stock movements: a CSV of old bills has no honest per-line rate to
invent, so the priced "Add Bill" form stays the only way to record
those. Every row in one upload shares a single `supplier_id` chosen for
the batch (the register doesn't track supplier per bill, so there's no
honest way to guess one per CSV row); a `bill_no` already on file is
skipped, never overwritten, making a re-upload always safe. Sales and
Stock stay without an import path on purpose — an invoice only exists
validly through the real quotation → convert-to-invoice flow (numbering,
GST, stock-out all fire together) and a stock balance is always
live-computed, so "importing" either would either bypass real business
logic or import something that isn't actually data.
`PurchaseComponentItem`-based auto-linking logic (`_find_product`, now
`services/catalog_lookup.py`) was *not* touched by import — an imported
bill's quantities feed the register the same way a manually-entered
bill's do, nothing new needed there. `backend/tests/test_register_csv.py`
(8 tests): Purchase CSV export matches what was actually purchased,
including a real supplier name; Sales/Stock CSV exports have the right
header/rows; import creates real bills readable back through the normal
register endpoint with correct quantities; a duplicate `bill_no` is
skipped and never overwrites the real, already-on-file quantities (even
when the CSV's row for it is deliberately wrong, to prove it's ignored,
not merged); malformed CSVs (missing columns, a non-numeric quantity
cell naming the exact row) and an unknown `supplier_id` are rejected
with a clear, specific error.

One real bug caught only by the Playwright pass below, not by pytest:
`ImportCsvForm`'s success callback closed the whole import panel
immediately after a successful upload, via the same `onDone()` that also
invalidated the register's cached queries — which meant the "N bill(s)
added, M skipped" result message rendered for a single frame and then
vanished as the form unmounted, before anyone could actually read it.
Fixed by splitting the callback (renamed `onImported`) so it only
invalidates queries; the form now stays open showing its result until
the operator closes it themselves via the same toggle button that opened
it. A second, unrelated bug the same pass caught: `Reports.tsx`'s
`setRange` spread `{...prev[key], [field]: value}` without a base
default, so setting only the "From" date on a report that had no range
yet left `to` as `undefined` rather than `""`, tripping React's
controlled-to-uncontrolled-input warning on the paired date field the
moment a range object was first created for that report. Fixed by
spreading over a `{from: "", to: ""}` base first.

Run: `cd backend && python3 -m pytest tests/ -q` → **87 passed**. `tsc
--noEmit` clean; i18n parity held (255 keys, en/mr exact match — 21 new
keys: 4 `checklist.*`, 6 `reports.*`, 7 `purchase.import*` for the CSV
import form, plus its 4 field labels). Verified end to end with
Playwright against a freshly seeded database, logged in as
`admin`/`admin123`:
- Created a scheme file via the API with every checklist-triggering
  field left blank, opened it in the wizard, jumped to Step 3, and
  confirmed all four Marathi checklist items render correctly (the app's
  own default language); switched to English and confirmed all four
  re-render in English, with no raw `checklist.` key ever visible in
  either language.
- Opened Reports: confirmed exactly 6 date inputs (3 date-rangeable
  reports × From/To) and 5 CSV + 5 Print/PDF buttons render; set a date
  filter and confirmed the input holds its value (this is what caught
  the `setRange` bug above, before the fix).
- On Purchase: picked a company, opened Import, filled in a freshly
  created test supplier and a real 2-row CSV file, submitted, and
  watched the "N bill(s) added, M skipped" result actually stay visible
  (this is what caught the `onDone`/panel-closing bug above, before the
  fix) — confirmed re-running the same import against the same bill
  numbers correctly reports them as skipped rather than duplicated.
  Confirmed the Export button is present and enabled once a company is
  selected.
- Confirmed Sales' Export button is enabled with no company selected
  (its register doesn't require one) and Stock's Export button is
  enabled once a company is picked.
- Zero JavaScript console errors throughout beyond the two expected
  pre-login 401s already seen in every other auth-flow check in this
  report (the initial `/api/auth/me` probe before a session exists).

## 4m. Purchase/Sales register PDFs rebuilt to match a real government Marathi form

Follow-up: "whatever pdf I have uploaded same PDF our applicaion generate
recording stocks, purhase and sale in mrathi in elih like annexure 51 and
all" -- garbled, but the shop owner had earlier uploaded a real, filled
government Parishisht ड (Annexure D / Sales Register) PDF, generated by a
different application ("KrushiSoft-Drip"), for FY 2026-27's April. Read
it directly (title "परिशिष्ट ड", तालुका/जिल्हा/वितरकाचे नाव header
fields, "एप्रिल निरंकर" since April had zero sales that year, a table
with eleven Devanagari-numbered rows even though all were blank, a
"TOTAL SALES 0" row) and compared it against this app's own
`register_print.py`, which was English-labelled and one page for the
whole year, not one per month.

Before rebuilding three templates from a guess at "close enough,"
confirmed scope with the shop owner: replicate the reference's exact
one-page-per-month layout (rather than keep one page per year with only
the labels translated). Answer: match the exact layout.

Rebuilt `services/register_print.py`'s `render_purchase_register` and
`render_sales_register` to lay out one page per financial-year month
(`page-break-after: always` between `<section class="month-page">`
blocks) with:
- The government form's own title (परिशिष्ट ड / परिशिष्ट ५ (अ)) and
  तालुका/जिल्हा/वितरकाचे नाव header line -- तालुका/जिल्हा stay blank (a
  register spans many farmers across different villages/talukas, so
  there's no single honest value for a top-level field), वितरकाचे नाव
  is filled from `Settings.shop_name` (a real, always-correct value for
  this specific field, unlike तालुका/जिल्हा).
- A "{month} निरंकर" banner exactly reproducing the reference's own
  nil-month wording, driven by the `is_nil` flag `ledger.py` already
  computed.
- Devanagari row numbers (नवीन `_mr_num()` helper, `services/register_print.py`)
  padded to a minimum of eleven rows per page, matching the reference's
  own row count on a page with nothing to show, but never truncating
  real data past eleven.
- The nine BIS category columns using each category's real Marathi name
  and BIS standard number (`bis_categories.py` gained `label_mr`/
  `unit_mr` fields, e.g. `"Lateral BIS 12786"`/`"मी."`) -- correcting two
  typos in the reference PDF's own column headers ("Emiiter", "Nozzal")
  rather than reproducing them, since an exact character-for-character
  copy of a typo isn't what "matching the form" means.
- Sales specifically gained "सूक्ष्म सिंचनाखालील क्षेत्र" reading
  `SchemeFile.irrigation_area_ha` -- a genuine correctness fix caught
  while rebuilding this: `ledger.py::_sales_row()` was previously filling
  this column from the 7/12 parcel area (`LandParcel.area_712_ha`), a
  deliberately different figure this app always keeps separate
  elsewhere (see DATABASE_SCHEMA.md); "area under micro-irrigation" on
  the real form means the scheme file's own committed irrigation area,
  not the land record's own area. `_sales_row()` also gained
  `village_mr`/`taluka_mr` (it only ever fetched `.name_en` before, even
  though `Village`/`Taluka` have always carried a `name_mr` too) so the
  Marathi print view shows real Marathi village/taluka names, not
  English ones inside a Marathi document.
- A "TOTAL SALES" row per Sales page (the real year-to-date running
  total for that month, `total_sales_amount_paise`, matching the
  reference's own semantics) and a "महिना अखेर शिल्लक" (month-end
  closing balance) row per Purchase page.

Stock Book was translated to Marathi labels ("साठा नोंदवही", "आवक माल —
खरेदी", "जावक माल — विक्री") but deliberately kept as a single page, not
paginated per month -- there's no government Parishisht form for the
Stock Book specifically (REFERENCE_ANALYSIS.md section 9 only names
Purchase/Sales as government returns) and its on-screen page has no
month-tab structure to mirror either.

`backend/tests/test_register_print_marathi.py` (5 tests): the Sales
print view has exactly 12 `month-page` sections with the real Marathi
column headers and an April nil banner on a fresh company; a real
invoice's row number renders in Devanagari and padding still reaches
row ११; a real farmer/scheme name shows verbatim rather than the
reference's own column-header legend text; the Purchase print view has
12 pages, a real bill shows on April's page (no nil banner) while May
(no bills) does; the Stock Book uses the new Marathi labels. Three
pre-existing tests in `test_ledger.py` that asserted the old English
titles ("PURCHASE REGISTER", "SALES REGISTER", "STOCK BOOK") were
updated to assert the real Marathi ones instead, not deleted.

Run: `cd backend && python3 -m pytest tests/ -q` → **92 passed**.
Verified visually, not just structurally: seeded a fresh database,
created a real purchase bill and two real invoices (one with an
unmapped generic line item, one with a real Filter product) through the
actual API, fetched each print view's live HTML with a real session
cookie, and screenshotted it with Playwright (not a mock) --
- Purchase's April page: title, header fields (वितरकाचे नाव filled from
  seeded Settings, तालुका/जिल्हा correctly blank, कंपनीचे नाव "Jain
  Irrigation"), the real bill in row १ with padding through row ११, and
  "महिना अखेर शिल्लक" correctly carrying the bill's own quantities.
- Sales' page for the invoices' real month: both invoices' rows with the
  real farmer name, the real scheme's Marathi name
  ("नानाजी देशमुख कृषि संजीवनी प्रकल्प"), the real irrigation area, and
  a "TOTAL SALES" figure (₹12,766.94) that hand-checked correctly as the
  sum of both invoices' totals (₹4,255.64 + ₹8,511.30).
- Stock Book: opening balance nil, closing balance showing the real
  purchased-minus-sold arithmetic (2 filters purchased, 2 sold, closing
  correctly shown as "-" for zero) -- confirmed the one place Purchase
  and Sales are checked against each other still agrees after this
  rewrite.
One thing this pass caught was a mistake in the verification script, not
the app: `POST .../convert-to-invoice` always stamps `Invoice.date` as
today (by design -- an invoice's date is when it was actually issued,
never backdated through the API), so two invoices built against
May/June-dated quotations actually landed on today's real date; the
screenshot check was corrected to look at the month they actually fell
in rather than the month intended when seeding the test data.

## 4n. Desktop app: one window, one process, data on the shop's own PC

Follow-up: "Create an prodctionenvironment now. User should crete there
account add there mnufacture detaails and bill." After clarifying twice
(cloud server vs. desktop app, since the two answers given initially
contradicted each other), the shop owner confirmed: a desktop
application using the laptop's own storage, not a cloud server. Every
feature involved (self-registration, manufacturing company details,
billing) already existed from earlier work (§4k, and the original
Manufacturing Company / Tax Invoice phases) — this was purely a
packaging/deployment change, not a new feature.

Previously the app only ran as two separate dev servers
(`run_windows.bat`): the Vite dev server on :5173 (hardcoded
`http://localhost:8000` API calls baked into the frontend) and the
FastAPI backend on :8000, opened as two console windows plus a browser
tab — functional, but not what "a desktop application" means to a
non-technical user.

Changes:
- `frontend/src/api/client.ts`'s `BASE_URL` changed from the hardcoded
  `http://localhost:8000` to `""` (relative/same-origin), and
  `DocumentsPanel.tsx`'s one remaining hardcoded document-upload `fetch`
  call likewise. `vite.config.ts` gained a dev-only proxy (`/api` →
  `http://127.0.0.1:8000`) so `npm run dev` still reaches the backend
  with these now-relative URLs — the built app and the dev server both
  work off the same relative-URL frontend code.
- `backend/app/main.py`: when `frontend/dist` exists (i.e. `npm run
  build` has been run), the backend now mounts it at `/assets` and adds
  a catch-all route that serves `index.html` for any non-`/api/` path
  (a proper single-page-app fallback, so a hard refresh on e.g.
  `/reports` still works rather than 404ing) — registered last, after
  every `/api/...` router, so it never shadows a real API route; an
  actually-unmatched `/api/...` path still 404s (checked in the auth
  middleware first, in fact, same as before). When `frontend/dist`
  doesn't exist (the normal pytest/dev workflow), none of this activates
  — no behavior change for the existing test suite.
- New `run_desktop.bat`: same Python/Node checks and venv setup as
  `run_windows.bat`, but (a) points `PUSHKAR_DB_PATH` at
  `%LOCALAPPDATA%\PushkarIrrigation\pushkar.db` — the signed-in Windows
  user's own per-account data folder, not the project folder, so the
  database survives the app being moved/reinstalled and still works if
  the project folder itself is read-only; (b) always rebuilds the
  frontend on launch (fast — under a second locally — so an update to
  the code always takes effect, rather than silently continuing to serve
  a stale build); (c) starts exactly one backend process on :8000,
  minimized, titled so closing that window is the obvious way to stop
  the app, and reuses it on a second launch rather than double-starting;
  (d) opens the app in `msedge.exe --app=...` (falling back to Chrome,
  then the system default browser) — Chromium's `--app=` flag opens a
  window with no address bar or tabs, which is what makes this look and
  behave like a real desktop app rather than a browser tab. `README.md`
  documents right-click → *Send to → Desktop (create shortcut)* for a
  real desktop icon, rather than scripting `.lnk` creation blind.
- A pre-existing, unrelated TypeScript build error in `Reports.tsx`
  (`setRange`'s object literal mixed explicit `from`/`to` keys with a
  computed `[field]` key — TS2783, "specified more than once") was hit
  while running `npm run build` for the first time since that file was
  last touched (§4l), and fixed: `setRange` now spreads the row's
  existing `{from, to}` first and only sets the computed key after,
  rather than in the same literal as the explicit ones.

`backend/tests/`: full suite re-run unchanged (**92 passed**) — the
static-serving code only activates when `frontend/dist` exists, so it's
inert during `pytest`.

Verified directly, not just by reading the code: built the frontend for
real (`npm run build`, catching and fixing the TS2783 error above),
started the backend with `PUSHKAR_DB_PATH` pointed at a scratch file and
no separate frontend server running at all, then `curl`ed it — `/` and
an arbitrary deep path (`/reports`) both returned the same real
`index.html` (200, `text/html`, byte-identical), a built JS asset under
`/assets/...` returned 200 with the right content-type, `/favicon.svg`
served correctly, and a genuinely unmatched `/api/...` path still
rejected (401 from the auth-required-by-default check, same as before
this change — never a false 200 of the SPA shell for an API path).

What was **not** and could not be tested here: `run_desktop.bat` itself.
This sandbox is Linux with no `cmd.exe`, so the batch file's own control
flow (the port-check loop, the Edge/Chrome/fallback branching, the
minimized-window launch) could only be reviewed by hand against the same
patterns `run_windows.bat` already uses successfully, not executed. If
it doesn't behave exactly as expected on a real Windows machine, that's
the first place to look.

## 4o. Standalone `.exe` — no Python/Node needed to run it

Follow-up: "crate direcly .exe file" — §4n's `run_desktop.bat` still
needs Python and Node installed on the machine that runs it (it builds
and starts the app from source each launch). This is a genuinely
different, further step: package the whole thing — backend, frontend,
Python interpreter itself — into one binary that needs neither.

New `backend/desktop_app.py`: the PyInstaller entry point. Not used by
the normal dev workflow (`run_windows.bat`/`run_desktop.bat`, plain
`uvicorn app.main:app`) — those already work without it. It sets
`PUSHKAR_DB_PATH` (to the same `%LOCALAPPDATA%\PushkarIrrigation`
folder `run_desktop.bat` already uses — either one picks up the other's
data) and `PUSHKAR_FRONTEND_DIST` (to a `frontend_dist/` folder bundled
alongside the frozen executable) *before* importing `app.main`/`app.db`,
since both read those as module-level constants at import time; runs
`app.seed.run()` (idempotent — same "safe to re-run" seeding
`run_windows.bat`/`run_desktop.bat` already do); starts `uvicorn.run()`
on a background thread against a free local port (tries 8000, then
8001–8020); waits for it to actually accept connections; opens it via
Edge/Chrome `--app=` (a chrome-less window, probed the same way
`run_desktop.bat` already does) falling back to `webbrowser.open()`
(always works, just a normal tab, used on non-Windows and when neither
browser is found).

New `build_exe.bat`: a one-time (or per-update) build step, run on a
Windows PC with Python and Node — builds the frontend, installs
`pyinstaller` + `pyinstaller-hooks-contrib` into `backend/.venv`, and
runs `pyinstaller --onefile` against `desktop_app.py` with
`frontend/dist` bundled in as `frontend_dist/`. Output:
`dist_exe\PushkarIrrigation.exe` — one file, copy it anywhere.
`pyinstaller-hooks-contrib` matters specifically for `shapely`/`pyproj`
(both ship native/compiled libraries; `pyproj` also needs its own PROJ
data files bundled) — without it a naive PyInstaller build is the kind
of thing that "works" until the map/geometry code path is actually
exercised.

Verified for real, not just written and reviewed: this repo's own
environment is Linux, and PyInstaller does not cross-compile — it can
only ever be confirmed to actually run *Windows* `.exe` on a Windows
machine, which nothing in this environment can provide (no Windows, no
Wine). What could be verified here, though: `pyinstaller` (with
`pyinstaller-hooks-contrib`) installed cleanly, and running the exact
`--onefile` command `build_exe.bat` uses — same flags, same
`desktop_app.py` entry point, same `pyproj`/`shapely` dependency chain —
against this platform's own executable format produced a real, working
standalone binary: `PushkarIrrigation` (Linux ELF, ~51 MB, no venv or
source tree needed alongside it). Ran it from a bare temp directory with
no source checkout on `$PATH`:
- Seeded a fresh database at a scratch data directory and started
  serving, with no visible errors.
- `GET /api/health` → `{"status": "ok"}`.
- `GET /` and `GET /reports` (an arbitrary deep SPA route) both →
  200 `text/html`, the real built frontend shell.
- `POST /api/auth/login` with the seeded `admin`/`admin123` credentials
  → 200, real session cookie, confirming `app.seed.run()` genuinely ran
  inside the frozen binary before the server started accepting
  requests.
- The `pyproj`/`shapely` hooks specifically fired during the build
  (`hook-shapely.py`, `hook-pyproj.py`, and the `pyi_rth_pyproj.py`
  runtime hook all logged as processed) — the main risk this section
  flags for the Windows build, and the one place a plain
  `pip install pyinstaller` (no hooks-contrib) would likely have failed
  or produced a binary that crashes specifically when the map/BOQ/design
  code path touching those libraries actually runs.

This is strong evidence the same command will produce a working
`.exe` on a real Windows machine — same tool, same hooks, same entry
point — but it is evidence, not confirmation; nothing in this
environment could execute an actual `.exe`. If `build_exe.bat` behaves
differently on a real Windows PC than this Linux smoke test predicts,
that's the first place to look, and the batch file's own on-failure
message points at the same `pyproj`/`shapely`/native-library risk as
the most likely cause.

`backend/tests/`: full suite re-run unchanged (**92 passed**) —
`desktop_app.py` is a standalone entry point never imported by the test
suite or the normal `app.main` module, so it has no way to affect it.

## 4p. A real Windows installer, and the location master's actual scope

Follow-up: "I meant you should directlr create the package which needs
to be install on windows like pllications insatlled on windows. UI
shuld be same which we use on web. All thigs should be same for real
time it would require network to get real map data and all. All
state,district,taluka, and village shold e lis down now." -- garbled,
but four distinct asks: (1) a real Windows *installer*, not just a
portable `.exe`; (2) confirm the UI is the same as the web app; (3)
confirm the map still needs real internet access; (4) the full
state/district/taluka/village hierarchy.

(2) and (3) needed no work: the desktop build (§4n/§4o) serves the exact
same React frontend the web app uses, and the Leaflet/Esri satellite map
was never changed and still needs outbound internet the same way it
always has (see "Known simplifications").

**(1) The installer.** `build_exe.bat` (§4o) only produced a portable
`.exe` — nothing an ordinary user would recognise as "installing" an
app (no Start Menu entry, no uninstaller). Added `installer/pushkar.nsi`,
an NSIS script that wraps `dist_exe\PushkarIrrigation.exe` into
`PushkarIrrigationSetup.exe`: installs per-user to
`%LOCALAPPDATA%\Programs\PushkarIrrigation` (no admin prompt), creates a
Start Menu entry and a Desktop shortcut, and registers a real uninstaller
under `HKCU\...\Uninstall` (shows up in Settings → Apps, same as any
other Windows program; offers to also delete the app's saved data on
uninstall, asked explicitly rather than assumed either way).
`installer/pushkar.ico` is the actual app icon — converted from
`frontend/public/favicon.svg` (the same water-drop mark the web app's
own browser tab uses) via `cairosvg` + Pillow to a proper 6-resolution
`.ico` (16/32/48/64/128/256px), not a generic placeholder. `build_exe.bat`
now runs `makensis` automatically after the PyInstaller build when NSIS
is on PATH, and explains how to install NSIS (with a working portable
`.exe` regardless) when it isn't.

Verified for real: `nsis` installed cleanly via `apt-get` in this Linux
environment (`makensis` is a genuine cross-platform tool -- unlike
PyInstaller, it doesn't need to run on the target OS, since it's just
packaging already-built files, not compiling a platform-specific Python
runtime). Ran the exact `makensis pushkar.nsi` command `build_exe.bat`
runs, twice: once with a placeholder payload (fast syntax/logic check),
once against this environment's own real ~53 MB PyInstaller build from
§4o (the full pipeline: `npm run build` → PyInstaller → NSIS, chained
for real) — both produced a genuine Windows PE executable
("MS Windows... Nullsoft Installer self-extracting archive" per `file`),
the second one ~52.8 MB, meaning the actual app payload really was
embedded, not a stub. What couldn't be tested here, for the same
cross-compilation reason as the `.exe` itself: running that installer on
a real Windows PC (does it actually walk through the install wizard,
create the shortcuts, register the uninstaller). If it doesn't behave
as expected, `installer/pushkar.nsi` is short (under 90 lines) and each
`Section` maps directly to one part of the wizard.

**(4) State/district/taluka/village.** This turned out to be the one
place this request ran into a real constraint rather than just more
work. `WebFetch` is blocked in this environment for every domain tried
(Wikipedia, others) -- `EGRESS_BLOCKED` by the network policy, the same
restriction "Government integration" already documents for live
government sites. `WebSearch` (a different tool, backed by Anthropic's
own search rather than this sandbox's network) does work, and confirmed
Maharashtra's real current numbers: 36 districts, ~358 talukas, 6
divisions -- but it only returns short AI-summarized snippets, not full
page content, so it's fundamentally unable to reliably enumerate an
exhaustive ~358-row taluka table or 40,000+ village list. Fabricating
either from general/training knowledge and presenting it as "the full
list" would be exactly the kind of invented government data this
project has refused to do elsewhere (the PMKSY subsidy rate in §4h, the
register PDFs' own typo-correction-not-fabrication rule in §4m) -- the
risk of a wrong village name silently sitting in a real farmer's real
government paperwork is real, not hypothetical.

What was done instead, split by how confident the data actually is:
- **Districts (36, low fabrication risk)**: Maharashtra's district list
  is small, stable, and extremely well-documented -- seeded all 36 with
  current official names in `app/seed.py::_seed_locations`, including
  verifying (via `WebSearch`, not assumed from memory) the three recent
  renames that would otherwise be the easiest thing to get wrong:
  Aurangabad → Chhatrapati Sambhajinagar and Osmanabad → Dharashiv (both
  2023, Centre-approved), Ahmednagar → Ahilyanagar (2024). District count
  cross-checked programmatically (`len(districts) == 36`) against the
  `WebSearch`-confirmed figure.
- **Talukas (~358) and villages (40,000+): not bulk-seeded.** No
  reliably fetchable, verifiable source exists in this environment for a
  dataset this size. Bulk-seeding every launch would also be a real
  seed-time-performance problem the current one-row-at-a-time
  `_get_or_create` loop was never designed for, on top of the data-
  integrity problem.
- **The actual fix for the underlying need** (file a farmer from *any*
  real location, not just the seeded subset) is architectural, not a
  data dump: `POST /api/locations/{districts,talukas,villages}`
  (`app/routers/locations.py`, get-or-create by name within the parent —
  two operators adding "the same" village never creates a duplicate) plus
  a **"+ Add ... not listed"** control next to each of the three
  dropdowns in the Farmer Filing wizard
  (`frontend/src/features/farmer-filing/AddLocationInline.tsx`) that
  posts the new row, refetches, and auto-selects it. This is arguably
  the more correct design regardless of how complete any static list
  ever gets — India's revenue village boundaries/names genuinely do
  change, and the shop's own real, current knowledge of their own real
  farmers' villages is more trustworthy than any static snapshot would
  be anyway.

`backend/tests/test_locations.py` (5 new tests, **97 passed** total):
all 36 districts present with the two renamed ones and Dharashiv/
Ahilyanagar by name; creating a taluka for a district that had zero
seeded (Thane) works and is listed afterward; creating "the same"
village twice returns the same id both times, and the taluka's village
list shows it exactly once; creating a taluka/village against a
nonexistent parent id 404s.

Verified live in a real browser, not just via the API: seeded a fresh
database, logged in, opened Farmer Filing → New, switched to English,
picked **Thane** as district (confirmed its taluka dropdown was
genuinely empty -- just the placeholder option, no seeded data), used
"+ Add a taluka not listed" to add **Kalyan** / कल्याण -- the taluka
dropdown correctly refetched and auto-selected it -- then "+ Add a
village not listed" under it to add **Titwala** / टिटवाळा, same result.
Screenshotted the filled form: District "Thane", Taluka "Kalyan",
Village "Titwala", both "+ Add" links still available for the next one,
visually consistent with the rest of the wizard's existing fields (no
new components file needed styling from scratch — reused the same
`.pk-field`/`.pk-btn` conventions, adding two small new CSS rules for a
compact inline button and a text-link button that didn't exist yet).

## 4q. build_exe.bat no longer needs NSIS pre-installed

Follow-up: "without nsis irectly we cant install on windows direct .exe
file extensions setup file" -- §4p's installer only worked if NSIS was
already installed on the build machine; `build_exe.bat` just printed
instructions and skipped the installer otherwise. That's still a manual
extra step most people wouldn't want.

`build_exe.bat` now bootstraps NSIS itself when `makensis` isn't found
on PATH: downloads NSIS's own official portable `.zip` release (not its
own installer -- an actual zip of files, meant to be extracted and used
directly, no chicken-and-egg problem) from sourceforge.net into
`tools\nsis`, and uses the `makensis.exe` inside it. Cached after the
first run (skipped on every later build once `tools\nsis\nsis-3.09\
makensis.exe` exists). If the download itself fails (no internet, or
it's blocked), `build_exe.bat` says so plainly and still finishes with a
working portable `.exe` -- this step never fails the overall build.

Verified for real, as much as this environment allows: `curl`ed the
exact URL `build_exe.bat` now uses
(`https://sourceforge.net/projects/nsis/files/NSIS%203/3.09/nsis-3.09.zip/download`)
and confirmed it 200s and returns a real 2,354,828-byte zip (this
environment's egress proxy blocks most sites tried in §4p, but not this
one). Unzipped it and confirmed the exact layout `build_exe.bat` expects
after `Expand-Archive`: `nsis-3.09/makensis.exe` sits directly alongside
`nsis-3.09/Include/`, `nsis-3.09/Stubs/` and `nsis-3.09/Plugins/` (the
resources it needs at runtime), confirming this is the real, complete,
standalone compiler and not a stub that depends on a separate install
step -- and confirmed via `file` that it's a genuine
"PE32 executable (console) Intel 80386, for MS Windows" binary, not a
placeholder. A sibling `nsis-3.09/Bin/makensis.exe` also exists in the
zip (a build byproduct, not the supported entry point) and was
deliberately *not* the one wired up, precisely because the top-level one
matches the official "extract and use directly" guidance and sits next
to the resource folders it needs.

What couldn't be tested here: actually running `build_exe.bat`'s
PowerShell (`Invoke-WebRequest` / `Expand-Archive`) calls, since this
environment has no PowerShell at all (`pwsh` isn't installed) -- these
are both long-standing, extremely standard PowerShell 5.0+ cmdlets
(bundled with Windows 10/11 by default, the same baseline this app
already assumes for Edge `--app=` mode), so this is a low-risk gap
relative to what's actually been confirmed, but it's still unconfirmed.
A forced `Tls12` was added before the download call specifically to
avoid a known real-world failure mode on older PowerShell/.NET defaults
negotiating TLS with modern servers, even though it couldn't be
exercised here either.

## 4r. Real bug from a real Windows build: --add-data's relative path

The shop owner actually ran `build_exe.bat` on real Windows (Python
3.14.4, `D:\Code\git\Billing`) -- the first time any of this desktop-
packaging work hit real Windows rather than this project's own Linux
environment -- and it failed at step 4/7:
`ERROR: Unable to find 'D:\Code\git\Billing\build\frontend\dist' when
adding binary and data files.`

This was a real bug in `build_exe.bat` itself, not a shapely/pyproj
issue. `--add-data "frontend\dist;frontend_dist"` used a path relative
to the current directory -- but PyInstaller resolves a relative
`--add-data` source relative to `--specpath` (`build\`), not to
wherever the script is run from, so it looked for
`build\frontend\dist` instead of the real `frontend\dist` next to the
script. Fixed: capture `%CD%` before `--specpath build` changes what
"relative" means, and pass `%CD%\frontend\dist` (an absolute path) to
`--add-data` instead.

This exposes that §4o's "ran the exact command build_exe.bat uses"
claim about testing the PyInstaller build in this project's own Linux
environment wasn't quite accurate: the ad-hoc command actually run
there used an absolute source path from the start (`$(pwd)/frontend/
dist`), written slightly differently from what got committed into
`build_exe.bat` itself (`frontend\dist`, relative) -- close enough to
validate the overall pipeline (hooks, bundling, the frozen binary
working end to end) but not identical, and that one-character-class
difference is exactly what broke on real Windows. Re-verified after the
fix: rebuilt the frontend, reran the corrected PyInstaller command
(`--add-data "$(pwd)/frontend/dist:frontend_dist"`, matching what
`build_exe.bat` now actually contains) -- built cleanly, and running the
resulting binary from a bare directory with no source checkout served
the real SPA (`GET /` -> 200 `text/html`), passed `/api/health`, and
logged in as the seeded admin, same as §4o's original check.

Take-away carried forward: a claim of "ran the exact command X uses" is
only true if the string is copy-pasted from the actual file, not
retyped close-enough from memory -- worth being more literal about
that going forward, since this is exactly the kind of gap real-machine
testing catches that a same-environment smoke test can miss.

## 4s. Production hardening: no source code reaches the customer, exact installer name

Follow-up: "The customer must receive only the compiled/packaged
application through a single NSIS `Pushkar-Irrigation-Setup.exe`. Do
not include or expose the project's source code, development files,
`.py` source files, React source, node_modules, `.env` secrets, API
keys, Git files, or development configuration." Two parts: rename the
installer to the exact filename asked for, and actually *prove* the
existing pipeline doesn't leak anything it shouldn't -- rather than
assume it, since nobody had audited the frozen binary's actual contents
before.

**Renamed** the NSIS `OutFile` (and every reference to it in
`build_exe.bat`/README) from `PushkarIrrigationSetup.exe` to
`Pushkar-Irrigation-Setup.exe`, matching exactly what was asked for.

**Audited the frozen binary's actual contents**, not just its build log:
built for real (frontend `vite build`, then the exact PyInstaller
command `build_exe.bat` runs), then used PyInstaller's own
`pyi-archive_viewer --list --recursive` to list every single file/module
packed inside -- both the top-level CArchive and everything nested
inside the compiled `PYZ.pyz` bytecode archive. Grepped that full
listing for anything that shouldn't be there:
- **No `.git`, no `README`/`CHANGELOG`, no `backend/tests/*.py`, no
  `conftest.py`, no `.venv` paths, no `node_modules`, no `.env`.** None
  of these were ever added to any `--add-data`/`--add-binary` in the
  first place (only `frontend/dist`, the already-built/minified output,
  ever is), so this confirms the build genuinely never touches them, not
  just that nobody added them on purpose.
- **This project's own backend code (`app.main`, every router/service/
  model) is compiled bytecode inside `PYZ.pyz`**, not loose readable
  `.py` files -- confirmed directly: a full-listing grep for any loose
  `'....py'` entry (as opposed to something compiled into the PYZ blob)
  returned zero matches after the fix below. Verified this is genuinely
  unreadable-as-source by design: PyInstaller stores pure-Python modules
  as marshaled bytecode inside the PYZ archive, the same mechanism
  Python's own `.pyc` compilation uses, not as plaintext.
- **A real problem, found and fixed**: `--collect-all uvicorn` (added
  earlier so PyInstaller's static analysis wouldn't miss uvicorn's
  runtime-selected protocol implementations) turned out to also pull in
  uvicorn's own **source** `.py` files as loose, individually-readable
  files inside the archive (`uvicorn/server.py`, `uvicorn/workers.py`,
  every `protocols/*_impl.py`, etc. -- confirmed by listing them
  directly). This is third-party open-source code, not this project's
  own, but it's still literal `.py` source files shipped loose, which is
  exactly what was asked not to do, and unnecessary bloat besides.
  Switched to `--collect-submodules uvicorn` instead -- gets the same
  "nothing missing at runtime" guarantee (every submodule still gets
  bundled) but compiles them into the archive like the rest of the app,
  instead of copying their source. Re-verified after the fix: zero loose
  `.py` files of any kind anywhere in the rebuilt archive.
- **A minor stray also found and fixed**: `numpy._pytesttester` (part of
  numpy, pulled in transitively for `shapely`/`pyproj`'s geometry math)
  does a *guarded* `import pytest` inside a method body only reached if
  something calls `numpy.test()` -- which this app never does -- but
  since `backend/requirements.txt` lists `pytest` too (for this
  project's own test suite) and the build venv installs from that same
  file, PyInstaller's static analysis saw pytest as importable and
  pulled in a small `_pytest` stub (`_pytest`, `_pytest._version`,
  `_pytest.outcomes` -- 4 entries). Added `--exclude-module pytest
  --exclude-module _pytest`; confirmed safe first by reading
  `numpy/_pytesttester.py`'s actual source -- the only `import pytest`
  in that file is inside the `test()` method body, never at module
  import time, so excluding it can't break anything this app's own code
  path actually exercises. Re-verified: the real `_pytest` package is
  gone from the rebuilt archive; only `numpy._pytesttester` itself
  remains (numpy's own compiled module, not pytest).
- **Checked for secrets/keys directly**: `strings` over the final
  `Pushkar-Irrigation-Setup.exe` for `SECRET_KEY`, AWS-style access-key
  patterns, and `api_key=`-style assignments, plus a repo-wide check for
  any `.env` file at all (there is none, and it's already `.gitignore`d)
  -- nothing found. This app has no secrets to leak in the first place:
  session tokens are DB-backed random values generated at runtime
  (`app/services/auth.py`), not a baked-in signing key.
- **Checked for leaked absolute source paths**: `strings` over the final
  installer for this sandbox's own path (`/home/user/Billing`) and the
  shop owner's real Windows path from their build log
  (`D:\Code\git\Billing`) -- neither appears anywhere in the compiled
  binary.

Rebuilt the NSIS installer with the corrected payload and the new
filename, and re-ran the exact same standalone verification as §4o/§4r
against it (not the intermediate PyInstaller output -- the actual
`Pushkar-Irrigation-Setup.exe`'s embedded payload, extracted and run
from a bare directory with no source checkout anywhere on the machine):
`GET /` and `GET /reports` both 200 `text/html` (real SPA, deep-link
fallback working), `POST /api/auth/login` with the seeded admin
credentials returning a real session. `backend/tests/`: full suite
re-run unchanged (**97 passed**) -- none of this touches application
code, only the PyInstaller/NSIS build commands.

**What this could not do, and why**: the request also asks to "verify
that the installed application works independently on a clean Windows
PC without the development environment." This project's own environment
is Linux with no Windows and no Wine, so nothing here can run an actual
`.exe`/installer, ever -- every verification above used PyInstaller's
Linux-target build (a real ELF binary produced by the exact same
command and inputs `build_exe.bat` uses on Windows) as the closest
available proxy, the same limitation documented since §4o. A genuinely
"clean Windows PC" test -- one that's never had Python, Node, or this
project's own checkout on it -- has to be done by someone with an actual
Windows machine. The checklist for that is in README's "Running it"
section: install to a fresh user account or VM, confirm the app opens
with no console errors mentioning a missing `.py`/module, confirm
Explorer's file properties on the installed `.exe` shows no obvious
source paths, and confirm uninstalling via "Apps & Features" removes it
cleanly.

## 4t. Fresh-install onboarding, friendlier location dropdowns, no console window

Follow-up covering several distinct asks in one message: "I need fresh
application where I need to set all the tings sop name, and all... I am
giving this applcation to the customer who wnats use on his shp for
illng"; "Talukas and villages are not lised. Apprpriate village shold
ccome under the disrict selectd"; "I dont ant to run or applcation
shuld be command prompt., This is not the good installtion shuld be
user friendly." A fourth ask (restyle the UI to match a reference
screenshot from a different, commercial application) is large and
under-specified enough that it needed to be scoped with the shop owner
directly rather than guessed at -- not implemented in this round.

**Fresh install, no leftover business identity.** `app/seed.py`'s
`_seed_settings` seeded this project's own real business details
(shop name, mobile, address) as the default `Settings` row -- fine
when this was a single build for one shop, wrong now that it's
distributed to other dealers: every fresh install would start out
printing *this* project's shop details on a different dealer's papers
until they noticed and changed them. Blanked it (`shop_name=""`,
`mobile=None`, `address=None`), kept only the genuinely
dealer-agnostic defaults (standard GST split, FY starting April,
`ui_language`), and changed `invoice_prefix` from `"PSH"` (Pushkar-
specific) to the generic `"INV"`.

New `frontend/src/layout/SetupBanner.tsx`: shown on every page except
Settings itself whenever `Settings.shop_name` is blank, naming exactly
what's missing and linking straight to Settings; disappears the moment
a name is saved (`Settings.tsx` now invalidates the shared `["settings"]`
query on save so the banner's own fetch picks it up immediately, no
navigation or reload needed).

`tests/test_papers.py`'s tax-invoice test previously relied on the
seeded shop name/mobile appearing in the printed paper -- now blank by
design, so that test would have silently stopped testing what it
claimed to. Fixed by having the test set its own `shop_name`/`mobile`
via `PUT /api/settings` first, which is a more robust test anyway (it
no longer depends on global seed content at all, just proves the paper
reads live Settings).

**Location dropdowns: the empty state now says what to do**, instead of
just looking broken. `frontend/src/features/farmer-filing/
AddLocationInline.tsx` gained an `emptyHint` prop: when the parent
component (`FarmerFilingWizard.tsx`) already knows a selected district's
taluka list (or a selected taluka's village list) came back empty, the
"+ Add" control now opens itself automatically with an explanatory line
above it ("No talukas on file yet for this district — add the one your
farmer is in:") instead of sitting collapsed behind an easy-to-miss
text link. A `key={farmer.district_id}` /
`key={farmer.taluka_id}` on each `AddLocationInline` forces a fresh
mount whenever the selected parent changes, so switching from an empty
district to a populated one collapses it back down correctly.

One real bug caught while building this: the very first implementation
computed `emptyHint` and used it only as `useState`'s *initial* value --
but at the instant a new district is selected, the taluka list query
hasn't resolved as empty yet (it's still loading), so that initial
render's `emptyHint` was still falsy and the form never opened, even
after the query came back empty moments later (`useState`'s initial
value is a snapshot, not tracked going forward). Fixed with a
`useEffect(() => { if (emptyHint) setOpen(true) }, [emptyHint])`
alongside it. Caught by actually testing this live rather than trusting
the code: the Playwright check below returned `false` for "hint
auto-shown" on the first attempt, which is what prompted looking for
the race in the first place.

**No visible console window, and closing the app window quits it.**
`desktop_app.py` previously left a plain console window on screen with
status text and "close this window to stop the app" -- functional, but
exactly what "not user-friendly... shouldn't be command prompt" is
about. Now:
- `_hide_console()`: on Windows, hides the console window immediately
  on startup via `ctypes` (`GetConsoleWindow` + `ShowWindow(hwnd, 0)`).
  Still built with a console subsystem, not `--windowed` -- PyInstaller
  GUI-subsystem builds have their own known `print()`/stdout-buffering
  gotchas, and keeping a console (just hidden) sidesteps that risk
  entirely while still getting the "no visible window" result asked
  for.
- `_redirect_output_to_log_file()`: since nothing printed is visible
  any more, it goes to `%LOCALAPPDATA%\PushkarIrrigation\app.log`
  instead -- more useful for troubleshooting than a console window a
  shop owner would have to screenshot mid-problem anyway.
- The app-mode browser window is now launched with its own
  `--user-data-dir` (isolated Edge/Chrome profile under the app's data
  folder). Needed for the next part to be reliable: without it, if the
  user already has Edge open for normal browsing, `--app=` can hand the
  new window to that already-running process instead of the one this
  code just launched, and the process this code actually holds a handle
  to exits almost immediately -- taking down the whole app right after
  opening it, while the window the user is actually looking at stays
  open, untracked, under a different process.
- `main()` now calls `.wait()` on that isolated browser process and
  exits the whole app (`os._exit(0)`) the moment it returns -- closing
  the app's window is now the entire "how do I quit this" story, same
  as any other desktop program, no console or tray icon needed. Falls
  back to the old "keep running, no auto-quit" behavior only if neither
  Edge nor Chrome could be found at all (rare on a real Windows 10/11
  machine) -- the log file says so explicitly in that case, since
  there's no way to tell the user in-app at that point.

`backend/tests/`: full suite re-run unchanged (**97 passed**) -- none of
this touches request-handling code.

Verified as far as this environment's constraints allow (documented
since §4o): the frontend changes were checked live with Playwright
against a real running server -- fresh-seed Dashboard shows the setup
banner with the exact copy above, clicking through lands on Settings
with the banner correctly absent there, saving a shop name makes the
banner disappear on the very next page view with no reload; Thane
(seeded with zero talukas) auto-opens the add-taluka form with the
empty-state hint the instant it's selected, while Pune (seeded talukas)
does not. The `desktop_app.py` changes were run both unfrozen and as a
real PyInstaller build (same as §4o/§4s): console-hiding is a guarded
no-op on this Linux environment (confirmed it doesn't error, not that
the window actually hides -- there's no Windows console here to hide),
log file correctly created with real startup/seed/serving output, and
the server itself still serves the SPA/API/login correctly afterward.
What could not be verified here, because it depends specifically on
real Windows process/window behavior: whether hiding the console
window actually looks right on screen, whether `--user-data-dir`
genuinely produces an isolated process Python can `.wait()` on when a
real Edge/Chrome is involved, and whether closing that window really
does terminate the whole app rather than leaving an orphaned
`PushkarIrrigation.exe` running invisibly in the background --
checking Task Manager for exactly that after closing the app window is
the single most important thing to verify on the next real Windows
test, more so than anything else in this section.

## 4u. Design-system pass: shared card/sidebar/dashboard polish

Follow-up: "Like these we need UI" with a screenshot of a different,
commercial dealer-management app ("DRIP" by KrushiSoft Technologies)
showing a "Quotation Dashboard" -- coloured-accent stat tiles, a
one-line plain-English summary, breakdown cards, a recent-activity
feed, a dark grouped sidebar. Asked to scope how far this should go
(AskUserQuestion: just Dashboard / Dashboard+shell / full app / skip);
answer was "Full app restyle."

Comparing structurally first: this app's existing design language
(`index.css`'s `.pk-card`/`.pk-stat-card`/`.pk-btn`/`.pk-table`/
`.pk-badge` primitives, dark gradient sidebar with the same
MAIN/SCHEME/ADMINISTRATION-style grouped sections, a TopBar with
search + language toggle + user menu) was already close to the
reference's own component family, not a different one -- card+shadow
surfaces, colour-accented stat tiles, pill buttons. What the reference
had that this app didn't: an active-nav-item that reads as a solid
highlighted row rather than a subtle gradient overlay, per-stat
explanatory subtext, a plain-language one-line page summary, and two
dashboard card patterns entirely missing here -- a "by X" breakdown
list and a "lately" recent-activity feed. (Its trial/licence banner
was deliberately not copied -- that's a real licensing feature this
app has no backend for; copying its look without the substance would
be a non-functional, actively misleading UI element.)

Given "full app restyle" but a single reference screenshot of one
page, the highest-leverage, lowest-risk path to a consistent result
across every page (not just Dashboard) was refining the *shared*
primitives every page already consumes, rather than bespoke-rewriting
each of the ~20 page files individually:
- `.pk-nav-link.active`: solid highlighted background (was a subtle
  gradient wash) with an inset border, closer to the reference's own
  active-row treatment; added `.pk-nav-badge` for a future count pill
  if ever wired up (not used yet -- no page currently has a real count
  to show there, and a fake static badge would be worse than none).
- New shared card patterns any page can now use: `.pk-page-header`/
  `.pk-page-summary` (title + one-line summary, matching the
  reference's own top-of-page copy), `.pk-card-title-row` (title +
  right-aligned muted explainer on the same line, exactly the
  "By scheme · PoCRA, DBT, or the shop's own counter" pattern),
  `.pk-breakdown-row`/`.pk-breakdown-empty` (label-left, amount-right
  list rows) and `.pk-activity-row` (date/name left, amount/status
  right) for a "lately" feed, `.pk-select-pill` for a future filter
  dropdown in that same visual language.
- `Dashboard.tsx` rebuilt using all of the above as the flagship
  example: a page title + a real, computed one-line summary ("N
  quotation(s) written and not billed yet, worth ₹X so far" /
  "No quotations waiting to be billed right now" when N is 0); each
  stat card gained real explanatory hint text; two new cards -- **By
  scheme** (quotations grouped by their real `scheme_id`, resolved to
  the scheme's actual bilingual name via `/api/schemes`, sorted by
  value) and **Lately** (the 5 most recent quotations with real
  farmer names resolved from `/api/farmers`, amount, and status, plus
  a "Quotation book" link to the full list) -- neither of which existed
  on this dashboard before at all, not just restyled. The existing
  pre-sanction-expiring and recent-farmers cards were kept as-is
  (already real, working features, not touched just to touch them).

This is a deliberate scoping call, stated plainly rather than silently:
every OTHER page (Purchase, Sales, Reports, Farmer Filing, Settings,
etc.) picks up the sidebar/card/table/button refinements automatically
since they already build on the same shared classes, but none of them
were individually rebuilt with bespoke new card layouts the way
Dashboard was -- doing that for every page in one pass, for a "full app
restyle" scoped from a single screenshot of one unrelated app's one
page, would have meant guessing at a page-specific layout for pages the
reference never showed at all (there's no reference for what a
"DRIP-style" Purchase Register or Reports page would even look like).
If specific other pages need the same bespoke-card treatment Dashboard
got, that's a scoped follow-up, not a blind guess.

`backend/tests/`: unaffected (**97 passed** unchanged) -- purely a
frontend change; `frontend/src/i18n/{en,mr}.json`: 18 new keys, parity
checked (284/284, `set()`/`set()` both directions).

Verified live, not just by reading the diff: seeded a fresh database,
logged in, and screenshotted the Dashboard in both languages. Empty
state: the new page header/summary/By-scheme/Lately cards all render
correctly with honest "no quotations yet" copy rather than an empty or
broken-looking layout. Then created a real farmer and a real quotation
through the actual API (the same `POST /api/farmers` +
`GET .../materials-by-area` + `POST /api/quotations` flow
`test_quick_quotation.py` exercises, not fabricated data) and
re-screenshotted: the summary line correctly read "1 quotation(s)
written and not billed yet, worth ₹21,318 so far", By scheme showed
"No scheme · 1 quotation(s) — ₹21,318" (this test quotation was never
filed under a scheme, and the row correctly says so rather than
guessing one), and Lately showed the real farmer name, date, amount,
and status. Re-ran the same check in Marathi (the app's default
language) with no toggle needed: every new string rendered correctly
translated, laid out without overflow or clipping at 1500px width.

## 4v. NSIS removed entirely -- the installer is now pure Python

Follow-up: "it still uses nsis." §4q made NSIS optional-to-install
(auto-fetched a portable copy if missing) but the installer itself
(`installer/pushkar.nsi`) still needed NSIS's own compiler to build it
at all. Asked to remove it outright rather than just make it easier to
obtain.

Replaced the whole NSIS step with a second small PyInstaller build.
New `backend/setup_app.py`: frozen the same way `desktop_app.py` is,
with the just-built `PushkarIrrigation.exe` and `installer/pushkar.ico`
embedded inside it as bundled binary data (`--add-binary`). Run, it:
- Copies both out of itself into
  `%LOCALAPPDATA%\Programs\PushkarIrrigation`.
- Creates a Start Menu shortcut and a Desktop shortcut. No `pywin32` or
  any other extra package for this -- a short, disposable VBScript
  handed to `cscript` (the Windows Script Host, built into every
  Windows install) does the actual `.lnk` creation via
  `WScript.Shell`'s `CreateShortcut`/`Save`, the same dependency-free
  technique real installers have used for this for decades.
- Registers a real "Apps & Features" entry under
  `HKEY_CURRENT_USER\...\Uninstall\PushkarIrrigation`, with
  `UninstallString` pointing at `PushkarIrrigation.exe --uninstall`.

`desktop_app.py` (the app itself) gained that `--uninstall` handling:
removes the Start Menu folder, the Desktop shortcut, and the registry
key; asks whether to also delete the saved data; then hands off to a
short detached `cmd` that waits 2 seconds and deletes the install
directory (containing the very `.exe` that's currently running) --
the standard workaround for a Windows program that needs to delete
itself, since a running `.exe` can't remove its own file or the folder
holding it while still executing. The installed app is its own
uninstaller this way, rather than needing a second shipped binary just
for that.

`installer/pushkar.nsi` deleted; `installer/pushkar.ico` kept (still
the icon for both the app and the installer). `build_exe.bat`'s entire
NSIS-detection/download block from §4q is gone -- it now just runs
`pyinstaller` a second time, against `setup_app.py`, immediately after
building the app itself.

One real, non-obvious problem worked through: `winreg` (needed for the
uninstall registry entries) doesn't exist at all outside Windows, so a
plain `import winreg` at module level would make PyInstaller's static
analysis fail to resolve it when building anywhere else -- which
matters because this project's own environment is Linux, and losing
the ability to smoke-test *any* part of this file here (as has been
done for every desktop-packaging change so far) would be a real
regression in how much could be verified before the shop owner's next
Windows attempt. Fixed by calling it via
`importlib.import_module("winreg")` instead of a static import in both
files -- resolved dynamically at actual runtime (works exactly like a
normal `import winreg` when this genuinely runs on Windows, where the
module exists), but invisible to PyInstaller's build-time AST scan, so
the Linux build here succeeds too.

Verified for real, not just written: built `desktop_app.py` (with the
new `--uninstall` code path) via the exact PyInstaller command
`build_exe.bat` now uses -- succeeded with no winreg-related errors,
and the resulting binary still serves the SPA/API/login correctly,
confirming the new code path didn't break the existing one. Then built
`setup_app.py` the same way, with the just-built `PushkarIrrigation.exe`
and `pushkar.ico` embedded via `--add-binary` -- also succeeded cleanly;
the resulting `Pushkar-Irrigation-Setup` binary is ~59.8 MB (the ~53 MB
app payload plus its own small Python runtime and the icon), confirming
the embed is real and not a stub. Ran the built installer directly on
this Linux environment and confirmed its own platform guard: it prints
"This installer is for Windows only." and exits cleanly rather than
attempting anything -- the correct, safe behavior on a platform where
none of the shortcut/registry logic could possibly work.

What could not be verified here, because none of it can execute
outside Windows at all: whether `cscript` actually produces working
`.lnk` files from that VBScript, whether the registry entry actually
shows up correctly under Settings → Apps, and whether
`--uninstall`'s deferred self-delete genuinely removes the install
directory a couple of seconds after the process exits rather than
failing silently (e.g. if the 2-second `timeout` isn't long enough on a
slower disk, or if Windows hasn't yet released its lock on the running
`.exe`'s own file when `rmdir` runs). These are the specific things to
check on the next real Windows attempt: install, confirm the Start
Menu and Desktop shortcuts actually open the app, confirm "Pushkar
Irrigation" appears correctly under Settings → Apps with a working
Uninstall button, then uninstall and confirm the install directory is
actually gone (not just the shortcuts/registry entry).

## 4w. The first real Windows build — via CI, not this project's own environment

Follow-up: "https://www.krushisoft.in/downloads/ see how we download and
get direct app." KrushiSoft's own DRIP app distributes via a public
GitHub repo of built releases (`krushisoft/KrushiSoft-Drip-Releases`) —
customers get a direct download link, no build step. Everything this
project's desktop-packaging work had produced up to this point could
only be verified as a Linux-equivalent proxy for a Windows build, since
this project's own environment is Linux and PyInstaller doesn't
cross-compile — every one of §4o, §4q, §4r, §4s, §4v explicitly says so.
`.github/workflows/build-windows.yml` closes that gap for real, using
GitHub's own `windows-latest` Actions runner — an actual Windows
machine this project can actually use, matching the same GitHub-
Releases-as-distribution model KrushiSoft uses.

The workflow runs `build_exe.bat`'s exact commands (frontend build,
both PyInstaller passes) on that real Windows runner, then goes one
step further than a build check: it actually **starts** the built
`PushkarIrrigation.exe` and sends a real HTTP request to
`/api/health`, failing the whole job if the app doesn't come up and
respond within 10 seconds. Two ways to trigger it: pushing a version
tag (`v*`) also publishes a GitHub Release with both `.exe` files
attached — a direct download link, the actual thing this follow-up
asked to see; running it manually (`workflow_dispatch`) attaches the
same build to that run as a downloadable artifact instead, no tag
needed.

**A real GitHub platform constraint hit immediately**: Actions only
discovers `workflow_dispatch`-triggered workflows from the repository's
*default* branch (`main`) — dispatching a workflow that exists only on
a feature branch 404s, confirmed directly
(`list_workflows` on this repo returned `total_count: 0` right after
pushing the file only to `claude/keen-pasteur-603k79`). Asked the shop
owner how to proceed (push the workflow file alone to `main`, or push a
real version tag to trigger it via the tag-push path instead, or wait);
they chose the tag. Pushing a tag with this session's own git
credentials then hit a *second* real constraint: `git push origin
v1.0.0` returned a 403, while ordinary branch pushes to the exact same
remote succeed without issue (confirmed by pushing this section's own
commits) — this session's credentials can push branches but not tags,
and no tool available in this session can create a tag or a release
directly either (the GitHub MCP toolset here has read-only tag/release
access — `get_tag`, `list_tags`, `get_release_by_tag`, `list_releases`,
`get_latest_release` — but no create/write equivalent). Fell back to
the still-useful path this session's tools could actually do: pushed
only `.github/workflows/build-windows.yml` itself to `main` (verified
narrowly — none of the app/UI changes still on the feature branch),
confirmed it was now discoverable (`list_workflows` → `total_count: 1`),
and ran it via `workflow_dispatch` against the feature branch instead.
**A real tag push, and the public GitHub Release it would trigger, is
still something the shop owner needs to do themselves** — `git tag
v1.0.0 && git push origin v1.0.0` from a machine with real push rights,
or drafting a release from GitHub's own web UI, both work with the
workflow already in place.

**First run: failure — and a real bug it caught immediately.** The
`PushkarIrrigation.exe` build succeeded completely on real Windows (a
big result on its own — confirms `shapely`/`pyproj`'s native libraries,
the risk flagged since §4o, actually do bundle and load correctly on
genuine Windows, not just this project's own Linux proxy). The second
build (`Pushkar-Irrigation-Setup.exe`) failed:
`FileNotFoundError: Icon input file
D:\a\Billing\Billing\build\installer/pushkar.ico not found`. Exactly
the same class of bug as §4r's `--add-data` fix: `--icon`'s path is
*also* resolved relative to `--specpath` (`build\`), not the working
directory, and `--icon installer\pushkar.ico` (relative) had been added
straight into `build_exe.bat`/the workflow when the icon was wired in,
without re-running the exact local verification command afterward —
precisely the mistake §4r's own closing lesson warned about repeating,
and it repeated. Fixed the same way: `--icon "%CD%\installer\
pushkar.ico"`. This time, actually re-verified before pushing again:
rebuilt both `PushkarIrrigation` and `Pushkar-Irrigation-Setup` locally
with the *exact* corrected multi-line command, copy-pasted from the
fixed file rather than retyped, confirmed the fatal error was gone
(Linux just ignores `--icon` with a warning, since icons aren't a Linux
concept, but the path itself now resolves without erroring) and the app
still served correctly — before touching CI again.

**Second run: success — every step.** Re-triggered against the fixed
commit; all 11 steps passed, including the actual health-check smoke
test (`Invoke-WebRequest` against `http://127.0.0.1:8000/api/health`
on the real Windows runner, after starting the real built `.exe` there
and waiting 8 seconds — genuinely got `200`, not assumed). Run:
<https://github.com/sankhalapranav/Billing/actions/runs/35422870925>.
Build artifact (`pushkar-irrigation-windows`, both `.exe` files,
~84 MB zipped, valid 30 days): downloadable from that run's page, or
via the Actions API
(`GET /repos/sankhalapranav/Billing/actions/artifacts/10578380878/zip`,
requires a signed-in GitHub session with repo access — an Actions
artifact isn't a public link the way a Release asset is, which is the
one remaining reason a real tag/Release still matters for actual
customer distribution).

This is the single biggest gap this project's own environment could
never close on its own, now closed: an actual, automated, repeatable
Windows build of this app exists and has been run and passed on real
Windows at least once. What it does *not* yet cover, and still needs a
human on a real Windows machine to check (the CI runner has no
interactive desktop session, so it can build and hit an HTTP endpoint,
but can't click things): the installer's actual install experience —
does `Pushkar-Irrigation-Setup.exe`'s `cscript`-generated shortcuts
really open the app, does it really show up correctly under Settings →
Apps, does closing the app's own window really quit the whole process
rather than leaving it running invisibly. Those are exactly the items
§4v already flagged as needing a real human Windows test; this CI run
proves the *build* is sound, not those specific runtime behaviors.

## 4x. The full Maharashtra district/taluka/village master, and auto-locating the map on the farmer's village

Follow-up: "Check whether all district and teir rspective talukas and
theri respective villages are listed in dropdown. I dont want to add it
manually. And file farmer villages is don. Map should automatically show
that illage" -- two asks: (1) pre-populate every district/taluka/village
so the cascading dropdowns in Farmer Filing never need the "+ Add"
fallback for an ordinary Maharashtra address; (2) once a farmer's village
is picked, the field map (§Phase 4) should locate itself there instead of
opening on the state-wide default view.

**(1) was the exact gap §4p's own docstring flagged and deliberately left
alone** ("Maharashtra has ~358 talukas and 40,000+ villages, and this
build has no verified, fetchable source for that full list... making one
up would be exactly the kind of fabricated government data this project
has deliberately avoided elsewhere"). That constraint has now changed,
not the policy: a real, citable source turned out to be reachable from
this environment after all. `lgdirectory.gov.in` itself is network-blocked
here (confirmed again this round), but a full CSV mirror of India's Local
Government Directory, published under the Government Open Data License –
India, is hosted on GitHub at
`github.com/planemad/india-local-government-directory` --
`raw.githubusercontent.com` is reachable even though `github.com` API
calls and most other domains tried this session are not (tested and
confirmed both ways before relying on it). Downloaded
`administrative/{2-district,3-subdistrict,4-village}.csv` directly via
`curl` (26 KB / 394 KB / a 12.9 MB zip unpacking to 66 MB), filtered to
Maharashtra (State Code 27): **36 districts, 355 talukas, 44,595
villages** -- matching the ~358/~40,000+ estimate §4p cited.

Village Marathi names come straight from the dataset's own local-name
column (real government data, not translated/guessed). District Marathi
names reuse this project's own already-verified 36-district dict from the
old seed (including the 2023/2024 renames), now joined onto the dataset's
real LGD codes instead of being a separate hand-typed list. Taluka Marathi
names were the one place the dataset itself falls short -- LGD only
carries taluka names in English. Built a matching pipeline instead of
guessing:
1. A taluka whose name is already verified in this project (10, from the
   old seed) keeps that spelling.
2. A taluka whose name is literally the same word as its own
   already-verified district (14, e.g. taluka "Amravati" in district
   Amravati, or a trivial compound like "Solapur North" -> "सोलापूर
   उत्तर") reuses that verified spelling.
3. A taluka whose name exactly matches a real *village's* English name
   (village names/Marathi spellings are real government data) borrows
   that village's Marathi spelling -- first within the same taluka, then
   statewide. (First attempt at this matched on names with parenthetical
   status suffixes like "(C.T.)"/"(N.V.)" stripped for comparison, which
   leaked the suffix's own transliteration -- e.g. "Aheri" incorrectly
   borrowing "अहेरी सिटी" from a village literally named "Aheri (C.T.)".
   Fixed by only matching against status-suffix-free village names; caught
   by scanning every taluka's output for stray Latin characters after the
   pipeline ran, not by assuming the first version was correct.) This
   covers 186 more talukas (75% + 25% = the two matching tiers together).
4. The remaining 145 talukas (41%) -- almost all taluka-headquarter towns
   or cities, which is exactly why they don't appear in a *village* list
   -- get `name_mr` = the English spelling as an explicit, visible
   placeholder, not a guessed transliteration. Same reasoning as the
   PMKSY subsidy rate (§4i): a wrong Devanagari spelling on an official
   Annexure would look authoritative and go unnoticed; English text where
   Marathi is expected is obviously incomplete and gets fixed instead of
   trusted. `POST /api/locations/talukas` (already the wizard's "+ Add"
   escape hatch) now upgrades a placeholder in place when the same taluka
   name is re-submitted with a real Marathi spelling, instead of silently
   no-op'ing just because the English name already matched.
   `POST /api/locations/villages` got the same upgrade behaviour, for the
   17,918 villages (40%) where the LGD source's own local-name column was
   itself blank for that specific village -- confirmed this is a real,
   patchy gap in the upstream data (67 whole talukas have it blank for
   every one of their villages, 147 partially, 138 fully covered), not a
   parsing bug on this end.

Shipped as `backend/app/data/mh_{districts,talukas,villages}.csv` (1.3 KB
/ 12 KB / 1.8 MB). `seed.py::_seed_locations` now loads these instead of
the old ~10-taluka/4-village hand-typed subset, joins district/taluka
foreign keys by the real LGD codes (not by name, which the 2023/2024
renames would break), and bulk-inserts rather than the old
get-or-create-per-row loop (44,595 individual `SELECT`s on every app
launch would have been a real slowdown). Guarded by a `Village` count
check so the whole CSV-parse-and-bulk-insert pass only runs once ever, not
on every subsequent start: measured 0.54s for the first (full) seed, 0.02s
for a second call against an already-seeded database (idempotency
confirmed, not assumed).

**A second, unrelated latent bug found and fixed while wiring this in**:
`backend/app/services/pipe_lookup.py` reads
`app/data/drip_pipe_lookup.csv` via a plain `Path(__file__)`-relative
lookup, same pattern the new location loader uses -- and neither
`build_exe.bat` nor `.github/workflows/build-windows.yml` had ever passed
`app/data` to PyInstaller's `--add-data`. PyInstaller's static analysis
only follows Python imports, not arbitrary file reads, so a package's own
non-`.py` data files never get bundled unless something explicitly says
so. This meant the packaged `.exe` was silently missing
`drip_pipe_lookup.csv` all along (invisible until something actually
called `pipe_lookup.lookup()`, which the CI smoke test's `/api/health`
check never does) and would now be missing the three new location CSVs
too. Fixed by adding `--add-data "%CD%\backend\app\data;app\data"` to
both `build_exe.bat` and the workflow, alongside the existing
`frontend_dist` entry -- destination `app\data` matches
`Path(__file__).resolve().parent(.parent) / "data"`'s frozen-build
resolution exactly, so no code change was needed in either loader, only
the build command. Not yet re-verified on a real Windows CI run (that
needs pushing and watching a build, which is a separate step) --
flagging this explicitly rather than claiming it's confirmed.

Backend test suite: rewrote `test_locations.py`'s two tests that assumed
the old sparse seed (a district with zero talukas to create one in; a
specific hand-typed village name) since every district now has its real
talukas already. Added tests for the full-seed counts, a genuinely new
taluka still working as an escape hatch, and the placeholder-upgrade
behaviour. Six other test files across the suite (`test_papers.py`,
`test_reference_numbers.py`) had hard-coded the old seed's lowercase
"kekatnibhora" spelling for the master prompt's own reference village --
the real LGD spelling for that same village is "Kekat Nimbore" (confirmed
by finding it under Jamner taluka's own real village list, not guessed);
updated those fixtures/assertions to match. Full suite: **99 passed**,
same count as before this round (no test was deleted, only the ones
tied to the old sparse seed's specific shape were rewritten).

Also manually exercised end-to-end in a real (Chromium/Playwright) browser
against the actual built frontend served by the actual FastAPI backend,
not just via `curl`: logged in, opened Farmer Filing, expanded Land
Details, and confirmed District (37 options incl. placeholder) -> Taluka
(cascades to Jalgaon's real 15 talukas) -> Village (cascades to Jamner's
real 159 villages) all populate correctly with no console errors, using
this session's genuine seeded database, not a mock.

**(2) The map auto-center.** `FieldMap.tsx` already had a manual
place-name search box wired to Nominatim (OpenStreetMap) for exactly this
kind of lookup (§Phase 4) -- reused the identical fetch, just triggered
automatically. Added an optional `suggestedCenter` prop: `FarmerFilingWizard.tsx`
geocodes `"<village>, <taluka>, <district>, Maharashtra, India"` the first
time a village is selected (and only while no field corner has been
pinned yet, so it never overrides pins already placed), and `FieldMap`
flies to that point once per suggestion. Verified via the same Playwright
session: selecting Jamner -> Kekat Nimbore and jumping to the map step
fired exactly one Nominatim request with the correct query string,
threw no console errors, and (this environment's network egress blocks
both `nominatim.openstreetmap.org` and the Esri tile server, same as
every external domain tried all session) degraded gracefully to the
default view when the request didn't complete -- the same fallback
behaviour the existing manual search box already relied on. The live
geocode-and-fly itself needs a real internet connection to actually
confirm visually, which is a real Windows machine's job, not this
sandbox's -- flagged here rather than claimed as fully verified.

## 4y. No seeded business identity in Manufacturing Companies, and a real installer UX bug fixed

Follow-up: "And create deployment environment where I don want any
seeded value r refernce. In run time Appliction should run. And when we
download the installer on windows. Two setup file is downloaded and
installationalli is not happening properly setting page is loading
showing. Direct exe file should be downloaded then how windows insatll
the applation using setup all like that I want. In this deployement
remove all jain irrigation, finolex." -- garbled, but three distinct
asks: (1) no seeded business-identity data at all, specifically calling
out "Jain Irrigation" and "Finolex" by name; (2) confirm the app still
runs correctly at runtime with nothing seeded; (3) a real, reported
install failure -- two files downloaded, installation not completing,
something stuck "loading".

**(1) and (2).** `_seed_companies()` seeded exactly two
`ManufacturingCompany` rows: "Jain Irrigation" and "Finolex Plasson" --
real, actual company names, not placeholders, left over from before this
app was meant to be redistributed to other dealers (same root cause as
`_seed_settings`'s blank shop identity, §4l/4t: a fresh install printing
someone else's real business names on quotations/Annexures until the new
owner notices and replaces them). Removed the function and its call
entirely -- `ManufacturingCompany` now seeds zero rows, full stop, not a
smaller "safer" placeholder list. Confirmed nothing in the app assumes a
company exists ahead of time: grepped the whole codebase (outside
tests, which already create their own throwaway "Jain Irrigation" style
fixtures via `POST /api/manufacturing-companies` rather than relying on
seed data -- no test needed updating) for both names and found only the
now-removed seed line; the frontend's company `<select>` already
defaults to `""` when the list is empty (same pattern as an empty
district/taluka/village dropdown), so a scheme file simply has no
company linked until the dealer adds their own real supplier via
Settings -> Manufacturing Companies (an existing full add/edit UI,
§Phase 9/#15) -- nothing crashes or blocks on the table being empty.
Verified by seeding a fresh database and querying the table directly
(0 rows) and by re-running the full backend suite: **99 passed**, same
as before this round.

**(3) The two-file install failure.** No tagged Release has actually been
published yet this session (the git-tag push itself is blocked by this
session's own credentials -- HTTP 403, confirmed twice, unrelated to the
app). The only builds reachable so far have been `workflow_dispatch`
run artifacts, and `actions/upload-artifact`'s `path:` listed *both*
`PushkarIrrigation.exe` (the portable build) and
`Pushkar-Irrigation-Setup.exe` (the real installer) under one artifact
name -- GitHub always zips an artifact's contents, so downloading it and
extracting the zip hands over two `.exe` files with no indication which
one to run. That matches "Two setup file is downloaded" exactly, and
picking the portable one (which just starts a local web server, no
install step, no shortcuts, nothing that looks like "Setup" completing)
would look exactly like "installation is not happening properly."

Fixed at the root: the artifact upload and the Release's `files:` now
list only `dist_exe/Pushkar-Irrigation-Setup.exe` -- the portable `.exe`
is still built (the installer embeds it via `--add-binary`, so it has to
exist first) but is never uploaded or published anywhere a customer
would see it, in either the workflow-artifact path or the tagged-Release
path. `build_exe.bat`'s own closing message was rewritten for the same
reason -- previously "Done. Two things were built:" listed both as if
either was fine to hand out; now it's explicit that
`Pushkar-Irrigation-Setup.exe` is the one to give the shop and the
portable build is a local intermediate, not a second option. README's
download section got the same correction.

**A second, real bug found while investigating "installation is not
happening properly": `setup_app.py` ended with `input("Launch it now?
[Y/n] ")`.** All the actual install work (copying files, creating
shortcuts, writing the uninstall registry key) happens *before* that
line, so by the time a user reaches it the install is already fully
done -- but a console window silently waiting for a keypress is
indistinguishable, to someone who doesn't know a terminal needs typed
input, from a frozen "loading" screen. That is a completely plausible
match for "setting page is loading showing" on its own, independent of
the two-file confusion above, and would explain someone giving up and
closing the window (or concluding install failed) at the exact moment it
had actually succeeded. Removed the prompt: the installer now launches
the app automatically and unconditionally, prints a closing confirmation,
and exits after a short fixed pause -- no keypress required anywhere in
the normal install path. The one remaining `input()` in the whole
install/uninstall flow (`desktop_app.py`'s uninstall step, "Also delete
your saved data? [y/N]") is left alone -- it's a real yes/no question
with consequences either way that genuinely can't be defaulted safely,
asked only when the shop owner has deliberately gone to Settings -> Apps
-> Uninstall, not encountered mid-install; its own trailing "Press Enter
to close" was replaced with the same fixed-pause pattern, since that one
had no reason to require a keypress either.

**Not yet re-verified on a real Windows machine or a real CI run** --
these are all real, identified bugs with a specific, defensible fix
(confirmed by reading exactly what runs in what order, not by guessing),
but confirming the installer *feels* right end-to-end still needs an
actual person on Windows, which this environment cannot provide. Flagging
that explicitly rather than claiming the original complaint is proven
fixed.

## 4z. Production-launch audit: remaining hardcoded defaults, the admin-password gap, and a startup-race hardening

Follow-up: "We need to launch tha appliaion to our customer. All things
should be in placed. Appliaction shold be in producton enrionment. All
hardcoded stuff should be removed applicaion should be run in runtime."
-- a general pre-launch audit request, plus the still-open "127.0.0.1
refused to connect" report from a real customer machine (no `app.log`
supplied yet, so that one specific crash still isn't root-caused -- see
below for what *was* done about it without that log).

**Codebase-wide audit** (grepped the whole backend+frontend for hardcoded
secrets, dev-only config, debug leftovers, and dealer-specific defaults):
- **No hardcoded secret exists anywhere.** Sessions are DB-backed random
  tokens (`secrets.token_urlsafe(32)`), not signed cookies/JWTs, so
  there's nothing in source that could forge a session even though this
  is a public repo. Passwords are PBKDF2-HMAC-SHA256, 260,000 iterations,
  random salt per user.
- **No `.env`/credentials file exists in the tree.**
- **No TODO/FIXME/HACK/console.log/debugger/stray print() leftovers**
  anywhere in `backend/app` or `frontend/src`.
- CORS's dev-only origins (`main.py`) are dead code in the shipped
  desktop build specifically (same-origin, frontend+API one process) --
  confirmed, not assumed: only matters if a networked/multi-PC mode is
  ever built, which isn't supported yet regardless.
- Two real dealer-specific hardcoded defaults found and fixed:
  `SchemeSettings.jurisdiction_town` defaulted to `"Jamner"` (the
  original reference dealer's own town) for both POCRA and PMKSY --
  changed to `None`, same reasoning as the already-blank `shop_name`.
  Currently dead data either way (no paper reads it, no endpoint even
  lets it be changed yet), but not the kind of thing to leave sitting in
  a customer's fresh database. `financial_year` was hardcoded to the
  literal `"2026-27"` -- would have silently gone stale for anyone
  installing this in a later financial year. Now computed via the
  already-existing `ledger.current_financial_year()` at seed time
  instead of a frozen string. Both covered by new
  `tests/test_scheme_settings.py`.
- **The one real, still-open gap: the seeded admin password.**
  `admin`/`admin123` is documented in this project's own public README,
  so it's a genuinely published credential, not a private default --
  and there was no in-app signal that an account was still using it,
  only a doc comment. Added `has_default_password` to
  `GET/POST /api/auth/{me,login,register}` (`auth.py::_me_out`,
  `services/auth.py::has_default_password` -- only ever true for the
  literal seeded `admin`/`admin123` pair, never leaked about another
  user's real password) and wired it into the existing `SetupBanner`
  (the same "fill in your shop details" nudge now also fires "still
  using the starter password" until it's changed, reusing the exact
  `PUT /api/auth/change-password` control already on the Settings page).
  `AuthContext` gained an exposed `refresh()` so the banner clears the
  moment the password is actually changed, in the same session, without
  needing a full page reload -- `Settings.tsx`'s `changePassword()` now
  calls it. Verified end-to-end in a real Playwright/Chromium session
  against the actual built frontend: logged in as the seeded admin, saw
  the password-nudge banner appear once the shop-details one was
  cleared, changed the password, confirmed the banner disappeared.
  Backend: `test_default_admin_password_is_flagged_until_changed` and
  `test_a_freshly_registered_account_is_never_flagged` in
  `test_auth.py`. Full suite: **106 passed**.

**The startup race, hardened without a confirmed root cause.** The
customer's "127.0.0.1 refused to connect" report is still open -- no
`app.log` has been supplied, so the specific crash isn't confirmed. But
re-reading `desktop_app.py::_wait_until_up` surfaced a real, independent
bug class worth fixing regardless: it only checked that uvicorn's TCP
listen socket was *bound* (a raw `connect_ex`), which happens *before*
FastAPI's own lifespan startup (`app/main.py`'s `create_all` +
migrations) has actually run. If that startup work fails for any reason
on a real customer machine (a locked database file mid-scan by security
software, a slow first-run migration, anything), uvicorn tears the
server down and closes that socket again -- but the old check could
already have returned `True` in the window before that, opening a
browser window pointed at a port that's *about* to stop accepting
connections, landing on exactly the browser's own "refused to connect"
page with nothing to explain why. Replaced the raw TCP check with a real
`GET /api/health` request (stdlib `urllib`, no new dependency, 60s
budget instead of 30s to tolerate a slow first-run on an unfamiliar
machine) -- this only succeeds once a request has been served end to
end, closing that whole race class outright, whether or not it's what
this specific customer hit. Also: if startup still fails, the app used
to print to the (invisible, console-hidden) log file and silently exit,
leaving the shop owner staring at nothing -- added `_show_fatal_error()`,
a native Windows `MessageBoxW` (stdlib `ctypes`, no dependency) naming
the log file's exact path, so a genuine failure is now visible instead
of silent. Verified the new readiness check functionally on this
project's own Linux environment (real HTTP health check against a live
uvicorn instance, confirmed it returns `True` correctly) -- the
MessageBox path is Windows-only and, like the rest of this desktop
build's Windows-specific code, could only be reviewed by hand here, not
executed. **Still asking the customer for `app.log`** to confirm whether
this was the actual cause or something else entirely -- this is a real
hardening fix either way, not a claimed resolution of an unconfirmed bug.

## 4aa. Papers styling pass: matching a reference printout's font and layout, not its content

Follow-up: two files attached -- `POCRA-pranav.pdf` and a `Jain-2026-27.xlsx`
-- with "Like this document our application should same layout, same
font and same typing."

**What the PDF actually was, established before touching anything**:
`pdfinfo` showed `Creator: Chromium` / `Producer: Skia/PDF m150`, and the
rendered pages (`pdftoppm`) carry a diagonal watermark and a footer
reading "Generated by KrushiSoft-Drip" on every page -- this is a
browser print-to-PDF export from KrushiSoft's own "DRIP" product (the
same competitor app referenced earlier this session for its general UI),
not an actual MahaDBT government submission. It uses the exact same test
data this whole project already uses (farmer "pranav", kekatnibhora,
Gat 152/2) and the same four documents (Annexure 6, 5, 7, Tax Invoice)
in the same legal structure (all 13 Annexure 7 clauses match) -- but
entirely in English, machine-translated from the same underlying Marathi
government form this project's own `papers.py` already has verbatim
from a real filing. The `.xlsx` is the same "Jain"/2026-27 Purchase-
Sales-Stock register reference already matched pixel-for-pixel earlier
this session (§Phase 9, tasks #32-34) -- Calibri, 11pt, confirmed via
`openpyxl`'s own font metadata; no new work needed there.

**Why the content wasn't touched.** Switching Annexure 5/6/7's actual
wording to English to match this reference would mean abandoning the
one place in the app "getting the wording wrong would actually matter"
(`papers.py`'s own docstring) -- these are legal text submitted to the
department, verbatim from a real approved filing, and a Maharashtra
government scheme portal expects the prescribed Marathi text, not an
English paraphrase from a competitor's trial tool. Rendered both our own
current output and the reference side by side (via `pdftoppm` on the
reference, Playwright/Chromium screenshots of our own generated HTML for
the identical "pranav" test file) specifically to separate *layout and
typography* (safe, worth matching) from *language* (not safe to change) --
confirmed the actual gap was entirely the former: our content was
already correct, just plainer-looking than the reference.

**What was actually changed, all in `print_templates.py` (the CSS shared
by every print surface -- Papers, Quotation, Tax Invoice, and the
Purchase/Sales/Stock register prints all use it) and `papers.py`:**
- Font stack changed to `'Calibri', 'Noto Sans Devanagari', 'Noto Sans',
  Arial, sans-serif` (`PRINT_FONT_STACK`, new). Calibri is a real Windows/
  Office font present on every machine this desktop build actually ships
  to -- it has no Devanagari glyphs at all, so the renderer automatically
  falls through per character to Noto Sans Devanagari for Marathi text in
  the same document, with no extra logic needed for the split. Only
  visually confirmable on a real Windows machine (this project's own
  environment has neither font installed, so screenshots taken here fell
  back further down the stack) -- flagging that plainly rather than
  claiming it was seen rendered in Calibri itself.
- Table/heading polish matching the reference's roomier look: more cell
  padding (4-6px -> 6-9px), light gray header-row shading, bolder
  "AUTHORIZED DEALER" badge, a maroon accent color on Annexure 6's
  "सूची"/"प्रमाणपत्र" section headings, zebra striping on the legend table.
- Annexure 6's layout diagram (SVG, generated from the same real
  projected corner geometry as before -- only the drawing changed, not
  the survey math): added a light grid backdrop, switched to a navy ink
  color, added a dashed "मेन लाईन" segment from the well distinct from the
  solid submains (matching the legend's own dash-vs-solid convention),
  added the two missing corner GPS pins (was 2 of 4) and the missing
  left-side dimension label (was 3 of 4 sides), and a proper compass
  arrowhead for N instead of bare text. Found and fixed a real layout bug
  introduced while adding the new corner labels during this same pass:
  the well icon and the bottom-left corner's GPS label landed on the same
  spot and overlapped illegibly (caught by screenshotting the change, not
  by inspection) -- moved the "विहीर" label to sit beside the well icon
  instead of below it.

Verified via Playwright/Chromium screenshots of the actual rendered HTML
for the same "pranav" test scheme file used throughout this project,
before and after, at each step (including catching and fixing the label-
overlap bug above before calling it done) -- not just reading the CSS.
Full backend suite: **106 passed**, unchanged from before this pass,
confirming none of this touched the actual legal wording or computed
figures, only how they're drawn.

## 4ab. Tax Invoice bilingual printing, and matching a real government Excel register template

Follow-up: three `.xlsx` files attached ("This three excels sheets are
expoerted from purchase, sale, stock book") plus "Bill should have
option print in marathi or english. Authorised Dealrer : Name ... should
be in marathi when trasaltae in marathi."

**What the three files actually were.** Unlike the previous round's PDF
(a competitor trial export), these are genuine government Excel
templates: file 1 is Parishisht 5(अ) (Purchase Register) with **12
month tabs**, each a full page (dealer name+address, dealer's own GST,
month/quarter, GSTR-3B/GSTR-1 filed-on dates, an explicit date range, an
"OPNING BALANCE" row, up to 12 bill rows, a bottom "एकूण" row with live
`=SUM(...)` formulas); file 2 is Parishisht ड (Sales Register), same
month-tab structure; file 3 is the Stock Book, matching what was already
checked pixel-for-pixel earlier this session (§Phase 9). Read with
`openpyxl`, both `data_only=True` (values) and `data_only=False`
(formulas) -- the formula read mattered: it's what revealed "एकूण"
sums only that sheet's own bill rows (`SUM(G15:G27)`, where row 15 is
the always-blank "OPNING BALANCE" label row), i.e. a **plain monthly
total**, not a running closing balance.

**Purchase register print (`register_print.py::render_purchase_register`)
had real, fixable gaps against this reference, found by diffing field by
field:**
- The bottom row was labelled "महिना अखेर शिल्लक" (end-of-month closing
  balance) and used `ledger.py`'s `closing` figure (cumulative across
  months) -- the reference's own formula proves this row should be a
  **plain sum of that month's receipts alone**. This was a real
  correctness bug, not a cosmetic one: a government reviewer comparing
  this figure against their own expectation would see the wrong number.
  Fixed by switching to `receipts` (already computed by `ledger.py`,
  just not the field this template was printing) and relabelling "एकूण".
- GSTR-3B / GSTR-1 filed-on dates: `ledger.py::purchase_register` already
  computes these per month (`get_gstr_filing`, from the `GstrFiling`
  model built earlier this session) -- they simply weren't rendered
  anywhere. Added both lines.
- Added the dealer's own name+address (`वितरकाचे नाव व पत्ता`) and the
  dealer's own GST number (`वितरकाचे जिएसटी क्र.`) -- two fields distinct
  from the authorised *company*'s own name/GST (already shown), which
  this template didn't have a place for before. Both come from
  `Settings.address`/`Settings.gstin`, threaded through from the router.
- Added the "OPNING BALANCE" row (spelling kept exactly as the reference
  has it -- likely the official template's own wording, not a typo to
  silently correct) using the real `opening` figures `ledger.py` already
  tracks, and the month's explicit date range line (`01/04/2026 ते
  30/04/2026`, computed from `fy_calendar_year` + `calendar.monthrange`,
  new).
- Added "कंपनीचे नाव"/"जिएसटी क्र." as per-row table columns (the
  reference repeats these per bill row even though the page header
  already states them once) -- populated with the real values, not left
  blank the way the reference's own sample happened to be.

**Deliberately not changed, flagged rather than guessed:** the Sales
register reference also has a "BALANCE MATERIAL" row after "TOTAL
SALES" that Purchase's counterpart doesn't -- computing it correctly
would mean pulling in Purchase-register totals too (this project's
existing Stock Book already does exactly that), and guessing at its
exact formula from a cell dump without a clearer worked example risked
printing a wrong number on a document meant for the department. Left
Sales register as-is rather than ship an unverified figure; flagging
this open rather than claiming full parity. Also kept "जिएसटीआर १" over
the reference's own "जिएसटीआर १ बी" label -- "GSTR-1B" is a real, different
return from "GSTR-1", and the field this project tracks
(`GstrFiling.gstr1_filed_on`) is paired with GSTR-3B the way GSTR-1
normally is, so the reference's "बी" reads as a copy-paste slip from the
line above rather than what it says on the tin -- a judgment call
documented here rather than silently reproduced.

**Tax Invoice bilingual printing.** Previously always Marathi-labelled
except the "AUTHORIZED DEALER" badge, which was hardcoded English
regardless -- exactly the inconsistency flagged ("Authorised Dealer ...
should be in marathi when translate in marathi"). `render_tax_invoice_
marathi` became `render_tax_invoice(scheme_file, db, lang="mr")`, with
every label (badge, "TAX INVOICE"/"कर पावती", every table header,
section title, and signature line) drawn from a new `TAX_INVOICE_LABELS`
dict keyed by language, plus the crop name switching between
`name_en`/`name_mr`. `GET .../papers/tax-invoice` and `.../papers/all`
both take a language query param (`lang`, `tax_invoice_lang`), defaulting
to Marathi; an unrecognised value falls back to Marathi rather than
erroring. Annexure 5/6/7 stay Marathi-only regardless -- they're fixed
government legal text, not a style choice (§4aa already covered why).
`PapersPanel.tsx` gained a मराठी/English selector next to the Tax
Invoice's own print button (the other three papers keep a plain button,
no language choice to make). Verified visually via Playwright screenshots
of both languages for the same test file -- the badge, title, and every
table column genuinely swap language; location names (village/taluka/
district) stay English in both, which is `_context()`'s own pre-existing
choice, not new here.

**Explicitly not touched, flagged rather than silently left
inconsistent:** the separate Quotation print (`print_templates.py::
render_quotation`) has its own hardcoded-English "AUTHORIZED DEALER"
badge with the same issue this round fixed on the Tax Invoice -- out of
scope for this round (only the Tax Invoice was asked about) but a real,
known follow-up. BOQ line-item names (e.g. "Main / Sub Main Line",
"Control Ball Valve") come from the shop's own product catalog, which
only has English names -- these print as-is regardless of the selected
invoice language; giving the catalog real Marathi names is a separate,
larger undertaking not attempted here.

Backend suite: rewrote three assertions in `test_papers.py` that had
hard-coded the old English-always defaults ("TAX INVOICE"/"AUTHORIZED
DEALER" appearing with no `lang` param), added coverage for the English
mode, the unrecognised-`lang` fallback, and the `tax_invoice_lang` param
on the combined "all papers" document. Added `test_register_print_
marathi.py` coverage for the corrected "एकूण" semantics and the new
dealer-address/GST/GSTR-date fields. **108 passed.**

## 4ac. Amount-in-words on the Tax Invoice

Follow-up request: "In tax invice add aount in words as well."

Added `amount_in_words(paise, lang)` in `print_templates.py`, using the
**Indian numbering system** (crore/lakh/thousand/hundred grouping, e.g.
"बावीस लाख" not "two million") rather than the Western thousand/million
grouping -- this is the convention Indian invoices and cheques actually
use, and the point of the feature. Built from two grouping helpers,
`words_en`/`words_mr`, each recursing crore -> lakh -> thousand ->
hundred -> the last two digits, plus a 100-entry lookup table of Marathi
ones/tens names (`_ONES_MR`, covering every irregular Marathi form from
"अकरा" (11) through "नव्याण्णव" (99) -- Marathi's tens don't compose
regularly the way English's do, so these can't be generated
algorithmically the way `_TENS_EN`/`_ONES_EN` are).

**Flagging honestly, not just running the numbers and moving on:** the
Marathi numeral wording (`_ONES_MR`, and the हजार/लाख/कोटी/शे grouping
words) is written from general/standard knowledge of how Marathi numbers
are conventionally spelled out, the same basis as the taluka-name
transliterations flagged earlier in this document (§4x) -- it has not
been checked against an external authoritative source (e.g. an existing
government-approved invoice that itself prints an amount in words). It
reads as correct and internally consistent, but is worth a spot-check
by the shop owner against a real invoice before being relied on, exactly
per this project's standing rule of never presenting a plausible guess
as a verified fact.

Wired into `render_tax_invoice()`: a new `<div class="amount-in-words">`
line renders right below the totals table, showing `L['amount_in_words']`
("रक्कम अक्षरी" / "Amount in Words") followed by `amount_in_words()` of
the same `grand_total`/"Payable" figure the table above it already shows
in digits -- so the words always match the digits by construction,
they're computed from the same variable, never independently re-entered.
Respects the existing `lang` query param the Tax Invoice already had, no
new parameter needed.

Tested: `test_amount_in_words.py` (new) locks in the Indian-grouping
arithmetic itself (crore/lakh/thousand/hundred boundaries, the zero
case, the paise-omitted-when-exact-rupees case) independent of the
wording-verification caveat above -- these are checkable regardless of
whether the Marathi words turn out to need a native-speaker correction
later. `test_papers.py::test_tax_invoice_shows_amount_in_words_
matching_the_payable_total` (new) renders a real invoice, parses the
printed "देय रक्कम" digit total back out of the HTML, and asserts the
words line is `amount_in_words()` of that exact same figure -- catching
any future edit that lets the two drift apart. **115 passed.**

## 4ad. Fixed: couldn't add a purchase bill with zero manufacturing companies

Follow-up report: "Please delete the manug=facture datials from
applications. I cant add purchase stock as well."

**Root cause, confirmed by reading the code, not guessed:** the earlier
fix that stopped seeding demo "Jain Irrigation"/"Finolex Plasson" rows
(§4y) means a fresh install now starts with **zero** manufacturing
companies. `Purchase.tsx`, `Sales.tsx`, and `StockRegister.tsx` all key
their whole register view off a selected company (`companyId`), read
from a `<select>` populated by `GET /api/manufacturing-companies`. With
that list empty, the dropdown had nothing to select, and the *only* way
forward was a small hint text on a disabled button ("Name a company in
Scheme Settings first") -- easy to miss, and it sends the operator away
from the page they're trying to use. On Purchase.tsx specifically, this
made the whole "Add Bill" flow unreachable: `disabled={!companyId}`
never lets go, and there's no way to get `companyId` set. That's the
literal cause of "I cant add purchase stock as well."

**What "delete the manufacture details" was taken to mean.** Read
literally, deleting the Manufacturing Company entity would break the
per-company Annexure 5(अ)/D/Stock Book register structure the whole
Purchase/Sales/Stock module is legally organised around (§Phase 9,
§4ab) -- these registers exist *per authorised company* because that's
how the government scheme itself requires purchases to be tracked. Not
implemented as a literal deletion for that reason. Read in context next
to "I cant add purchase stock as well" in the same sentence, the much
more likely intent is "the company-detail step is in my way, get rid of
it as a blocker" -- i.e. the same underlying complaint as the purchase
bug, not a second, separate request. Fixed on that reading; flagged here
in case the shop owner meant something more literal, so it's easy to
correct.

**Fix:** a new shared `CompanyPicker` component
(`frontend/src/components/CompanyPicker.tsx`) replaces the plain
`<select>` on all three pages. It still shows the dropdown, but now
sits next to a "+ Add company" toggle that opens a one-field inline
form (name only -- every other `ManufacturingCompanyIn` field is
already optional server-side, confirmed by reading
`routers/crops.py::ManufacturingCompanyIn`) right there on the page.
Saving posts to the existing `POST /api/manufacturing-companies`,
invalidates the shared `["companies"]` query (all three pages re-fetch
the now-non-empty list), and auto-selects the newly created company --
so on a fresh install, the very first thing an operator sees is an
already-open add-company form (`showAdd` initializes to `true` when the
list is empty), and after one save they land straight on a working Add
Bill screen without ever needing to know Scheme Settings exists. No
backend changes needed -- `POST /api/manufacturing-companies` and its
validation already existed (§4y added the matching delete endpoint).

Verified: `npx tsc --noEmit` and `npm run build` both clean; i18n key
parity checked (`common.selectCompany`, `common.noCompaniesYet`,
`common.addCompany` added to both `en.json`/`mr.json`). Not covered by
an automated frontend test -- this project has no frontend test runner
configured (confirmed: no Vitest/Jest/Testing-Library in
`package.json`); verified by reading the resulting component tree and
the existing manufacturing-company backend tests
(`test_manufacturing_company_cml.py`), which already cover the
`POST`/`DELETE` endpoints this component calls.

## 4ae. §4ad's fix wasn't enough: a second empty-list trap, plus a silent no-op

Follow-up report, after §4ad shipped: "Still I cant add purchase bbill."

**§4ad only fixed the first of two identical traps in the same form.**
`AddBillForm` (and `ImportCsvForm`) also require a `Supplier`, picked
from a second dropdown fed by `GET /api/suppliers` -- and nothing in
this app ever seeds a supplier, so that list is *also* empty on a fresh
install, same as the manufacturing-company list was before §4ad. Worse,
`save()` was `if (!supplierId || !billNo) return;` -- picking no
supplier and clicking "Save Bill" did **nothing at all**, no error, no
disabled-state explanation, indistinguishable from the button being
broken. This is almost certainly the literal, still-reproducing cause
of the report: §4ad let an operator get as far as opening the Add Bill
form, and then this second, un-noticed trap stopped them going any
further, with no feedback telling them why.

**Fix, generalizing §4ad instead of copy-pasting it:**
- Factored `CompanyPicker`'s dropdown-plus-inline-add pattern into a
  shared `PickerWithAdd` (`frontend/src/components/PickerWithAdd.tsx`),
  then rebuilt `CompanyPicker` on top of it and added a matching
  `SupplierPicker` (`POST /api/suppliers`, needs only `name`, confirmed
  from `SupplierIn` in `schemas.py`). Wired into both `AddBillForm`'s
  and `ImportCsvForm`'s supplier field in `Purchase.tsx`.
- `AddBillForm.save()` no longer fails silently: missing supplier or
  bill number now sets a visible inline message
  (`purchase.pickSupplierFirst` / `purchase.enterBillNoFirst`) instead
  of a bare `return`, and a failed `POST /api/purchases` (e.g. a
  duplicate bill number, which the backend rejects) now surfaces the
  server's own error text instead of throwing into the void. The Save
  button also disables and reads "Saving..." while the request is in
  flight, matching the pattern already used elsewhere in this app.

**Verified end-to-end against the real backend**, starting from the
exact fresh-install state (both `manufacturing-companies` and
`suppliers` empty) that produced both this report and the original
one: `POST /api/manufacturing-companies {"name": "Test Co"}` -> `POST
/api/suppliers {"name": "Test Supplier"}` -> `POST /api/purchases`
referencing the two new ids -- confirmed `200` with the created
purchase, exactly the sequence the fixed UI now performs when an
operator uses "+ Add company" and "+ Add supplier" inline and then
saves. `npx tsc --noEmit` and `npm run build` both clean; i18n parity
re-checked after adding `common.selectSupplier` / `common.noSuppliersYet`
/ `common.addSupplier` / `common.supplierName` and the three new
`purchase.*` error strings to both `en.json`/`mr.json` (and removing
the now-unused `purchase.importSupplier`, superseded by `SupplierPicker`'s
own label). Backend test suite unaffected (no backend changes this
round) -- still **115 passed**.

## 4af. Reference video re-verification, and closing four gaps it found

The customer sent a fresh screen recording of the reference product
("DRIP" by KrushiSoft Technologies) walking through Quotation Dashboard,
Quotation, Quotation Settings, Scheme Dashboard, Purchase, Sales, Stock
Book, Farmer Files (all 3 steps, including the papers screen), Scheme
Settings, and Shop Details, asking for a "COMPLETE, fully functional"
rebuild matching it and every module in a long feature list, and offered
to change programming language if that would help.

**Frame-by-frame comparison against the current app, not a rebuild.**
Extracted 56 frames (`ffmpeg -vf fps=1/5`) from the ~4:40 recording and
read each one. Confirmed this is the same reference product the whole
app has been built against all along (matching the "KrushiSoft-Drip"
watermark identified earlier, §4aa) -- and that the current app already
mirrors it closely: identical sidebar structure and page names, the
same Annexure 5(A)/D/Stock Book math and month-tab layout already
verified in §4ab, the same 3-step Farmer Files wizard with the same
GPS-corner-picker and drip-design-engine fields, the same 9 BIS
component categories, and the same "How it adds up" explanatory text
already carried over near-verbatim in §Phase 9. Rebuilding any of this
from scratch, in this stack or a different one, would have thrown away
a real, tested (115+ passing tests before this round), already-released
Windows product (v1.0.0–v1.0.2) for no functional gain -- so the
customer was asked directly whether to keep building on FastAPI +
SQLAlchemy/SQLite + React/TypeScript, and confirmed yes, plus asked
separately about a future standalone offline iOS app (their answer: a
real backend port to TypeScript/Node is wanted eventually, so the
backend and the existing React frontend end up in one language -- a
large, separate undertaking not started this round, tracked as a future
initiative rather than folded into today's fixes).

**Four concrete, confirmed gaps found by the frame comparison, all
closed this round** (a fifth item the video showed -- financial year
"Year starts in" as a user-configurable month -- was deliberately
**not** built: India's financial year is fixed by law to April–March,
every Annexure/register in this app already hard-depends on that
(`fy_start_month` sits unused in `Settings`/`seed.py` for exactly this
reason, per `utils/fiscalYear.ts`'s own comment from an earlier pass),
and letting a dealer change it would risk generating wrong government
paperwork -- flagging this rather than silently building a footgun,
same anti-fabrication standard held throughout this document):

1. **Quotation: File Expense + Amount Deposited by Farmer.** The
   reference's Quotation screen has two fields this app's didn't: a
   one-time paperwork charge added on top of what the farmer owes
   (never GST-taxed), and a running record of what the farmer has
   actually paid. Added `file_expense_paise`/`amount_deposited_paise`
   to the `Quotation` model (light-migration-safe, both integer
   defaults, per `db.py::run_light_migrations`'s own backfill
   guarantee), updated `quotation_engine.compute_totals()`'s formula
   to `farmer_payable = grand_total - subsidy + file_expense` (doc'd
   inline, same as the file's existing "validated against the
   reference" formula comment), wired both into `QuotationDetail.tsx`'s
   form and totals table (a Balance Due row only appears once something
   is actually deposited), and into the printed quotation
   (`render_quotation`), with rows that only print when non-zero so an
   old quotation's printout doesn't sprout blank new lines.
2. **Quotation Settings: extended, not rebuilt.** The page already
   existed (a per-size rate-card editor) but was missing three things
   the reference has: an editable Government Rate per size (the
   `Product.govt_rate_paise` column already existed but had no UI or
   endpoint support -- added `govt_rate_paise` as an optional param on
   `PUT /api/products/{id}` and a second input column), an editable
   terms-text block for the foot of every quotation (new
   `QuotationSettings` singleton model/router, same GET/PUT pattern as
   the existing `/api/settings`; `render_quotation` now reads it and
   falls back to the exact previously-hardcoded terms text when blank,
   so nothing changes for a dealer who never visits the new section),
   and default values a new quotation opens with (crop, spacing,
   inline/online, CGST/SGST, file expense) -- deliberately seeded with
   only the generic GST-split defaults, no default crop/spacing, same
   "don't leak this shop's own reference data into every other install"
   reasoning as Scheme Settings' blank `jurisdiction_town` (§4z).
3. **Manufacturing Company: CML fields expanded from 3 to 5, plus two
   contact fields.** The reference's Scheme Settings screen records six
   CML numbers per company (Main Line, Sub Main Line, Lateral, Filter,
   Sand Filter) plus who prepared the layout and the company's mobile
   number; this app only had three (pipe/lateral/filter). Added
   `cml_sub_main_line`, `cml_sand_filter`, `layout_prepared_by`,
   `mobile` to the model/router/frontend table (wrapped in a horizontal
   scroll, same pattern already used elsewhere for wide government-form
   tables). Deliberately **not** wired into the BOQ auto-suggestion
   logic (`BoqTable.tsx`) the way Pipe/Lateral/Filter already are: that
   logic keys off a BOQ row's `component_category`, which has no
   distinct code for "submain" vs "main line" (both are just
   `pvc_pipe`) or for "sand filter" vs "filter" -- auto-suggesting
   correctly would need the material list to distinguish those first,
   which it doesn't yet. Recorded as reference-only for now, said so in
   the UI's own hint text rather than leaving it unexplained.
4. **Government Rates master list.** Covered by item 2's
   `govt_rate_paise` column/UI -- no separate module needed; the
   reference's own "Government Rates" concept is this same per-product
   field, just not editable from this app's Quotation Settings page
   until now.

**Tested:** `test_quotation_file_expense.py` (new, 6 tests) covers the
engine formula directly (file expense added after subsidy, never
taxed), a full create/fetch/update round trip, and the printed view
both showing the new rows when set and omitting them entirely when
zero. `test_quotation_settings.py` (new, 5 tests) covers the singleton
GET/PUT pattern, partial-update semantics, custom terms text actually
reaching the printed quotation, and the seeded no-crop/no-spacing
defaults. `test_manufacturing_company_cml.py` gained a round-trip test
for the four new fields. All light-migration-safe -- confirmed by
running the full suite (which recreates the schema fresh) rather than
assuming; a real existing database picks up the new columns via
`run_light_migrations()` on next launch, same mechanism already
covering every prior column addition in this project. `npx tsc
--noEmit` and `npm run build` both clean; i18n parity re-checked after
adding the new `quotation.*` keys to both `en.json`/`mr.json`. **127
passed** (backend).

## 4ag. Fixing the financial-year numbering bug found while porting to .NET

While porting quotation-numbering logic to the new C# backend
(`dotnet/`, tracked separately in `dotnet/PORT_STATUS.md`), a real bug
surfaced in *this* live app: `app/services/numbering.py::
financial_year_label(datetime.now().year)` stamps a new quotation or
invoice's financial-year label from today's plain calendar year, with
no April cutoff. For a quotation created in January-March, this gives
the *next* financial year's label instead of the correct current one
(e.g. a quotation on 2027-02-10 was numbered "…/2027-28/…" instead of
the correct "…/2026-27/…"). The correct, April-aware logic already
existed elsewhere in this same codebase
(`ledger.py::current_financial_year`, already used for Scheme Settings
defaults and every register's month tabs) -- it just wasn't used for
quotation/invoice numbering, or for the financial year a stock
movement gets tagged with when an invoice is converted.

**Three call sites fixed**, all routed through the same
`current_financial_year()` instead of the separate, buggy
`financial_year_label(datetime.now().year)`:

1. `routers/quotations.py::create_quotation` -- the quotation number itself.
2. `routers/quotations.py::convert_to_invoice` -- the invoice number.
3. `services/stock_engine.py::post_invoice_stock_out` -- which
   financial year a resulting `StockMovement` row is tagged with. This
   one matters more than a cosmetic number: a wrong FY tag here would
   have shown a January-March invoice's stock movement in the wrong
   year's Stock Book, a real register-correctness bug, not just a
   display quirk.

`numbering.py::financial_year_label` itself is now removed entirely --
once nothing called it correctly, it was dead code with a landmine
still in it, not something worth keeping "just in case." Deliberately
left `next_scheme_file_number`'s own plain-calendar-year format alone
(`{SchemeCode}/{Year}/{seq:03d}`, e.g. `POCRA/2026/001`) -- that format
is explicitly documented as calendar-year-based in `numbering.py`'s own
module docstring and was separately validated against the reference
recording, a different, intentional convention from the FY-labeled
quotation/invoice numbers, not the same bug.

**Tested:** `test_financial_year_numbering_bug.py` (new, 3 tests),
patching `app.services.ledger.date` to pin "today" to a January and a
February date (and a control case in April) -- confirms the quotation
number, the invoice number, and the resulting `StockMovement.
financial_year` all land on the correct prior financial year across
the April cutoff, not just that the code runs. **130 passed.**

## 5. What was NOT tested

- **Real government portals were not scraped or called** — by design
  (see README "Government integration"). The four link URLs were
  confirmed correct by cross-referencing the reference recording's own
  Scheme Settings screen, and `bhulekh.mahabhumi.gov.in` was seen loading
  as a real, live government site in the source recording — but this
  build does not itself make that HTTP call, so there is nothing further
  to test here.
- **Live satellite imagery** — the Leaflet/Esri integration is wired
  correctly (verified: tile URL template, attribution, click-to-place-
  corner handler, Map/Satellite toggle) but couldn't be visually
  confirmed with real imagery in this sandboxed, network-restricted build
  environment.
- **Multi-page quotations/invoices, page-numbering on print** — not
  exercised (the test quotation had 9 line items, well within one A4
  page).
- **Concurrent/multi-user use** — this is a single-shop desktop tool
  (per the reference and the Windows launcher); no load or concurrency
  testing was performed or is architecturally relevant yet.
- **The full Maharashtra location master** — only a seeded starter subset
  exists (see README "Known simplifications"); cascading dropdowns were
  tested against that subset, not the full government list.
- **Reports beyond CSV export** — PDF/Excel report formats described in
  the spec are not implemented, so nothing to test there yet.

## 6. Known gaps carried forward (also listed in README)

- Frontend bundle is a single ~570 kB chunk; code-splitting (e.g. lazy-
  loading the Leaflet map bundle) would improve first load but wasn't
  needed to validate functionality.

## 7. [Multi-Business Upgrade] Phase 1 — Baseline audit (2026-12-15)

Pushkar Irrigation is moving from a single-shop tool to a multi-business
(multi-tenant), multi-user ERP, per a new master scope document. Per that
document's own Phase 1 ("Audit and Safety"), this section is the audit
of the *current* system before any schema or auth change, so later
phases have a real baseline to measure against and a clear list of what
breaks if touched carelessly. Every claim below cites the file/line it
came from; nothing here is inferred from the feature list alone.

### 7.1 Source code audit — size and shape

```
backend/app:        11,150 lines  (30 model classes / 11 files, 27 routers, 20 services)
backend/tests:       61 files, 316 tests
frontend/src:        ~45 pages/components across pages/, features/, layout/
```

No ORM/multi-tenant framework, no Alembic, no existing `Business`/`Tenant`
model anywhere — confirmed by reading `app/models/__init__.py` (the
single source of truth for every mapped table) in full. Every table is
implicitly scoped to "the one shop this install serves."

### 7.2 Current functionality — verified, not assumed

Run fresh for this audit, not carried over from an earlier session:

```
cd backend && python -m pytest -q
```
**316 passed**, 0 failed (collected: 316). `npm run build` (tsc -b + vite
build) and `npm run lint` (oxlint) both clean — lint has pre-existing
warnings only, all in either the vendored Tesseract OCR bundle
(`public/tesseract/`) or pre-existing React-hooks/effect warnings
unrelated to this audit, no errors.

### 7.3 Authentication audit (`app/services/auth.py`, `app/routers/auth.py`, `app/main.py`)

- Password hashing: PBKDF2-HMAC-SHA256, 260,000 iterations, random salt
  — a legitimate choice (OWASP's current minimum for this algorithm),
  not a shortcut.
- Sessions are DB-backed (`UserSession` table), checked centrally by
  `require_session` middleware (`app/main.py`) for every `/api/*` path
  except `health`/`login`/`register`/`logout`. This is a genuine
  strength: there is exactly one gate, not 27 routers each
  reimplementing "am I logged in," so Phase 3's business-membership
  check has one place to extend rather than dozens.
- **Gap (brief §4.1):** `POST /api/auth/register` is open to anyone, no
  invitation required, and always creates an `operator` account
  (`app/routers/auth.py:76-98`). The brief calls for invitation-only
  staff creation. This also has no concept of *which business* a new
  self-registered user would join — it can't, today, since there is
  only one.
- **Gap (brief §4.2):** `User.role` is a bare string, checked in exactly
  9 places across all routers (`grep Depends(require_owner)` /
  `Depends(current_user)`), almost all gating on a literal `"owner"`
  check. There is no granular permission model (Manager/Accountant/
  Storekeeper/etc. from the brief) — just owner vs. everyone else.
- No login-history or failed-login-lockout tracking exists yet (brief
  §4.1's "login history," "failed login protection").

### 7.4 Financial calculation audit

- **Farmer outstanding vs. subsidy receivable are already separate
  fields**, not combined — `Invoice.balance_paise` (farmer side,
  `app/models/billing.py:121`) and `SchemeFile.subsidy_claimed_amount_paise`
  / `subsidy_received_amount_paise` (government side,
  `app/models/scheme_files.py:68-69`) are distinct columns on distinct
  tables. This already satisfies brief §17's "never combine government
  subsidy receivable with farmer outstanding" at the data-model level —
  a real strength, not a gap, and nothing here needs to change for the
  multi-business work beyond adding `business_id`.
- **Concrete concurrency gap, confirmed by reading the code, not
  assumed** (brief §16/§27's "concurrent invoice creation" /
  "concurrent stock deductions" tests — TEST_REPORT.md §5 above already
  flagged "no concurrency testing… not architecturally relevant yet,"
  written when this was a single-shop desktop tool; multi-user changes
  that):
  - Every document number (`next_invoice_number`, `next_quotation_number`,
    `next_delivery_challan_number`, `next_cash_sale_number`,
    `next_voucher_number`, `next_credit_debit_note_number` — all in
    `app/services/numbering.py`) is computed as
    `COUNT(*) WHERE number LIKE 'prefix/fy/%'` then `count + 1`, with no
    row lock. Two simultaneous requests can both read the same count and
    both try to insert the same number. The number *column* does have a
    DB-level `unique=True` constraint (confirmed in
    `app/models/billing.py`, `scheme_files.py`, `delivery_challan.py`,
    `voucher.py`, `credit_debit_note.py`), so a real collision cannot
    silently create two documents with the same number — but no call
    site (`app/routers/quotations.py:233-258` checked in full as the
    representative case) catches the resulting `IntegrityError` and
    retries with a fresh number. Today that means the loser of the race
    gets an unhandled 500, not a duplicate number and not a graceful
    retry.
  - `app/services/stock_engine.py::_current_balance` reads the latest
    `StockMovement.balance_after` with a plain `SELECT … ORDER BY id DESC
    LIMIT 1`, no `SELECT … FOR UPDATE`. Two simultaneous stock-out
    postings against the same product can both read the same balance and
    both compute their own "balance after," producing an inconsistent
    running balance (and potentially letting stock go negative despite
    `NegativeStockError`'s check, since that check runs against the same
    stale read).
  - **Why this matters now and didn't before:** at one shop, one owner,
    effectively one person transacting at a time, this was a correct
    judgment call to leave alone. Multi-business multi-user is the
    change that makes it a real risk — Phase 4/7's "concurrent invoice
    creation" and "concurrent stock deductions" tests the brief asks for
    will almost certainly catch this if run as true concurrent requests
    (two threads/processes hitting the same endpoint at once), not just
    sequential calls. Flagging now so Phase 5/7 budgets time for a
    `SELECT … FOR UPDATE` (Postgres; SQLite's locking story differs) or
    an `IntegrityError`-retry loop on every numbering/stock call site,
    not treating it as a one-line fix discovered late.
- GST/subsidy arithmetic itself (not its concurrency safety) was already
  validated against the reference recording's real numbers in §1 above
  and is unaffected by the multi-business work as long as every query
  stays scoped to one business's own rows.

### 7.5 Database relationships audit

- 30 mapped classes, zero `business_id`/tenant column anywhere. `Settings`
  and `QuotationSettings` (`app/models/core.py`) are literal singletons —
  `db.query(Settings).first()` is called throughout the routers, with no
  `WHERE` clause of any kind. This is the single most invasive thing
  Phase 2 touches: every one of those `.first()` calls becomes
  `.filter(business_id == …)`, and the "singleton" shape has to become
  "one row per business."
- **No Alembic.** Confirmed by `find . -iname "alembic*"` → nothing.
  Schema evolution today is `app/db.py::run_light_migrations()`: on
  every boot, it diffs each ORM-declared column against the live table
  and runs `ALTER TABLE … ADD COLUMN` for anything missing, backfilling
  only a plain scalar default (already fixed one real bug this way —
  `User.is_active` reading back `NULL`/falsy for pre-existing rows,
  documented in the function's own docstring). This mechanism can add a
  new nullable `business_id` column safely, but it cannot do the
  Phase-2-required data migration itself ("create the initial Pushkar
  Irrigation business, backfill every existing row's `business_id` to
  it, then make the column `NOT NULL`") — that needs a one-time, custom
  script, run once, separate from the generic per-boot diff. **Open
  decision for Phase 2, not resolved here:** adopt real Alembic (what
  the brief's §26/§29 names explicitly) vs. extend this project's own
  existing lightweight convention with a one-off backfill script. Either
  is workable; this audit isn't picking one, since it changes how every
  later phase ships its own schema changes.

### 7.6 Offline/sync code audit (`frontend/src/lib/offlineOutbox.ts`, `syncEngine.ts`)

- Storage is real IndexedDB (`offlineOutbox.ts:41`), not `localStorage`
  — already meets the brief §5.1 "don't use browser cache as the primary
  database" bar, for a WebView-based app (this Android build loads a
  remote URL in Capacitor's WebView rather than shipping a native SQLite
  plugin — see `capacitor.config.ts`'s own `server.url` comment).
- Idempotency keys, retry, and server-side conflict detection already
  exist and are tested (`test_idempotency.py`, `test_conflict_detection.py`)
  — real prior work, not a gap.
- **Gap (brief §5.4):** the outbox/IndexedDB store has one fixed
  `DB_NAME`, not partitioned by business. Switching businesses today
  would need its own queue, isolated per business, so one business's
  pending offline writes never retry against another's API scope.

### 7.7 Verified backup — blocked on access, flagged rather than skipped

Phase 1 also calls for "a verified backup" before any schema work. The
live production data is a Neon Postgres database, reached only via
`DATABASE_URL`, which `render.yaml` deliberately keeps out of the repo
(`sync: false`, with a comment saying exactly why) and which is not
present in this sandbox's environment or reachable over this sandbox's
network. **I cannot take or verify a production backup from here** — not
a judgment call, a hard access limitation, and not something to paper
over. Needed from you before Phase 2 touches the schema:
- Either share a connection string this session can use to run
  `pg_dump` and verify the dump restores cleanly, or
- Take the backup yourself (Neon's own dashboard has a one-click backup/
  branch feature; Render's Postgres equivalent if you provisioned it
  that way instead) and confirm it's done.

Phase 2 should not begin schema changes until one of these happens.

### 7.8 Summary — what Phase 2 inherits

**Real strengths to build on, not rewrite:** centralized auth middleware,
already-separate farmer/subsidy balances, tested idempotency and conflict
detection, IndexedDB-based (not localStorage) offline storage, 316
passing tests as a regression net.

**Concrete gaps Phase 2 onward must address, in roughly the order
they'll be hit:** no `business_id` anywhere (schema-wide); `Settings`/
`QuotationSettings` singletons need to become per-business; no Alembic
(decision needed); public self-registration and binary owner/operator
role (Phase 3's problem, not Phase 2's, but rooted in the same files);
numbering and stock-balance race conditions (real today, higher-odds
once multiple users exist); offline outbox has no per-business
partitioning.

**Blocked on you:** a verified production backup (§7.7) — needed before
Phase 2 starts.

## 8. [Multi-Business Upgrade] Phase 2 — Multi-business foundation

Every table `TenantBase` covers (see `app/models/base.py`) got a
nullable `business_id` column, backfilled onto a single default
business for any pre-existing install (`backfill_default_business`,
`app/services/tenancy.py`) so an existing single-shop database upgrades
in place with zero data loss — never reset, never deleted, matching the
brief's own "preserve all existing business logic and existing data"
rule. `get_active_business` (same file) resolves the active business
from the signed-in user's own memberships plus an `X-Business-Id`
header/`?business_id=` query param fallback for requests that can't set
a custom header (file uploads, print links), and is the dependency
nearly every router now takes in place of nothing.

`Settings` and `QuotationSettings`, previously process-wide singletons,
became one row per business. `District`/`Taluka`/`Village`,
`GovtRecordLink`, `Crop`, `Scheme`/`SchemeSubsidyRate` stayed global
reference data on purpose (government/catalog facts no business should
fork its own copy of) — see `MULTI_BUSINESS_GUIDE.md` for the full table
list and the reasoning per table.

Backend: all tests updated to run against a real registered business
rather than an implicit singleton; full suite green at the time (see
§9/§10/§11 below for the counts as later phases added to it).

## 9. [Multi-Business Upgrade] Phase 3 — Multi-user and security

`app/services/permissions.py`: 7-role vocabulary (owner, manager,
accountant, sales_executive, storekeeper, data_entry_operator, plus
`operator` kept only for pre-Phase-3 memberships), a capability matrix
(`manage_staff`, `manage_settings`, `view_audit_log`, `void_documents`),
and `require_permission(capability)` as a drop-in FastAPI dependency.
Owner always has every capability unconditionally in code, never only
via the table, so a bad `permissions_overrides` entry can never lock an
owner out of their own business.

Found and fixed two real, pre-existing cross-tenant bugs while building
this (not hypothetical — both confirmed, then fixed, then covered by a
regression test):
- The old global `GET /auth/users` returned *every* `User` row
  system-wide with no business filter — any owner of any business could
  see every other business's staff list.
- `deactivate_user` flipped a global `User.is_active`, locking someone
  out of *every* business they belonged to, not just the one being
  managed.

Both endpoints were removed outright (not patched) in favour of
business-scoped equivalents in `app/routers/businesses.py` — see
`USER_ROLES_AND_PERMISSIONS.md`.

New tests: `tests/test_users.py` (rewritten, 11 tests) and
`tests/test_cross_business_isolation.py` (new, 4 tests) — the latter is
the brief's own explicit "test cross-business data access and privilege
escalation" requirement: one owner's account genuinely cannot read
another business's farmers/members even when it knows the other
business's id, sends its own id in the URL path while authenticated
against a different one, or holds a membership in one business that's
checked for leaking into another.

Live-verified (not just unit-tested): a real two-browser-page Playwright
run — sign up owner, register a business, generate an invite code from
Settings, a second account signs up and joins via that code, lands on
the dashboard with the invited role, and the Settings page's Staff/Audit
Log cards are confirmed hidden for a role without that capability (by
screenshot, after an initial test-script assertion gave a false
positive matching a username substring — not an app bug, see the git
history for the full story).

Result at the time: **324 passed**, frontend `tsc`/build/lint clean.

## 10. [Multi-Business Upgrade] Phase 4 — Hybrid offline system

Two real, previously-unflagged gaps found and fixed:

- The offline write-outbox (`frontend/src/lib/offlineOutbox.ts`) never
  captured which business was active when a write was queued, and
  `syncEngine.ts`'s replay sent no `X-Business-Id` header at all — a
  write queued while Business A was active could silently replay
  against whichever business happened to be active once a connection
  came back, for any account belonging to more than one business.
  Fixed (`OutboxEntry.businessId`, captured at enqueue time, sent as the
  replay's own header) and live-verified under the exact "switch
  business while offline" race it targets: queued a write under
  Business A, switched the active business to B while still offline,
  reconnected — the write landed in A, never in B.
- No durable local *read* cache existed before this phase at all (only
  react-query's own `localStorage`-persisted query cache, and the
  write-only outbox) — built `frontend/src/lib/readCache.ts` +
  `readCacheIndexedDb.ts` (default, web/desktop) +
  `readCacheSqlite.ts` (native Android via
  `@capacitor-community/sqlite`, with a graceful IndexedDB fallback if
  the native plugin can't initialise). Keyed by `${businessId}:${path}`
  so a cache hit can never cross the business-switch boundary. Wired
  into `api/client.ts` itself (every GET writes through on success,
  every GET's offline failure checks the cache first) so every existing
  page's `useQuery(() => api.get(path))` gets real "view offline" for
  free, with zero page-level changes. Live-verified: created a farmer
  online, navigated away, went offline, navigated back — the farmer is
  still there, no error.

Conflict detection (`app/services/conflict.py`, pre-existing for
Farmer/Quotation) extended to LandParcel and SchemeFile — the two other
records most likely to be edited by more than one staff member now that
Phase 3 made multi-user access real. Needed no frontend page changes:
the existing generic `withExpectedUpdatedAt` mechanism in `client.ts`
already appends `?expected_updated_at=` to any PUT whose body carries
one, so adding the field to the two *Out schemas was enough. Also fixed
a real display bug found while verifying this: a 409 conflict's body is
`{message, current}` (an object), so `new Error(body.detail)` rendered
the literal text "[object Object]" to the user — true for Farmer/
Quotation already, not new to this change.

Result: **337 passed** (324 + 13 new across this phase's two commits),
`tsc`/build clean, native Android SQLite path code-reviewed only (no
device/emulator available in this sandbox to actually run it on).

## 11. [Multi-Business Upgrade] Phase 5 — Existing ERP improvements

Audited §5.1 (farmer/land management), §5.2 (Maharashtra location
master), §5.5 (GIS), §5.6 (drip design/BOQ) and §5.7 (MahaDBT/PoCRA)
against the real code before writing anything, per the brief's own "do
not mark any phase complete based only on code generation." Findings:

- §5.1 fully satisfied already: Aadhaar/Farmer ID fields, a real
  one-to-many Farmer→LandParcel relationship, a genuinely separate
  residential village (on Farmer) from land village (on LandParcel),
  document uploads for 7/12, 8-A, Aadhaar, bank passbook and more, and
  no scheme-district gating anywhere on ordinary farmer/land routes.
- §5.2 already satisfied, which corrects an earlier mid-project
  assumption: the full real Maharashtra location master (36 districts,
  ~355 talukas, ~44,880 villages, sourced from India's Local Government
  Directory, `app/seed.py::_seed_locations`) was already seeded and
  wired into every farmer/land screen *before* this effort's own
  "skip village-level data" decision was made — that decision had
  compared against a separately-supplied Excel workbook's deliberately
  blank taluka/village sheets (blocked government API), not the app's
  actual database state. Nothing needed building here.
- §5.5 already satisfied: `app/services/survey_lookup.py` raises a
  clear "not configured" error (never fabricates geometry) when no
  provider/API key is set, which is the current state.
- §5.6: lateral-size rule (`app/services/lateral_rule.py`) confirmed
  exact match to the ≥2ha-forces-16mm rule. Two real gaps found and
  *deliberately left open*, by your own decision after being asked
  rather than guessed at: hydraulic pressure/flow/pump-head
  calculations (no validated engineering formula to build against) and
  multiple saved designs per land (an architecture change to a
  shipped, working "one design per scheme file" behaviour).
- §5.7: subsidy rates confirmed genuinely area-tiered, not flat
  (`app/services/quotation_engine.py` — SC/ST 90%, ≤2ha 80%, >2ha 75%,
  matching the brief's own 80%/75% split exactly), GST rate
  independently configurable at line-item/document/scheme level. Two
  small real gaps built: `SchemeFile.portal_reference` (distinct from
  `application_number`) and a new subsidy-receivable report (see below).

Built: manufacturer master import (174 supplied records, transcribed
verbatim, nothing invented — `app/data/manufacturer_master.csv` +
`ManufacturerMasterEntry`), per-GSTIN manufacturer/district
authorisation (max 2 each, `AuthorizedSchemeDistrict` +
`ManufacturingCompany.manufacturer_master_id`), the district-based
scheme-filing restriction using the brief's own exact required message
(`app/services/district_restriction.py`), and
`GET /api/reports/subsidy-receivable`.

Live-verified: a real running backend seeds 174 manufacturers + 36
districts; a full Playwright pass through the real Settings UI (sign
up, register a business, set a GSTIN, search/authorise a manufacturer,
authorise a district); a second Playwright pass driving a scheme file
through presanction → installed → subsidy claimed (₹7,000) → subsidy
received (₹6,500), confirming the new report page shows ₹7,000 claimed
/ ₹6,500 received / ₹500 pending, correctly grouped by scheme.

Result: **338 passed** (337 + 1 new), `tsc`/build clean.

## 12. [Multi-Business Upgrade] Phase 6 — Windows and Android platform deliverables

No new application code — an audit of what the brief asks for against
what already exists, plus one concrete action:

- Windows install/update/uninstall: already fully built
  (`backend/setup_app.py`/`desktop_app.py`) — a real Start Menu/Desktop
  shortcut, a Windows "Apps & Features" uninstall registry entry, and
  an uninstaller that needs no "delete your data?" prompt because there
  is no local data to decide about (everything lives in the cloud
  database by design). Confirmed the browser profile directory
  `_open_app_window` launches into (`%LOCALAPPDATA%\PushkarIrrigation\
  browser-profile`) is a **fixed, reused path**, not a temp directory —
  despite a comment calling it "throwaway" — so Phase 4's IndexedDB
  read-cache and offline outbox genuinely persist across launches on
  Windows, not only in this sandbox's own testing.
- Triggered a fresh Windows build from `main` via
  `build-windows.yml` (workflow_dispatch) to confirm it still builds
  clean after all of Phases 2–5's backend/frontend changes — completed
  successfully (run id 49612277511).
- Android signing: asked rather than silently changed. The existing
  Android CI build is a deliberate, pre-existing, documented decision
  (debug-signed, to avoid a Play Store developer account) — a real
  release keystore is a one-way decision (lost or leaked, it breaks
  every future update's signature continuity), so this needed your
  call, not mine. Decision: **keep the debug build for now.**
- Safe-area CSS, camera/file-upload wiring (`ScanBillPanel.tsx`), and
  responsive tablet/mobile layouts confirmed already present (Effort
  A's own Phase 8) rather than re-built.
- Android background sync while the app is fully backgrounded/killed:
  confirmed NOT built (`syncEngine.ts`'s `startSyncEngine` only runs
  while the JS context is alive — reconnect events, a periodic
  interval, and app-reopen, never a true OS-level background task).
  Deliberately not built this round: a native background-task
  integration can't be verified without a real Android device, and
  getting it wrong (battery-optimisation interaction, OS throttling)
  risks a worse regression than the honestly-documented current
  behaviour of "syncs promptly whenever the app is open."
- Real-device install/upgrade/data-preservation testing (both
  platforms): **not possible from this sandbox** — no Windows machine,
  no Android device or emulator. Flagged, not fabricated.

## 13. [Multi-Business Upgrade] Phase 7.1 — a real "simultaneous transaction" test, and a real bug it found

Brief §7.1 explicitly asks for "simultaneous user and transaction
tests" — not simulated, a genuine one:
`backend/tests/test_concurrent_numbering.py` fires 8 requests from 8
real Python threads, synchronised with a `threading.Barrier` so they
hit the same endpoint as close to simultaneously as this environment
can produce, against `app/services/numbering.py` — a "count existing
rows, use count+1" pattern Phase 1's own baseline audit had already
flagged (§7.8) as "real today, higher-odds once multiple users exist,"
but never previously proven either way.

**It reproduced the exact collision on the first run, unmodified:**
two threads both read the same count, both computed quotation number
`QUO/2026-27/0007`, and the second one's insert crashed with an
unhandled `sqlalchemy.exc.IntegrityError` on the unique
`quotation_number` constraint — not a graceful 409, an actual unhandled
exception. Every number column already has a unique constraint, so this
could never have silently produced two documents sharing one number —
but it could, and did, crash the losing request outright.

Fixed with `app/services/numbering.py::allocate_numbered_row` — a
retry-on-unique-violation wrapper with a short randomised pause between
attempts (letting whichever competing request is about to commit
actually do so, so the next retry's recount reflects it), applied to
every one of the 6 document types that allocate a number as their
first database write: quotation, invoice (`convert-to-invoice`), scheme
file, delivery challan, cash sale, voucher, and credit/debit note.
Verified fixed, not assumed: the same 8-thread test now passes
reliably (run 5 times in a row, zero failures, zero duplicate numbers);
two more such tests were added for cash sales and vouchers specifically
because they're a different router each, not just a copy-paste of the
same assertion.

**One call site was deliberately left unfixed, not missed:**
`quotations.py::convert_to_filing`'s own scheme-file numbering does a
`LandParcel` insert *before* allocating the file number, so a
retry's `db.rollback()` there would also silently undo that already-
flushed land parcel — applying the same wrapper blindly would trade a
rare crash for a rarer, worse, silent data-loss bug. This one specific
path keeps its original (real, but lower-traffic — a one-time
quotation-to-filing conversion, not routine repeated creation) race
risk rather than being "fixed" unsafely.

## 14. What Phase 7 inherits

**Ready:** 341 backend tests, clean frontend build, a working Windows
installer build and a working (debug) Android build, this whole
document as the evidence trail for Phases 1–7.1.

**Still blocked on you, unchanged since §7.7:** a verified production
database backup — §7.2's own "mandatory blocker." No schema change
should reach production without it. Also unresolved: pushing the
existing `v1.1.0` tag, deleting the two orphaned branches
(`claude-diag-presplash`, `claude-diag-kotlinfix`), and the "Solapur
South" location-data question — none of these are things this session
can do on its own.

**Cannot be done from this sandbox at all:** anything requiring a real
Windows PC or Android device/emulator (install/upgrade/uninstall
testing, battery/background-task behaviour, multi-device simultaneous-
user testing in the physical sense) or a live production database
connection (backup, restore-test, migration).
