# Reference Application Analysis

Source: `Recording_2026-09-17_140458.mp4` (193s, 1204×720, 30fps, h264/aac).
No speech-to-text was available in this sandbox (model download blocked by
egress policy — `huggingface.co` is not on the allowed proxy list), so this
analysis is from **visual inspection of 97 frames sampled at a 2-second
interval, covering the full length of the recording end-to-end** (not a
sample — every ~2s window of the video was inspected). Frames are cached at
`/tmp/.../scratchpad/frames/f_001.jpg` … `f_097.jpg` for this session.

**Important honesty note:** the reference app's own left-hand navigation
sidebar is never visible in any of the 97 frames — every screen in the
recording is a full-bleed content pane under a thin pink "Free trial" system
banner. The recording demonstrates one working session end‑to‑end (farmer
filing → design/material → papers → quotation → settings → scheme
dashboard → purchase/sales/stock) but does not show how those screens are
reached from a menu. The sidebar structure this build uses is therefore
taken verbatim from the master build prompt's own Section 3 specification
(which is explicit and unambiguous), not inferred from the video.

The reference product is a SaaS tool watermarked **"KrushiSoft Drip"**
(free-trial banner, licence key box). We are not reproducing its brand,
copy, or account system — only the operational workflow, screen
organization, fields, and calculations, rebuilt as an original Pushkar
Irrigation application per the master prompt.

The recording's worked example is the **exact same test case** the master
prompt specifies independently: farmer "pranav", village **kekatnibhora**,
taluka **Jamner**, district **Jalgaon**, Gat No. **152/2**, area **1.21 ha**,
crop कापूस (cotton), scheme **POCRA**, spacing **1.20 × 0.60 m**. This gives
high-confidence, *validated* numbers for the calculation engine (see
"Validated formulas" at the end).

---

## 1. Farmer Filing — 3-step wizard

The file header (present on all 3 steps) shows: farmer name, file number
(`POCRA/2026/001` — pattern `{SchemeCode}/{Year}/{Seq}`), village · taluka ·
"Survey / Gat no. {n}", and **Back / Delete File / Save** buttons. Below it,
a persistent workflow bar: **① Farmer & field → ② Material & layout → ③
Review & papers**, current step highlighted, all three clickable (user can
jump back without losing data — confirms Section 41/42 auto-save behavior).

### Step 1 — Farmer & field

**Purpose:** capture the beneficiary, land, crop and irrigation-set basics.

**Sections / fields:**
- *Beneficiary Farmer*: Farmer's Name, Mobile Number, Village, Category
  (dropdown, e.g. "General"). A collapsible "Government file details"
  row (+ / − toggle, "Open only when these details are available").
- *Joint Holding*: Off/On toggle "Land held jointly with other account
  holders" — copy: "Turn this on when the gat number is in more than
  one name. The consent letter for the other account holders is then
  added to this file, and prints with the rest of the papers."
- *Field and Crop*: Drip Installation Area (ha), Crop, Spacing (dropdown,
  e.g. "1.20 x 0.60 m" — a combined row×plant spacing preset), Row
  Spacing (m), Plant Spacing (m). Another collapsible govt-details row.
- *Irrigation Set*: Type of Set (dropdown, e.g. "Drip irrigation
  (inline)"). Expanding "Government file details" reveals: Irrigation
  Source (Well/…), Power Source (Electric motor/…), Soil Type
  (Medium/…), Pump Capacity (HP).
- *Land / Farm Details* (collapsible, "Optional — District, Taluka,
  government records and the 7/12 extract"): District, Taluka, Village,
  Survey No. / Gat No. — plain text/dropdown fields, **not** auto-derived
  from any GIS code.
  - **"Select Farm on Map"** button — help text: *"Opens the field map on
    the drawing step, where the four corners are marked. That is about
    X.XX acres."* (a live acreage preview computed from whatever corners
    are already set). This is a link into Step 2's map, not a separate
    screen.
  - **Government Records** — four buttons that open the **official**
    Maharashtra land-record portals in a **new browser tab**, never
    embedded: *"Opens the official Maharashtra land records site in your
    browser — never inside this window."* Confirmed real URLs (captured
    from the app's own Scheme Settings screen, see §6):
    - Digital 7/12 → `https://digitalsatbara.mahabhumi.gov.in/dslr`
      (the "आपले सरकार" DSLR digitally-signed 7/12 download service)
    - View 7/12 Online — FREE → `https://bhulekh.mahabhumi.gov.in/`
    - Find Survey / CTS Number → `https://mahabhunakasha.mahabhumi.gov.in/`
    - View Land Records → `https://bhulekh.mahabhumi.gov.in/`
  - **7/12 Document**: "Upload 7/12 PDF" — "Kept with this file, the
    same as everything else on it — a backup carries it too."
- Bottom-right: **Continue** button.

**Key finding:** the reference app does **not** call any government API and
does **not** auto-resolve GIS/BhuNakasha codes. District/Taluka/Village/Gat
are typed in by the operator; the 7/12 area is typed in by the operator
(from the paper/PDF 7/12 they already have); government portals are opened
as external reference links for the operator to look the record up
themselves and, if needed, upload the resulting PDF. This directly confirms
the master prompt's own fallback requirement (never fabricate geometry/GIS
data) is exactly how the real product behaves — there is no contradiction
to resolve.

### Step 2 — Material & layout

**Purpose:** mark the field on a map, place the water source, compute a
schematic pipe network, and build the priced material list (BOQ).

**"Custom field layout" (collapsible, "Optional — open for drawing, valves
and GPS corners"):**
- *Find the plot on the map*: Leaflet map, "Map"/"Satellite" toggle
  (satellite = Esri World Imagery — attribution shown as "Leaflet | Tiles ©
  Esri, Labels © Esri"), zoom +/− controls, "Search for a village or
  place…" box + Search button, "Clear points" link.
- Corner-picking flow: "Click corner *N* of 4 — {compass label} (…)"
  guides the operator to click 4 points on the satellite image in turn
  (NW/NE/SW/SE). Each click fills one of four **Latitude/Longitude** input
  pairs below the map, labelled North‑West (top left), North‑East (top
  right), South‑West (bottom left), South‑East (bottom right) — editable
  directly as well.
  - Captured example values: NW `20.81021, 75.70950`; NE `20.822394,
    75.720177` (SW/SE left blank in the frames captured, but the schematic
    below derives both side lengths from all four).
- Below that, a generated **schematic diagram** (not the satellite image) —
  rectangle with the 4 corner coordinates printed at the corners, a
  north arrow, side lengths in metres (computed geodesically from the
  lat/lon corners, e.g. "142.009 m" and "85.206 m"), a well icon
  (draggable — "Click on the layout to mark where the well or water
  source is", live readout "Well — 0 m from the left, 0 m from the
  bottom"), pipe run from the well, vertical "manifold" lines with small
  horizontal lateral-arrows, and a dashed horizontal submain connecting
  them, each junction marked with an ×.
  - **SCALE (1 CM = ? M)** input (e.g. `10`) — drives the printed sheet's
    scale bar/statement ("प्रमाण १ सें.मी. = १० मी").
  - **NUMBER OF SUBMAINS** (e.g. `2`) with a **"Fill from calculation"**
    button, **SUBMAIN DIRECTION** dropdown (Vertical/Horizontal).
  - **NUMBER OF DRIPPERS**, **TOTAL PLANTS**, each with their own "Fill
    from calculation" button.
  - **CONTROL VALVES**, **FLUSH VALVES** — plain number inputs.
  - Summary row: **DRIP INSTALLATION AREA** (ha), **SUGGESTED LATERAL**
    (m), **ESTIMATED PLANTS** — plus a **"Use calculated counts"** button
    that copies the suggested/estimated values into the editable fields
    above (i.e., calculation is advisory, operator can override).

**Material List** ("The layout needs *N* m of lateral" — live reminder
comparing the priced Lateral row's quantity to the suggested figure):
- *Fixed Cost* section — one row per major component: Main Line 1, Main
  Line 2, Sub Main Line, Lateral, Filter, Sand Filter, Control Ball
  Valve, Flush Valve. Each row: item name, Batch no., a size/spec
  dropdown (populated from the product catalog — see §6), Quantity, Unit
  (m or No.), Govt. rate, Rate, computed Amount, delete (×). "+ Add
  item" to append more.
- *PVC Fittings and Accessories* section — same row shape: Grommet & Take
  Off, End Cap, Joiner, Elbow, Tee, Reducer, FTA, Solvent Cement (each
  with size variants). "+ Add item".
- Footer totals: **Fixed cost total**, **Fittings and accessories total**,
  **Total amount** (auto-summed, live).
- **Previous / Continue** buttons.

**Confirmed worked numbers for area = 1.21 ha, row spacing 1.2 m, plant
spacing 0.6 m, corners 142.009 m × 85.206 m:**
- Suggested Lateral = **10,083 m**
- Estimated Plants = **16,806**
- Number of Drippers (auto) = **16,805** (off by one from plants — see
  formula notes)
- Main Line 1 = 59 m (75mm×4kg), Sub Main Line = 112 m (63mm×4kg),
  Control Ball Valve = 3 No. (63mm), Flush Valve = 2 No. (63mm)
- PVC fittings defaulted to round numbers keyed to plant/dripper count:
  Grommet & Take Off / End Cap / Joiner = 300 No. (12mm), Elbow/Tee = 3
  No. each (63mm & 75mm), Reducer = 3 No. each size, FTA = 2 No. (75mm)

### Step 3 — Review & papers

**"Company and Dealer":** Manufacturing Company (dropdown, sourced from
Scheme Settings' registered companies).

**"Numbers and Dates":** Application Date, Pre-sanction Number,
Pre-sanction Date, Bill Number, Bill Date, Completion Date, Witness 1
Name/Village, Witness 2 Name/Village.

**"Still to Complete"** — a live validation checklist of missing-but-needed
fields, rendered as warning pills, e.g.: "The make's technical
representative — set in Scheme Settings", "Latitude and longitude of all
four corners of the field", "6 items have no CML number", "Farmer identity
number (11 digits)", "Pump capacity (HP)", "Name of the manufacturing
company". (Confirms these are non-blocking soft warnings — the operator can
still print/save — matching "papers can still be drafted while incomplete.")

**"Papers"** section, with a Marathi/English toggle for the whole batch
("The department accepts these forms in Marathi. Print in English to check
what you are submitting, or where the farmer reads English more easily."):
- "All papers — one document" (Preview / Print / PDF / Email)
- **Annexure 6 — Layout design and certificate** (परिशिष्ट-६: संकल्प
  आराखडा व प्रमाणपत्र) — the printable engineering drawing: farmer/village/
  taluka/district/gat/area statement paragraph, the same schematic layout
  as Step 2 (scale, corner coordinates, north arrow, dimensions), and a
  signature line. (Preview / Print / PDF)
- **Annexure 5 — Work completion certificate** (परिशिष्ट ५: काम
  पूर्णत्वाचा दाखला) — Marathi legal declaration naming the scheme
  ("नानाजी देशमुख कृषि संजीवनी प्रकल्प", i.e. PoCRA's formal name), year,
  farmer, village, taluka, district, gat no., area, crop, with signature
  blocks for company technical representative / dealer / farmer. (Preview
  / Print / PDF)
- **Annexure 7 — Undertaking** (परिशिष्ट ७) — an 11–13 clause legal
  undertaking (subsidy conditions, O&M responsibility, warranty period,
  liability for false information, penal consequences) with witness
  signature blocks. (Preview / Print / PDF)
- **Tax Invoice** — see §3 below. (Preview / Print / PDF)
- **Previous / Save** buttons at the very bottom.

---

## 2. Farmers List

Simple table (reached, per the master prompt's own sidebar naming, as part
of Farmer Filing or a Farmers admin view): columns Farmer ID, Farmer name,
Village, Mob. no., Farmer paid amount (₹). One row seen: `—, pranav,
kekatnibhora, 9999999999, —`.

---

## 3. Tax Invoice (print)

Header badge "AUTHORIZED DEALER", title "TAX INVOICE". Farmer block: index,
name, mobile, address (village/taluka/district), Gat/survey no., area,
crop, spacing ("अंतर"), system ("ठिबक सिंचन (ड्रिपसिंचन)"). Line-item table
columns: अ.क्र (S.No), सामग्रीचे नाव (Material), बॅच नं (Batch No.), सीएमएल
नं (CML No.), साईज (Size), परिमाण (Qty), एकक (Unit), शासकीय दर (Govt
rate), दर (Rate), रक्कम (Amount) — grouped under "निधी खर्च (Fixed Cost)"
and "पीव्हीसी फिटिंग व अॅक्सेसरीज" subtotal bands, each with its own
subtotal row.

---

## 4. Quotation Drafting (dashboard)

Headline sentence status ("One quotation written, and not billed yet." /
"Counted off the quotation book itself — FY"). Financial Year selector.
Stat cards: **Quotations** (count, ha written this year), **Value Quoted**
(₹, "Asked for. Not money taken — a quotation is a price, not a sale."),
**Became Bills** (count·%, "₹0 of it billed"), **About to Expire** (count,
"Unbilled, and the price stops standing within a week"). Breakdown rows:
**By scheme**, **By crop**, **By village** (each: label · count, ₹ total).
**Lately** panel: recent quotations list with a "Quotation book" link to
the full list, each row `date · farmer, village — ₹amount · status(open)`.

## 5. Quotations (list)

Stat cards: Quotations (count), Total Quoted (₹), Land Quoted (ha), Price
Lapsed (count). Search box ("Search by name, mobile or number…") + **+ New
quotation** button. Row per quotation: avatar, farmer name, "DC No. N",
scheme badge (e.g. POCRA), mobile · village, amount, date, "REMAINING
₹x" (farmer-payable-after-subsidy, in red), action icons (view / edit /
download / delete).

**Print preview** — A4 sheet, farmer block (name/mobile/village, date, crop,
spacing, gat no., area, system), line-item table (material, qty, rate,
amount) exactly mirroring the Tax Invoice rows, then:
- अनुदान (Subsidy %) → ₹ amount
- शेतकऱ्याने भरावयाची रक्कम (Farmer payable) → ₹ amount
- एकूण (Subtotal), सी.जी.एस.टी. (CGST %), एस.जी.एस.टी. (SGST %), एकूण
  रक्कम (Grand total)
- अटी (Terms) bullet list: validity period, rates subject to change,
  transport/unloading is buyer's responsibility, warranty per
  manufacturer's terms.
- **Print** / **Close** buttons.

## 6. Quotation Settings

- **Rate card**: table of Item / Size / Price for every catalog part
  (Pipe 90/75/63/50mm×4kg; Lateral 12mm×4×{40,50,60}cm × Class{2,3},
  16mm×4×{40,50,60}cm; Filter Plastic 2.5"/3", Metal 2.5"/3"; Sand
  Filter Metal/Plastic Body 40/50 m³; Elbow 63/75mm; Tee 63/75mm;
  Reducer 63×75mm/75×90mm; FTA 75mm; Solvent Cement 500ml). Save.
- **"On the printed sheet"**: Terms textarea (defaults, editable).
- **"A new quotation opens with"**: Crop, Spacing, Inline/Online (dropdown
  defaults), CGST %, SGST %, File Expense (₹) — defaults pre-filled into
  every new quotation.

## 7. Scheme Settings

- **File Defaults**: HSN No. (e.g. `8424`), Year, Manufacturing Companies
  list ("+Add company" — "The two makes this shop is registered for. Each
  company keeps a separate CML number for its pipes, lateral and
  filters.").
- **Printed Material List**: Jurisdiction (Town) — "Prints 'Subject to …
  jurisdiction'", CGST %, SGST %.
- **Material List** (the product/part catalog powering both the BOQ editor
  and rate card): Fixed Cost rows (Pipe, Lateral, Filter, Sand Filter,
  Control Ball Valve, Flush Valve, HDPE Pipe, Riser Pipe, Nozzle, Elbed,
  Tee, Long Bush, Connector, Sprinkler Assembly — sprinkler parts use free
  "Size" + "Qty per set" fields, drip parts use size dropdowns) and PVC
  Fittings rows (Grommet & Take Off, End Cap, Joiner, Elbow, Tee,
  Reducer, FTA, Solvent Cement). Up/down re-order arrows + delete per
  row; "+ Add item". Note: "The arrows set the order the material list
  prints in on every scheme file. A part can have a row per size it is
  sold in — the first of them is the one a new file opens on, and the
  rest are only its price at that size."
- **Government Records Links** — fully admin-editable list of external
  buttons shown on the Farmer & Field step. Confirmed defaults:

  | Label | URL |
  |---|---|
  | Digital 7/12 | `https://digitalsatbara.mahabhumi.gov.in/dslr` |
  | View 7/12 Online — FREE | `https://bhulekh.mahabhumi.gov.in/` |
  | Find Survey / CTS Number | `https://mahabhunakasha.mahabhumi.gov.in/` |
  | View Land Records | `https://bhulekh.mahabhumi.gov.in/` |

  "+Add link", each row has Open + delete. Note: "Opens in your browser,
  never inside this window. Only http and https addresses work."

Clicking "View Land Records" / "Find Survey / CTS Number" in the reference
recording does genuinely open the real Maharashtra Bhulekh
(`bhulekh.mahabhumi.gov.in`, "MAHA BHULEKH — Maharashtra Revenue
Department, Commissioner and Director of Land Records", a District/
Taluka/Village/Survey-Gat-No/Captcha form) and the "आपले सरकार" DSLR
digitally-signed-7/12 portal. These are genuine live government sites, not
placeholders — confirming the "external link, opened in a new tab" pattern
is both correct and testable.

## 8. Scheme Dashboard

Top-level, scheme-agnostic view:
- Headline ("Nothing waiting on the shop." / a description line), Financial
  Year selector, Stage filter dropdown ("Every stage").
- Stat cards: **Files** (count · "N farmers on the books"), **Area
  Covered** (ha · "Hectares under the files opened"), **Billed to
  Farmers** (₹ · "Raised under the scheme. Not money received — the
  department settles later."), **Waiting on a Claim** (count · "Installed,
  and the claim not yet filed.").
- **Files pipeline** — 5 stage counters: *Being prepared → Pre-sanction
  received → Set installed → Subsidy claimed → Subsidy received* (a
  "Files" link to the full list).
- **"Where the Money Stands"**: Claim Filed (₹), Subsidy Received (₹),
  With the Department (₹) — "Billed to farmers, by how far the claim has
  got. Not the subsidy itself — the guideline pays a share of each bill."
- **By village** / **By crop** breakdown lists (label · file count, ha).
- **"Held on the Register"** — "Nothing on the register yet." + a "Stock
  Book" link through to §9.

Below/within it, a **"Which scheme this folder is being filed under"**
picker (this is effectively the scheme-selection screen, one level above
the per-scheme dashboard): scheme cards for
1. **Nanaji Deshmukh Krishi Sanjivani Prakalp** — badge **PoCRA** —
   "Micro-irrigation component · Government of Maharashtra · World Bank
   assisted" — "Drip and sprinkler. 90 / 80 / 75 % subsidy across the
   project's 21 districts." — link `https://dbt.mahapocra.gov.in` — file
   count, clickable through to the scheme's own farmer-file list.
2. **Pradhan Mantri Krishi Sinchayee Yojana — Per Drop More Crop** — badge
   **PMKSY** — "Micro-irrigation · Centrally sponsored" — "Run on PoCRA's
   own pattern — the same papers and layout, with a rate list of its
   own." — file count.
3. **Rashtriya Krishi Vikas Yojana — Per Drop More Crop** — badge **RKVY**
   — "not set up yet" badge, "Per Drop More Crop has run under this name
   since 2022-23."
   Footer: "Only PoCRA's micro-irrigation component is built. The other
   two are listed because PoCRA's own guideline says it is run on their
   pattern — nothing can be filed under them here yet."

Clicking into a scheme with no files shows an empty state: breadcrumb `<
All schemes | {Scheme name} | search box | + New file`, "No files yet." /
"Start a new file — the farmer's details, the field layout and the
material list in one place."

## 9. Stock Book (साठा नोंदवही)

Header: "मालाचे आवक जावक विवरण · STOCK BOOK · FY {year}". Export / Email.
Authorised Company + Financial Year selectors. Two-sided ledger table:
- **आवक माल — goods in** columns: Sr.no, Company name, GST no., Bill no.,
  Bill date, then one column per product (PVC pipe, Lateral, Emitter
  (online), Emitter (inline), Filter, Dripper, Sprinkler set).
- **जावक माल — goods out** columns: Sr.no, Farmer's name, Village, Taluka,
  Area (ha), Bill no., Bill date, Bill amount, then the same product
  columns.
- "Opening stock {year}" starting row; empty state "Nothing has come in or
  gone out under this company this year."
- Footer note: **"Nothing is typed on this sheet. The goods in are the
  receipts entered in Purchase, the goods out are the folders billed on
  Sales, and the stock left is one running from the other — so the book
  cannot disagree with the returns it is checked against."** — i.e. Stock
  is a fully derived ledger, never hand-edited.

## 10. Purchase (विक्री करण्यापूर्वी / खरेदी)

Framed as a government return: header "ANNEXURE 5 (A) · FY {year} —
Micro-irrigation components received from the company, month by month".
Authorised Company, Financial Year, **GSTR-3B filed on ({month})**,
**GSTR-1 filed on ({month})** date fields. Month tabs April…March, each
showing "Nil" until bills exist. "Carry-forward" banner: "April's opening
balance is the one figure of the year that is entered — every later month
is carried from the month before it." Table: Sr.no, Company name, GST no.,
Bill no., Bill date, then per-product columns grouped under "Drip
irrigation component" (PVC pipe, Lateral [BIS 12786 metre], Emitter online
[BIS 13487], Emitter inline [BIS 13488], Filter [BIS 1…], …), "Opening
balance (start of year)" row, monthly total row. "THIS BILL IS FROM"
Manufacturer input + "+ Add a bill". Print the form / PDF-this month /
PDF-whole year. Below: **"Balance register — {year}"** — one row per
month (Bills count + running balance per product) with explanatory notes
("The month's total is the opening balance plus everything received that
month…", "A sheet has no last row: past the twelve the form rules, the
sheet grows a row for each bill…", "A month with no bills is filed as nil,
and still shows a total…").

## 11. Sales (विक्री)

Framed the same way: header "ANNEXURE D · FY {year} — Micro-irrigation
components sold, farmer by farmer". Authorised Company, Financial Year.
Month tabs April…March ("Nil"). "Sold to date" banner: "A financial year's
sales begin at nil — April carries nothing forward." Table: Sr.no, Scheme,
Farmer's name, Village, Taluka, Area (ha), Bill no., Bill date, Bill
amount. Totals: "Total sales (brought forward + sold this month)", "Grand
total — the whole year". Note: "Filled from the scheme folders — a folder
writes its own line here when it is saved, and is corrected on the
folder." Import / Export / Email, Print the form, PDF-this month,
PDF-whole year. **"Stock position — {year}"** panel: "Nothing has been
received yet for this year, so there is no balance to show."

## 12. Settings (main / shop-wide)

- **"Your Shop"**: Shop Logo upload ("No logo yet — the bills print the
  shop's name alone." "A PNG or JPEG under 512 KB. It prints about 20mm
  wide at the head of every bill, and travels with the backup."), Shop
  Name, Mobile Number, Address, GSTIN. Save.
- **"Billing Defaults"**: Default GST split half CGST/half SGST (e.g. 6 +
  6 = "Charged as 12% GST"), with a live example ("A ₹1,000.00 bill
  becomes ₹1,120.00, with ₹120.00 GST."). Save defaults.
- **"Shop Rules → Financial Year"**: "Year starts in" dropdown (April),
  live preview of the next invoice number ("The next bill would be
  DRP/2026-27/0001" — numbering pattern `{Prefix}/{FY}/{seq:04d}`).
- **"Scheme → Subsidy Rates"** (versioned, never edited in place — "Each
  file keeps the revision it was claimed under, so an old folder still
  prints the figures the department was given. Rates are added, never
  edited."): a list of dated revisions, each showing its tiers and an
  "IN USE" badge on the active one. Confirmed current revision
  **"2024-06 As shipped"**: **SC/ST 90% · small (≤2 ha) 80% · others
  (>2 ha) 75%**. "+ Add new rates".

---

## Validated formulas (from the worked example, area = 1.21 ha = 12,100 m²,
row spacing 1.2 m, plant spacing 0.6 m)

- **Suggested lateral length (m) = Area (m²) / Row spacing (m)**
  → 12,100 / 1.2 = **10,083.3** → shown as `10,083 m`. Exact match.
- **Estimated plants = Area (m²) / (Row spacing × Plant spacing)**
  → 12,100 / (1.2 × 0.6) = 12,100 / 0.72 = **16,805.6** → shown as
  `16,806` (rounded up) for "Estimated Plants"; "Number of Drippers"
  shown as `16,805` (rounded down) — i.e. the two counters round the same
  underlying figure in opposite directions, one dripper assumed per
  plant. We will implement both from the same base figure with
  ceil/floor as configurable rounding rules (Section 33: "assumptions
  should be configurable").
- **Quotation calculation** (from the printed example, subtotal
  ₹1,50,393.50):
  - Line amount = Qty × Rate
  - Subtotal = Σ(line amounts)
  - CGST = Subtotal × cgst% (2.5% → ₹3,759.84)
  - SGST = Subtotal × sgst% (2.5% → ₹3,759.84)
  - **Grand Total = Subtotal + CGST + SGST** (→ ₹1,57,913.18)
  - **Subsidy ₹ = Grand Total × subsidy%** (80% of 1,57,913.18 =
    ₹1,26,330.54 — subsidy is applied to the tax-inclusive total, not the
    pre-tax subtotal)
  - **Farmer Payable = Grand Total − Subsidy** (→ ₹31,582.64, printed as
    ₹31,582.63 due to rounding) — this is the figure shown as "REMAINING"
    on the quotation list.
- **Invoice/quotation numbering**: `{Prefix}/{FY as YYYY-YY}/{seq:04d}`,
  e.g. `DRP/2026-27/0001`; scheme file numbering:
  `{SchemeCode}/{Year}/{seq:03d}`, e.g. `POCRA/2026/001`.

## Addendum: the recording's own corner coordinates are internally inconsistent

The two NW/NE corner coordinates printed in the recording (`20.81021,
75.70950` and `20.822394, 75.720177`) are real, plausible Jalgaon-district
coordinates, but the **geodesic distance between them is ~1,748 m**, not
the "142.009 m" the same screen prints as the side length. All the other
validated numbers (10,083 m suggested lateral, 16,806 plants, the full
quotation calculation) are self-consistent with the smaller 142.009 ×
85.206 m rectangle and with the 1.21 ha area, so this build's engine is
validated against *that* rectangle (confirmed exactly via
`backend/tests/test_reference_numbers.py`). The lat/lon pair on screen in
the demo looks like leftover/mismatched test data in the reference
product's own trial account, not a real 1,748 m field — we do not treat it
as authoritative, and it does not affect any formula or seeded data in
this build.

## Screens described in the master prompt but not present in this
recording (built from the written spec directly, per the user's decision
to proceed without further video)

Products (admin), Suppliers (admin), Reports (dedicated), the top-level
business-wide Dashboard/home screen, a standalone Drip Layout screen
separate from the farmer-file wizard, the language switcher control itself,
login/auth. Sprinkler-specific BOQ rows (HDPE Pipe, Riser Pipe, Nozzle,
Sprinkler Assembly, etc.) appear only in Scheme Settings' catalog, not
exercised in a live sprinkler design in this recording — we implement them
as selectable catalog items per Section 20/46 without inventing a
sprinkler-specific layout algorithm the video never demonstrates.
