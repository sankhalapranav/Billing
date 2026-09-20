# Python/React app vs. .NET MAUI port -- what's actually still missing

This compares the .NET port directly against the real, already-built
Python/FastAPI + React application (`backend/`, `frontend/`) -- not the
"KrushiSoft Drip" reference video, which is a supplementary UI/workflow
guide for a *different* product. Route lists, endpoint-by-endpoint, and
page-by-page checks, done after the Scheme Settings correction turned
up how much a video-only comparison misses (see PORT_STATUS.md's
"Correction" entry).

Method: diffed every `backend/app/routers/*.py` route against
`dotnet/src/PushkarIrrigation.Api/Controllers/*.cs`, and every
`frontend/src/pages/*.tsx` against
`dotnet/src/PushkarIrrigation.Maui/Components/Pages/*.razor`.

## A. Functionality gaps (API + domain logic)

**Large:**

1. **Auth / multi-user accounts -- entirely missing.** Python's
   `auth.py` has login/register/logout/`/me`/change-password/user
   list+create+activate+deactivate, all backed by a `User` model. The
   .NET port has no `User` entity, no auth controller, no login page,
   no session/cookie handling at all -- every MAUI page is open,
   unauthenticated, unattributed. Python's own task list shipped this
   as "Add basic login/auth layer" + "Multi-user accounts with roles +
   accountability" -- both real, used features with zero .NET
   equivalent.
2. **Papers/Annexures (5/6/7 + combined "all papers") -- entirely
   missing.** Python's `papers.py` (`GET .../papers/all`,
   `GET .../papers/{paper_type}`) generates the bilingual Marathi legal
   documents a scheme file actually needs to be filed: Annexure 5 (work
   completion certificate), Annexure 6 (layout design certificate),
   Annexure 7 (undertaking), each with real verbatim boilerplate,
   witness/signature blocks, and the combined document. `.NET` has
   `TaxInvoiceDocument.cs` and `QuotationDocument.cs` but no Annexure
   documents at all -- already honestly flagged in `FarmerFiling.razor`
   Step 3 ("Annexure 5/6/7 ... aren't ported yet") and PORT_STATUS.md,
   not a new finding, but worth restating as the single largest
   remaining functional gap.

**Medium:**

3. **CSV export/import across Purchase/Sales/Stock -- entirely
   missing.** Python has `purchases/annexure-5a/csv`,
   `purchases/annexure-5a/import` (CSV import), `sales/annexure-d/csv`,
   `stock/book/csv`. None exist in .NET; `Reports.razor` and the
   register pages say so directly ("CSV export and printable views
   aren't built yet").
4. **Print/PDF views for Purchase/Sales/Stock registers -- entirely
   missing.** Python has `.../annexure-5a/print`,
   `.../annexure-d/print`, `.../book/print` (HTML print views, same
   family as the Annexure papers). Only Tax Invoice and Quotation have
   a PDF in .NET; the registers themselves don't.
5. **Reports: 3 of 7 report types missing.** `.NET`'s `Reports.razor`
   /`ReportsController` cover Sales, Purchase, Quotations, Farmers.
   Python also has **Stock report**, **Scheme report**, and
   **Design-materials report** -- none exist in .NET, API or UI.
6. **Stock module: half-built.** Python's `stock.py` has `GET`
   (list), **`GET /low`** (low-stock alert), `GET /book`,
   `.../book/print`, `.../book/csv`, **`GET /ledger`**. .NET's
   `StockController` (in `SalesController.cs`) has only `book` --
   low-stock alerts and the stock ledger view don't exist.
7. **Printable design/schematic drawing -- missing.** Python's
   `designs.py` has a separate **`POST .../design/generate`** (build
   the schematic) and **`GET .../designs/{id}/print`** (the printable
   drawing: side lengths, north arrow, well marker, manifold/lateral
   diagram). `.NET`'s `DesignsController` has `POST design`,
   `POST recalculate` -- no `generate` action, no `print` drawing.
   Matches the already-known "no auto-generated schematic diagram" gap
   from the interactive-map work.
8. **Farmer records can't be edited.** Python has
   `PUT /farmers/{id}`; `.NET`'s `FarmersController` only has
   `GET`/`GET-by-id`/`POST`. `Farmers.razor` itself is add-only too, no
   edit form at all -- a real, everyday-use gap (a mistyped mobile
   number or Aadhaar can never be corrected).
9. **Scheme files can't be edited or deleted.** Python has
   `PUT`/`DELETE /scheme-files/{id}`; `.NET`'s
   `SchemeFilesController` has neither, and neither does
   `SchemeFiles.razor`/`FarmerFiling.razor` (the wizard only ever
   updates specific step fields, never a general edit, and a file
   can never be removed).
10. **"Quick Quotation" (materials-by-area) flow -- missing.**
    Python's `GET /quotations/materials-by-area` lets a quotation with
    no scheme file behind it auto-fill its item list from just an area
    + lateral spacing (the same lookup table `boq.py` uses, returned as
    ready-to-save quotation lines). `.NET`'s `QuotationsController` has
    no equivalent, and `Quotations.razor` has no such quick-fill
    button -- every .NET quotation must be built as free-text rows.
11. **Global search page -- missing.** React's `SearchResults.tsx`
    aggregates `?search=` on farmers/scheme-files/quotations into one
    page. `.NET` controllers don't support a `search` filter param on
    those list endpoints, and there's no MAUI search page at all.

**Small:**

12. **Presanction letter upload + `FarmerDocument` storage --
    missing** (already flagged in `SchemeFilesController.cs`'s own doc
    comment; the presanction *fields* are ported, the *file upload*
    isn't).
13. **7/12 PDF upload for a land parcel -- missing**
    (`POST /land-parcels/{id}/seven-twelve` has no .NET equivalent;
    `LandParcels.razor` says so directly).
14. **Purchases: missing the `batches` list endpoint**
    (`GET /purchases/batches`), used for batch-number lookups.
15. **Locations: missing `POST` endpoints** for adding a
    district/taluka/village outside the seeded LGD dataset -- low
    priority, the seeded ~45,000-row dataset covers real use already.

## B. UI-only gaps (beyond what the API gaps above already imply)

- **No Login screen** -- follows directly from the missing auth layer.
- **No interactive Leaflet map / auto-schematic** in the Farmer Filing
  wizard's Step 2 -- corners are typed as plain lat/lng instead of
  drawn on a map (already known, documented in `PORT_STATUS.md` and
  `VIDEO_UI_GAP_ANALYSIS.md`).
- **Shop Details (main Settings)**: no logo upload, no worked
  "₹1,000 → ₹1,120 GST" example text (already known/flagged).
- **No document-upload UI anywhere** (farmer documents, 7/12 PDF,
  presanction letter) -- follows from the missing storage endpoints
  above.

## What's actually solid (no action needed)

Farmer Filing's 3-step structure, geometry/area calc, BOQ/Material
List engine (Fixed Cost + PVC Fittings, batch/CML/govt-rate/rate),
Quotation (incl. Party & Bank Details, Size/Discount%, PDF),
Tax Invoice + stock ledger arithmetic, Purchase/Sales/Stock register
*data* (just not their CSV/print views), Scheme Dashboard incl. Held
on Register, Scheme Settings (just fixed to match the real app),
Products/Manufacturing Companies catalogs, the "Still to Complete"
checklist (built client-side in `FarmerFiling.razor`, matches Python's
own checklist logic).

## Suggested order (highest real-world impact first)

1. **Papers/Annexures 5/6/7 + combined document** -- without this, a
   scheme file literally can't be filed with the department from the
   .NET app; it's the single largest gap and was already the plan
   before the Scheme Settings detour.
2. **Farmer edit + Scheme file edit/delete** -- small, but a real
   everyday-use gap (typos happen; files get created by mistake).
3. **Auth / multi-user accounts** -- large, but this is a
   multi-dealer, multi-user desktop app; shipping without it means
   anyone with the .exe has full access with no accountability.
4. **CSV export/import + print views for Purchase/Sales/Stock, plus
   the 3 missing report types** -- same-shaped, mechanical work,
   reasonable to batch together.
5. **Interactive map + schematic drawing** -- the largest remaining
   *workflow* gap, but also the most structurally invasive (a real map
   component, polygon-based drawing).
6. Everything in the "Small" list -- quick, low-risk, can be picked up
   opportunistically alongside any of the above.
