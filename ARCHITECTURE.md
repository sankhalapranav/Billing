# Architecture — Pushkar Irrigation

## Stack

- **Frontend**: React 18 + TypeScript, Vite, React Router, TanStack Query,
  Leaflet (+ react-leaflet), i18next (en/mr), plain CSS modules (no heavy
  UI kit — the reference is a plain, compact, form-dense app, not a
  component-showcase SaaS dashboard).
- **Backend**: Python, FastAPI, SQLAlchemy 2.x ORM, Pydantic v2 schemas.
  Served with uvicorn. No Alembic: schema changes are additive-only
  `ALTER TABLE`/`CREATE TABLE` statements applied automatically at
  startup (`app/db.py::run_light_migrations`) — see
  `PRODUCTION_BACKUP_RESTORE_RUNBOOK.md` §0 for why this makes a
  pre-deploy backup mandatory rather than optional. (Corrected here after
  `PHASE_A_REPOSITORY_AUDIT.md` found this doc still claimed Alembic.)
- **Database**: Postgres (Neon, free tier) in the deployed cloud backend
  that the desktop and Android apps both talk to — all real shop data
  (farmers, quotations, invoices, stock) lives there, shared across
  every device. SQLite (file-based, `pushkar.db`) is still used for
  local development and the test suite only. `app/db.py` picks the
  dialect from `DATABASE_URL` at startup (unset → SQLite); no
  dialect-specific SQL is used in application code, so the same models
  and migrations run against either.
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
- **Auth**: username/password sign-in, session-cookie based for the
  desktop app (same-origin, since it's just a browser window pointed at
  the cloud backend) with a Bearer-token fallback for the Android app
  (its bundled assets are a different origin from the API, so it can't
  rely on cross-origin cookies) — see API_SPEC.md's "Auth" section.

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
      design_engine.py        lateral + submain generation (Shapely polygon clipping).
                               Mainline routing and automatic zone/valve/fitting
                               placement from network topology are NOT implemented --
                               see PHASE_A_REPOSITORY_AUDIT.md. DesignZone exists as a
                               model but no code path ever populates it.
      boq_engine.py            design -> advisory priced material list (simplified
                               takeoff-count stand-ins for some fitting categories,
                               not real topology-derived counts -- see audit above)
      quotation_engine.py      BOQ -> quotation totals (GST/subsidy)
      numbering.py             file/invoice/quotation number sequences
      govt_links.py            external government portal link resolution (no live calls)
      survey_lookup.py         third-party (LegiScore) boundary-by-survey-number
                               lookup, gated behind a Settings-configured API key;
                               never exercised against a live response (network-
                               blocked in every build environment so far); the
                               official government provider is deliberately a
                               "not supported yet" stub, never guessed at
      parcel_selection.py      partial-area selection validation (containment/
                               self-intersection/overlap) for DesignSelectionPolygon
    seed.py                  seed data loader (idempotent)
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
movements, scheme files) is persisted via the FastAPI backend into the
tables defined in DATABASE_SCHEMA.md (Postgres in production, SQLite in
local dev — see "Stack" above). `localStorage` is used only for the
auto-save "draft" pointer (which file/step you were last on), the
language preference, the Android app's auth token, and (since the
"view offline, edit online" change) a cached copy of recently-fetched
data so the app still shows something with no connection — none of
these are ever the record of truth; a lost/cleared browser profile only
means that device has to re-fetch from the server, not that any data is
gone.
