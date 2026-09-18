# User Guide — Pushkar Irrigation

For shop staff running the application day to day. For setup, see
`README.md`. Every screen below works in both English and मराठी — switch
with the two buttons at the top-right of every page; your choice is
remembered on this computer.

## 1. Filing a new farmer (शेतकरी फाईलिंग)

1. From the Dashboard or the sidebar, choose **Farmer Filing**, then
   **+ New**.
2. **Step 1 — Farmer & Field**: enter the farmer's name and mobile
   number, their category, the field's area/crop/spacing, and the
   irrigation set details. If the gat number is held jointly, turn on
   "Land held jointly with other account holders."
3. Open **Land / Farm Details** to enter District/Taluka/Village and the
   Survey/Gat number, and the 7/12 recorded area. The four buttons under
   "Government Records" open the real Maharashtra Bhulekh / Mahabhunakasha
   / Aaple Sarkar sites in a new browser tab so you can look up or
   download the official 7/12 — nothing is fetched automatically, and
   nothing here is invented.
4. Click **Continue**. The file is saved and given a file number
   (e.g. `POCRA/2026/001`).

## 2. Marking the field and generating the design (साहित्य व आराखडा)

1. On **Step 2 — Material & Layout**, use **Search for a village or
   place…** to centre the satellite map, then click the field's four
   corners in the order the prompt asks for (North-West, North-East,
   South-East, South-West). The latitude/longitude boxes below fill
   themselves; you can also type them directly. Click **Save**.
2. Choose an **Orientation** (Automatic picks the field's long axis),
   set **Number of Submains** and **Scale**, then click **Generate
   Design**. The suggested lateral length, estimated plants, and dripper
   count appear, along with a schematic drawing of the laterals/submains.
3. Click **Use calculated counts** to fill the material list below from
   the generated design, or edit any row by hand — the list works exactly
   like a spreadsheet: every row is Item / Size / Qty / Unit / Rate /
   Amount, split into **Fixed Cost** and **PVC Fittings and Accessories**.
4. Click **Preview / Print** next to the design to open the printable
   layout drawing.

## 3. Review, papers, and quotation (पुनरावलोकन व कागदपत्रे)

1. **Step 3 — Review & Papers**: pick the manufacturing company, fill in
   application/pre-sanction/bill/completion dates and witness details.
2. **Still to Complete** lists anything the file is missing (e.g. a pump
   capacity, an 11-digit farmer ID) — these are reminders, not blockers.
3. Upload the farmer's documents (Aadhaar, 7/12, 8-A, passbook, etc.)
   under **Documents**.
4. Click **New Quotation →** to turn this file's material list directly
   into a priced quotation.

## 4. Quotations (कोटेशन)

- **Quotation Drafting** is the at-a-glance dashboard: how many
  quotations, their total value, and how many became bills.
- **Quotations** is the searchable list — open any row to edit it, adjust
  CGST/SGST/Subsidy %, or click **Preview / Print** for the A4 printable
  quotation (use your browser's Print dialog → "Save as PDF" for a PDF).
- **Convert to Invoice** turns an open quotation into a Tax Invoice and
  reduces stock for every line item that has a linked product.
- **Quotation Settings** holds the shop's rate card (price per item/size)
  and the terms printed on every quotation.

## 5. Purchases, Sales, Stock (खरेदी / विक्री / साठा नोंदवही)

- **Purchase**: record a supplier bill; this increases stock for the
  product purchased.
- **Sales**: a read-only monthly report of everything billed to farmers
  (Annexure D style), built automatically from invoices — nothing is
  typed here directly.
- **Stock Register**: current balance for every catalog item, and a
  low-stock warning list. Like Purchase/Sales, this is derived — Purchase
  is the only "goods in" and Invoice is the only "goods out."

## 6. Scheme Dashboard & Settings (योजना डॅशबोर्ड / सेटिंग्स)

- **Scheme Dashboard** shows how many files are at each stage (being
  prepared → pre-sanction received → set installed → subsidy claimed →
  subsidy received), and totals by village/crop.
- **Scheme Settings** holds the government record link list, the HSN
  number, and the subsidy-rate revisions. A new subsidy rate is always
  *added*, never edited in place — a file always keeps the rate it was
  originally claimed under.

## 7. Administration

- **Products**: the full catalog with default rates.
- **Suppliers**: add/search suppliers for Purchase entries.
- **Reports**: CSV export for sales, purchase, stock, farmers, and
  quotations.
- **Settings**: shop name/address/GSTIN/logo, default GST split, and the
  invoice numbering prefix (e.g. `PSH` → `PSH/2026-27/0001`).

## Search

The search box at the top of every page looks across farmers, scheme
files (by file number, village, or gat number), and quotations at once.
