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
Result at last run: **10 passed** (this file plus pipe-lookup and papers
tests added later — see §4a).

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

- BOQ line items don't auto-link to a specific catalog product for
  automatic rate lookup; rates default to 0.00 and are filled by hand,
  matching the reference recording's own demo behavior.
- Frontend bundle is a single ~570 kB chunk; code-splitting (e.g. lazy-
  loading the Leaflet map bundle) would improve first load but wasn't
  needed to validate functionality.
