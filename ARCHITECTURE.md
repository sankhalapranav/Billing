# Architecture — Pushkar Irrigation

## Stack

- **Frontend**: React 18 + TypeScript, Vite, React Router, TanStack Query,
  Leaflet (+ react-leaflet), i18next (en/mr), plain CSS modules (no heavy
  UI kit — the reference is a plain, compact, form-dense app, not a
  component-showcase SaaS dashboard).
- **Backend**: Python, FastAPI, SQLAlchemy 2.x ORM, Pydantic v2 schemas,
  Alembic migrations. Served with uvicorn.
- **Database**: SQLite (file-based, `pushkar.db`) for local/offline shop
  use. All models use SQLAlchemy so a later swap to PostgreSQL is a
  connection-string change plus running the same Alembic migrations —
  no SQLite-specific SQL is used in application code.
- **Geometry**: Shapely + pyproj on the backend for all polygon/area/length
  math (never approximated in browser JS alone). The frontend only
  collects points and renders what the backend returns.
- **PDF/Print**: server-rendered HTML print views (one per document type)
  opened in a new tab and printed via the browser's native print-to-PDF —
  no headless-Chrome dependency required in this sandbox; templates are
  built to real A4 print CSS (`@page`, `mm` units) so "Print" and "Save as
  PDF" both work from the same markup, matching how the reference app's
  own Preview/Print/PDF buttons behave (all driven by one print
  stylesheet).
- **Auth**: none in v1 (this is a single-shop desktop tool per the
  reference and the Windows `.bat` launcher) — reserved as a future
  phase, not built now, per "don't design for hypothetical future
  requirements."

## Directory layout

```
backend/
  app/
    main.py                 FastAPI app, CORS, router mounting
    db.py                   SQLAlchemy engine/session
    models/                 one module per entity group
    schemas/                Pydantic request/response models
    routers/                one module per API_SPEC.md resource group
    services/
      geometry.py            polygon area/length/orientation (Shapely/pyproj)
      design_engine.py        lateral generation, zones, valves, takeoffs
      boq_engine.py            design -> priced material list
      quotation_engine.py      BOQ -> quotation totals (GST/subsidy)
      numbering.py             file/invoice/quotation number sequences
      govt_links.py            external government portal link resolution (no live calls)
    seed.py                  seed data loader (idempotent)
  alembic/
  tests/
frontend/
  src/
    i18n/                    en.json, mr.json, language persistence
    layout/                  Sidebar, TopBar, AppShell
    pages/                   one folder per sidebar destination
    features/
      farmer-filing/          3-step wizard
      map/                     Leaflet field-corner picker
      design/                  material & layout step, schematic renderer
      quotation/
      invoice/
      stock/
      scheme/
    print/                   print-only routes (A4 templates)
    api/                     typed fetch client
run_windows.bat
README.md
USER_GUIDE.md
API_SPEC.md
DATABASE_SCHEMA.md
DESIGN_ENGINE.md
TEST_REPORT.md
```

## Government integration — service layer isolation

Per Section 36/37/38 and confirmed by the reference recording itself
(REFERENCE_ANALYSIS.md §1, §7), the product does **not** call any
government API. `services/govt_links.py` only resolves a configurable
label→URL map (Scheme Settings) and the frontend opens it with
`window.open(url, '_blank')`. There is no server-side HTTP call to any
`*.mahabhumi.gov.in` host, so there is nothing that can silently fail,
time out, or return fabricated geometry — the one honesty risk the master
prompt is most emphatic about is structurally avoided rather than merely
handled. If a future phase adds an actual scraping/API integration, it
must go through this same module so failures are isolated and surfaced as
the UI message pattern in Section 37, never a stack trace.

## Bilingual system

`i18next` with two namespaces (`en`, `mr`) covering every user-visible
string, including print templates (print routes read the same i18n
store). Language choice is written to `localStorage` and to
`GET/PUT /api/settings/ui` so it also survives a fresh browser profile on
the same machine (shop staff sharing one PC). Marathi is the default,
matching the reference's own "the department accepts these forms in
Marathi" default toggle state.

## Why not localStorage-as-database

Every domain entity (farmers, designs, BOQs, quotations, invoices, stock
movements, scheme files) is persisted via the FastAPI backend into SQLite
tables defined in DATABASE_SCHEMA.md. `localStorage` is used only for the
auto-save "draft" pointer (which file/step you were last on) and the
language preference — both pure UI conveniences, never the record of
truth.
