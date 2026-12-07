# Pushkar Irrigation — Drip Design & Farmer Management

```
॥ अर्हम् ॥
PUSHKAR IRRIGATION
पुष्कर इरिगेशन
```

A production-track web application for an irrigation/agricultural
equipment dealer: farmer filing → land parcel → drip design → material
calculation (BOQ) → quotation → tax invoice → stock, bilingual in English
and Marathi.

Built for the exact workflow demonstrated in the project's reference
recording (see `REFERENCE_ANALYSIS.md` for the full screen-by-screen
breakdown) and the master specification in this repository's history,
reproduced with original Pushkar Irrigation branding rather than the
reference product's own branding/data.

## Documentation map

| File | What it covers |
|---|---|
| `REFERENCE_ANALYSIS.md` | Screen-by-screen analysis of the reference recording |
| `ARCHITECTURE.md` | Stack, directory layout, service boundaries |
| `DATABASE_SCHEMA.md` | Every table and its columns/relationships |
| `API_SPEC.md` | REST endpoint reference |
| `DESIGN_ENGINE.md` | How the drip-design geometry engine works, with worked numbers |
| `USER_GUIDE.md` | How to use the application day to day |
| `TEST_REPORT.md` | What has been tested and how, including known gaps |

## Stack

- **Backend**: Python, FastAPI, SQLAlchemy 2, Shapely + pyproj for all
  field/parcel geometry. Postgres (Neon) in the deployed cloud backend;
  SQLite for local dev and tests — see "Cloud sync & offline behaviour"
  below.
- **Frontend**: React + TypeScript (Vite), react-router, TanStack Query,
  Leaflet, i18next (English/Marathi). Also shipped as an Android app
  (Capacitor) talking to the same cloud backend.

## Cloud sync & offline behaviour

The desktop app (the `.exe`/installer below) and the Android app both
talk to one shared online backend (`Dockerfile`/`render.yaml`, deployed
on Render with a Neon Postgres database) — there is no "connect to your
shop PC over WiFi" step and no separate per-device database. Sign in
with the same username and password on either one and you see the same
farmers, quotations, invoices and stock.

This needs an internet connection to save anything, but not to keep
working: once you've loaded a screen, it keeps showing the last data
fetched even if the connection drops (an orange banner says so), and
reconnects automatically — view offline, edit online, not full offline
editing with sync conflicts to resolve later. Implementation: TanStack
Query's cache is persisted to `localStorage` (`frontend/src/lib/
queryClient.ts`) and a real-request-outcome offline detector
(`frontend/src/lib/offlineStatus.ts`) distinguishes "server
unreachable" from an ordinary HTTP error.

The Android app's bundled assets are a different origin from the API
(cross-origin), so it can't rely on the desktop app's same-origin
session cookie — it authenticates with a Bearer token captured from
login/register instead (see API_SPEC.md's "Auth" section).

## Running it

### Windows — download a ready-built copy (no build step at all)

`.github/workflows/build-windows.yml` builds `Pushkar-Irrigation-Setup.exe`
on a real Windows machine — GitHub's own `windows-latest` Actions runner,
not this project's own Linux dev environment, which can never produce or
run an actual Windows `.exe` itself (PyInstaller doesn't cross-compile).
This is the same distribution model KrushiSoft's own DRIP app uses for
its downloads (a public GitHub repo holding just the built releases):
push a tag like `v1.0.0` and the workflow publishes a GitHub Release
with that one `.exe` attached, so anyone gets a single direct download
link from the repo's **Releases** page — no one needs Python, Node, or
this repo's source checked out just to get the app. Running the
workflow by hand (Actions tab → this workflow → **Run workflow**, no tag
needed) instead attaches the same installer to that run as a
downloadable artifact, useful for trying a build before cutting an
actual versioned release.

Only the installer is published, deliberately — the portable
`PushkarIrrigation.exe` described below is also built (the installer
embeds it), but was previously uploaded alongside it too, which meant an
actual customer downloading from a run's artifact got two `.exe` files
with no indication which one to run, and installation would stall or
seem to "hang" from whichever one they picked first. `Pushkar-Irrigation-
Setup.exe` is the only one meant to reach a customer's machine.

The workflow also starts the built `.exe` on that real Windows runner
and confirms `/api/health` actually responds before calling the build
good — this is the first point in this project where the desktop build
has been executed on genuine Windows at all, rather than reviewed by
hand or run as a Linux-equivalent proxy (see `TEST_REPORT.md` §4w for
what that first real run did and didn't confirm).

### Windows — standalone `.exe` (no Python/Node needed to *run* it)

This is a single `PushkarIrrigation.exe` — copy it anywhere (Desktop, a
USB stick, another PC) and double-click it. No installs, no command
line, on the machine that runs it.

Building that `.exe` is a separate, one-time (or per-update) step that
**does** need Python and Node, done once on a dev machine:

1. Double-click `build_exe.bat`. It builds the frontend, installs
   PyInstaller, and packages everything — backend, frontend, Python
   itself — into one file.
2. Take the result, `dist_exe\PushkarIrrigation.exe`, and copy it
   wherever it'll actually be used.

Double-clicking the `.exe` opens the app in its own window (no browser
address bar or tabs, no visible console/command-prompt window either),
pointed at Pushkar Irrigation's own shared online server — the same
farmers, quotations, invoices and stock are available from any other
computer running this same app, or from the Android app, as soon as you
sign in with the same username and password. This needs an internet
connection: once signed in, data you've already loaded keeps showing
even if the connection drops, but saving anything new has to wait for
the connection to come back (see "Offline behaviour" below). Nothing
meaningful is stored on this computer — there's no local database file
to lose, move, or back up.
**Closing that window quits the app** — nothing else to do, the same as
any other desktop program (a fallback console does appear if Edge and
Chrome are both genuinely missing from the machine, since there's no
window to tie "quit" to in that case — startup/error details always go
to `%LOCALAPPDATA%\PushkarIrrigation\app.log` either way, not the
screen). There's nothing to reinstall when the code changes on the
server side; rerunning `build_exe.bat` is only needed if the launcher
itself changes.

This build was exercised end-to-end in this project's own Linux
environment (a Linux `.exe`-equivalent binary, not a Windows one —
PyInstaller doesn't cross-compile) and worked: seeded database, served
the real app, logged in, deep-linked routes. See `TEST_REPORT.md` §4o
for what that confirmed versus what could only be reviewed by hand.
Since this repo's own environment can't produce or run an actual
Windows `.exe`, that final step — does `build_exe.bat` behave the same
way on a real Windows PC — hasn't been directly confirmed; if it
doesn't, `pyproj`/`shapely`'s native libraries (see the error message
`build_exe.bat` prints on failure) are the most likely place to look.

### Windows — a real installer (Start Menu, uninstaller, no manual copying)

`build_exe.bat` (above) also builds `dist_exe\Pushkar-Irrigation-Setup.exe`
automatically — **no separate installer-building tool needed at all**:
no NSIS, no Inno Setup, nothing extra to install on the build machine or
fetch from the internet. `backend/setup_app.py` (frozen by the same
PyInstaller call already used for the app itself) *is* the installer —
it has the just-built `PushkarIrrigation.exe` and its icon embedded
inside it as data, and when run, copies them to
`%LOCALAPPDATA%\Programs\PushkarIrrigation` (no administrator prompt),
creates a Start Menu entry and a Desktop shortcut (via the Windows
Script Host's `cscript`, already built into every Windows install — no
extra Python package for that either), and registers a proper
uninstaller under **Settings → Apps → Installed apps**, exactly like
any other Windows program. Uninstalling calls
`PushkarIrrigation.exe --uninstall`, which removes the shortcuts, the
registry entry, and the disposable local browser-profile cache the
launcher used — since all real data (farmers, quotations, invoices,
stock) lives online rather than on this computer, uninstalling never
deletes anything you've saved; the installed app is its own
uninstaller, rather than shipping a second binary just for that. The
portable `PushkarIrrigation.exe` is still built locally alongside the
installer either way (the installer embeds it), but isn't handed out
anywhere alongside it — see the download section above for why
shipping both to a customer causes exactly the kind of "which file do
I run" confusion this installer exists to avoid.

Its icon is the same water-drop mark the web app itself uses
(`frontend/public/favicon.svg`, converted to `installer/pushkar.ico`) —
the installed app looks and feels like the same product as the web UI,
not a generic placeholder.

`setup_app.py` was compiled in this project's own environment with the
exact same PyInstaller command `build_exe.bat` uses, with a real
~53 MB payload embedded (not a placeholder) — confirmed a genuine
executable was produced, of the right size, with the payload really
inside it. What couldn't be confirmed here, for the same reason as the
`.exe` itself: actually running either one on a real Windows PC (this
project's own environment is Linux, and PyInstaller doesn't
cross-compile) — in particular, the parts that only make sense on
Windows at all (creating a `.lnk` shortcut via `cscript`, writing the
uninstall registry entry) could only be reviewed by hand, not executed.
See `TEST_REPORT.md` §4v.

**What actually ships to a customer**: only `Pushkar-Irrigation-Setup.exe`
itself, and it contains nothing but the compiled `PushkarIrrigation.exe`
and the icon — no separate installer-building tool's own files ride
along inside it. That compiled `.exe` was directly audited (not just
assumed clean): every file PyInstaller packs into it was listed and
checked — no `.py` source files (this project's own backend code is
compiled bytecode inside it, the same way any `.pyc` is; a third-party
package's source briefly leaking in as loose files was found and fixed),
no `node_modules`, no React source, no `.git`, no `.env`/secrets/API
keys, no test files, no dev configuration. See `TEST_REPORT.md` §4s for
exactly what was checked and how.

**To verify it on an actual clean Windows PC** (something this project's
own Linux environment cannot do — see §4s): install
`Pushkar-Irrigation-Setup.exe` on a machine (or a fresh VM/user account)
that has never had Python, Node, or this project's source checked out on
it, then confirm: the app opens and works with no console message about
a missing module or file; the Start Menu entry, Desktop shortcut, and
an "Apps & Features" entry all appear; uninstalling removes it cleanly
(it never deletes your actual data, since that lives online rather than
on this computer); and right-clicking the installed `.exe` → Properties
shows nothing revealing this machine's build path.

### Windows — desktop app without building an .exe

`run_desktop.bat` is a developer-only convenience, separate from the
cloud-connected app described above: it needs Python and Node
installed, builds and runs this project's own backend/frontend straight
from source, and stores its data in a local SQLite file under
`%LOCALAPPDATA%\PushkarIrrigation\pushkar.db` on that computer only —
it is **not** connected to the shared online database the `.exe`,
installer, and Android app all use, so anything entered through it
stays on that one machine and never shows up anywhere else. It's meant
for trying out code changes before they're deployed, not for day-to-day
shop use; use the `.exe`/installer above for that.

To stop the app, close the minimized **"Pushkar Irrigation - Server"**
window (check the taskbar if you don't see it — it starts minimized on
purpose so it doesn't clutter your desktop). Run `run_desktop.bat` again
any time to reopen the app; it reuses the server if one's still running.

Want a proper desktop icon for either option? Right-click the `.bat` or
`.exe` → **Send to → Desktop (create shortcut)**, then rename the
shortcut to "Pushkar Irrigation".

### Windows — development mode (two servers, for making code changes)

Double-click `run_windows.bat` instead if you're actively editing the
code. It opens the frontend with hot-reload at `http://localhost:5173`
and the backend at `http://localhost:8000` as two separate windows,
which is more convenient while developing but isn't a single desktop
app — use `run_desktop.bat` above for actually using the app day to day.

### Manually (macOS/Linux/Windows)

```bash
# Backend
cd backend
python3 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m app.seed                 # creates backend/pushkar.db and seed data
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000

# Frontend (separate terminal)
cd frontend
npm install
npm run dev -- --port 5173
```

Open `http://localhost:5173`. The API is at `http://localhost:8000`
(interactive docs at `http://localhost:8000/docs`).

### Default login

The app now requires signing in. A starter account is seeded once:

```
username: admin
password: admin123
```

This is a placeholder, not a real credential — change it immediately
after first sign-in under **Settings → Account**. It's only ever seeded
if the `users` table is empty, so re-running the seed script later won't
overwrite a password you've already changed.

Anyone else can create their own account straight from the Login screen
— it has a **Sign Up** tab alongside Sign In (username, your name,
password) that signs you in immediately once created. A self-registered
account is always an **operator**; there's no way to request the owner
role from that form. Only an existing owner can grant it, by creating the
account themselves from Settings → Users (below) with `owner` picked
explicitly.

The seeded account has the **owner** role. Owners get a **Users** card
under Settings to add more accounts (each with its own username and
either the `owner` or `operator` role), deactivate one, or reactivate it
— deactivating immediately kills that account's existing sessions too, not
just future logins. An owner can't deactivate their own account or the
last remaining active owner, so there's always at least one way in.
`operator` accounts can't reach user management at all (403 from the
API, not just a hidden button). Actions tied to a specific person — right
now, who recorded a filing's pre-sanction — are attributed to whichever
account was actually signed in when it happened.

### Running the backend tests

```bash
cd backend
python3 -m pytest tests/ -q
```

`tests/test_reference_numbers.py` runs the exact test case from the
reference recording end-to-end (farmer → parcel → design → BOQ →
quotation → invoice → stock) and asserts the results against the numbers
confirmed in `REFERENCE_ANALYSIS.md`.

## What's genuinely functional right now

- Bilingual sidebar/UI (English ↔ मराठी), persisted per browser.
- Farmer Filing 3-step wizard (Farmer & Field / Material & Layout /
  Review & Papers) with auto-save-on-continue and a "last saved" indicator.
- A Leaflet + Esri-satellite map where the operator marks the field's
  corners by clicking (matching the reference app's own workflow — see
  "Government integration" below); server-side geodesic area/length
  calculation via Shapely/pyproj, with the 7/12 recorded area kept
  strictly separate from the map-derived area.
- A real drip-design engine: laterals are generated by intersecting
  parallel rows with the actual field polygon (Shapely), not a fixed
  rectangle grid, so it degrades correctly to the reference's own
  rectangle case and also clips correctly for an irregular field.
- An auto-generated, editable Bill of Quantities (Fixed Cost + PVC
  Fittings & Accessories), plus a "Use calculated counts" action that
  fills it from the generated design.
- Quotation drafting with the exact GST/subsidy calculation validated
  against the reference recording's own printed numbers, a working A4
  print/PDF view (browser print, not a broken popup), and conversion to a
  Tax Invoice that posts real stock-out movements.
- **Quick Quotation** — "+ New Quotation" defaults to a walk-in flow: type
  a brand-new farmer's name/village/mobile directly (never picked from
  the existing farmer list), enter Area (ha) and lateral spacing, and
  "Generate materials from area" lists the same real, priced material
  list the Area-based BOQ path would (pipe/lateral/valves, auto-linked to
  real catalog products on an exact size match) — no map, design or
  scheme file needed first. Saving creates the farmer and the quotation
  together, with the usual subtotal → GST → grand total → subsidy-
  deducted breakdown. The original pick-an-existing-farmer + manually-
  typed-items flow is still there behind an "Existing Farmer" toggle, for
  a quotation tied to a scheme file's own farmer.
- Purchase entry that posts real stock-in movements against the shop's
  own priced catalog, with a batch number recorded per product line right
  when that stock arrives; a Stock Register view with a low-stock
  warning.
- Batch No. on a Tax Invoice line is picked from those real, already-
  recorded purchase batches (never typed freely), alongside a CML No.
  field; an "AUTHORIZED DEALER" badge on both the Tax Invoice and
  Quotation shows the actual manufacturing company's name once one is
  set.
- Pre-sanction tracking against a scheme filing: recording a pre-sanction
  number/date (with an optional letter upload, saved against that
  specific filing in the farmer's documents) moves the file's status to
  "pre-sanction approved" and shows a live 30-day validity countdown that
  goes red once expired — matching the real workflow where a Tax Invoice
  is issued only after pre-sanction is granted. A Dashboard widget lists
  every filing whose pre-sanction is within 7 days of lapsing or already
  has, so it doesn't only surface once someone opens that specific file.
- A printable drip-design drawing (laterals/submains/corners/area/scale).
- BOQ rows can link to a real catalog product (a Product column in the
  BOQ table); doing so fills the row's rate/unit/size from that product
  and, for Pipe/Lateral/Filter categories, suggests the file's
  Manufacturing Company's own registered CML number into the row's CML
  No. field. The Batch No. picker on the same row shows each real
  purchased batch's remaining quantity (purchased minus what's currently
  allocated across every filing), computed live, never stored.
- Print/PDF views (the browser's own Print/Save-as-PDF, same pattern as
  every other paper in this app) for the Purchase Register, Sales
  Register and Stock Book. Purchase (परिशिष्ट ५ (अ)) and Sales
  (परिशिष्ट ड) print one page per financial-year month, matching the
  real government Marathi forms exactly — built directly against an
  actual reference PDF the shop owner supplied: तालुका/जिल्हा/वितरकाचे
  नाव header fields, a "{month} निरंकर" banner on a month with nothing,
  Devanagari-numbered rows. Stock Book stays a single Marathi-labelled
  page (no government form to replicate for it specifically).
- A real login: session-cookie authentication (PBKDF2-hashed passwords,
  DB-backed sessions) protects every API route, with a change-password
  screen under Settings → Account. See "Default login" above.
- **PMKSY has its own real papers now, not PoCRA's.** PMKSY and PoCRA are
  genuinely different schemes with genuinely different paperwork —
  PMKSY's Layout Certificate, Moka Inspection report, Undertaking,
  Completion Certificate and Joint Holder Consent are transcribed from
  PMKSY's own reference documents, dispatched by the file's actual
  `scheme_id` (`app/services/papers.py::PAPERS_BY_SCHEME_CODE`) — the
  Papers panel and Print Documents page both fetch which papers apply to
  a given file from the backend rather than hardcoding one scheme's set.
  PMKSY also has a seeded subsidy rate (SC/ST 90%, small farmer 80%,
  general 75%, revision 2025-10) from the same circular, and a digitized
  15-row drip-subsidy cost-limit table: a quotation's subsidy is now
  capped at the government's recognized cost for that spacing/area
  instead of being computed on the full bill, with a visible "capped at
  Indicative Cost" badge whenever that ceiling actually binds.
- **Lateral pipe size (12mm/16mm), fixed once and reused.** Picked while
  drafting a quotation, it's written onto the scheme file the first time
  it's set and never asked again — the BOQ's Lateral row then auto-links
  to a real catalog product of that diameter, and the BOQ table's own
  Product picker filters the Lateral category down to that diameter too.
- **Optional survey-number → field-corner lookup.** Settings can hold a
  land-records provider (LegiScore) and API key; when configured, a
  "Fetch from Survey No." button on the field map can auto-fill all four
  corners from the survey number instead of tapping them. It's strictly
  additive — manual map-tapping always keeps working, on or off.
- **A manual, 5-stage application-status pipeline.** Being Prepared →
  Pre-sanction Received → Set Installed → Subsidy Claimed → Subsidy
  Received, each stage advanced by its own button click (never
  automatically), with a date recorded per stage. The last two stages
  also record the actual rupee amount claimed/received, shown next to
  the quotation's own up-front subsidy estimate so a mismatch between
  quoted and actually-disbursed is visible instead of silently living in
  two unconnected places.
- **Delivery Challan** — a real, numbered (`DC/{fy}/seq`) document
  listing only the items/quantity/unit actually handed to the farmer,
  deliberately with no rate/amount/pricing column anywhere on it or its
  print view (costing stays on the Quotation/Invoice). A scheme file can
  have more than one, for material delivered across several visits.
- The Farmer Filing wizard's final step now offers **Save** and **Save &
  Exit** separately — the latter saves and returns to the Farmer Filing
  list instead of leaving the operator stranded on the same page with no
  next action.
- The left sidebar is a **collapsible grouped tree** (Farmer Filing &
  Schemes / Farmers / Quotations & Billing / Purchase & Stock / Sales &
  Accounts / Reports & Tools) instead of one flat 24-item list —
  whichever group holds the page you're on auto-expands and stays
  highlighted, and the expand/collapse state is remembered per browser.

## Government integration — what it actually does

The reference recording never calls a government API — it has the
operator type District/Taluka/Village/Survey-Gat No., mark the field
corners on a satellite map themselves, and open the *official* Maharashtra
land-record portals (Bhulekh, Mahabhunakasha, the Aaple Sarkar digital
7/12 service) as external links in a new browser tab for reference. This
build reproduces exactly that pattern — see `REFERENCE_ANALYSIS.md` §1/§7
for the confirmed real URLs. There is no scraping anywhere in this
codebase, and no fabricated GIS/parcel data.

One real API integration now exists, and it's opt-in: Settings can hold
a survey-number lookup provider (LegiScore, a commercial land-records
API) and an API key, which lets the field map auto-fill corners from a
survey number instead of tapping them (`app/services/survey_lookup.py`).
It's off by default, built from the provider's own published request/
response shapes, and tested entirely against mocked HTTP responses —
this build's own outbound network is blocked from reaching
`legiscore.in`, so the real request shapes have never been exercised
against a live response. MahaBhumi (the official government portal) is
deliberately *not* implemented; picking it in Settings returns a clear
"not supported yet" error rather than silently doing nothing.

## Known simplifications (read before treating this as finished)

- **Location master: the full Maharashtra hierarchy is seeded** — all 36
  districts (current official names, including the 2023/2024 renames —
  Aurangabad → Chhatrapati Sambhajinagar, Osmanabad → Dharashiv,
  Ahmednagar → Ahilyanagar), all ~355 talukas, and all ~44,600 villages,
  sourced from a real government dataset (India's Local Government
  Directory, mirrored as CSV under the Government Open Data License –
  India — see `TEST_REPORT.md` §4x for exactly where from and how it was
  verified), not a hand-typed subset. District and village Marathi names
  are real (government-sourced); taluka Marathi names are real for about
  60% of talukas (borrowed from a same-named real village, or from this
  project's own already-verified district spellings) and fall back to the
  English spelling for the rest — mostly taluka-headquarter towns/cities
  that don't appear in a *village* list at all, so no verified Marathi
  spelling exists to seed. That fallback is a visible placeholder (Latin
  text where Marathi is expected), never a guessed transliteration —
  the same "don't fabricate government data" policy already applied to
  the PMKSY subsidy rate. It's fixed the same way any wrong location name
  is: the Farmer Filing wizard's District/Taluka/Village dropdowns each
  have a **"+ Add ... not listed"** control (`POST /api/locations/
  {districts,talukas,villages}`) — re-adding an existing taluka/village
  with the correct Marathi spelling upgrades the placeholder in place.
  That same control remains the escape hatch for anything hyper-local
  this dataset doesn't have, e.g. a brand new revenue village.
- **PoCRA's Annexure 5, Annexure 6, Annexure 7 and the Tax Invoice** are
  all implemented as real print views (`backend/app/services/papers.py`),
  transcribed verbatim from a fully-legible, completed reference paper
  set for the project's own test farmer (a real filled Annexure 6/5/7 +
  Tax Invoice, not the low-resolution video frames used earlier in
  development). Fixed legal Marathi clauses are copied word-for-word;
  only the farmer/parcel/design/BOQ-derived fields are substituted, and
  anything not on file (e.g. an unset manufacturer technical
  representative) prints as a blank line rather than a guess. All four
  documents are available individually or as one combined document from
  the Papers panel in Step 3, and the combined document also opens
  automatically right after converting a quotation to an invoice. The
  scheme name printed on Annexure 5 is read from whichever `Scheme` the
  file is actually under (`scheme_files.scheme_id`), not hardcoded.
- **PMKSY — Per Drop More Crop has its own real papers**, genuinely
  different from PoCRA's Annexure 5/6/7 set: a Layout Certificate, Moka
  Inspection report, Undertaking, Completion Certificate and Joint
  Holder Consent, transcribed from PMKSY's own reference pre-sanction
  letter documents the shop owner supplied — not PoCRA's forms reused
  under a different scheme name, which is what this build did before.
  Which paper set applies is resolved from the file's actual scheme code
  (`PAPERS_BY_SCHEME_CODE` in `papers.py`), and a `GET .../papers/
  available` endpoint means neither the Papers panel nor Print Documents
  ever hardcodes one scheme's papers. A `SchemeSubsidyRate` is now seeded
  for PMKSY too (SC/ST 90% / small farmer 80% / general 75%, 2025-10
  revision), along with a digitized 15-row drip-subsidy cost-limit table
  (`app/services/subsidy_cost_limit.py`) that caps a quotation's subsidy
  at the government's recognized cost for that spacing/area rather than
  the full bill. Both were transcribed from a real government circular
  the shop owner supplied, with the same "flag it, don't guess" caveat
  this project applies everywhere: `Scheme.authority_note` says plainly
  that an AI did the transcription and it hasn't been independently
  re-verified against the original circular. Scheme Settings' "Add
  subsidy rate" form still exists for correcting either scheme's rate, or
  adding one for RKVY, which remains unbuilt (`is_built = false`) for the
  same reason as before — no verified paper layout was available for it.
- **BOQ rows can now link to a real catalog product**, but it's still
  opt-in per row — "Use calculated counts"/area-lookup fill quantities
  but leave a row unlinked with rate 0.00 unless the operator also picks
  its product from the new Product column; a linked row gets its rate
  from that product's own price (Quotation Settings' rate card), which
  can itself still be 0.00 if never set there. An unlinked row's Batch
  No. picker also still can't scope to "this row's own product" and
  shows every recorded batch across the shop instead.
- **Reports** are minimal (CSV export per report) rather than the fuller
  PDF/Excel/date-range UI described in the spec.
- **Lateral-diameter auto-fill picks a default variant, not "the"
  product.** The catalog has several dripper-class/spacing variants per
  diameter (e.g. "12mm X 4 X 40cm X 2 Class" vs. "...3 Class"), so fixing
  a file's lateral size to 12mm/16mm auto-links the BOQ's Lateral row to
  the catalog's first matching product by sort order — a real, editable
  product_id the operator can still change, not a guess hidden from them,
  but it's a default pick, not a disambiguated one.
- **Purchase Register (Annexure 5A), Sales Register (Annexure D) and Stock
  Book** match the reference application's own three screens: one
  Authorised Company's register at a time, tracked against the nine fixed
  BIS component categories (PVC pipe / Lateral / Emitter online / Emitter
  inline / Filter / Dripper / Sprinkler pipe I / Sprinkler pipe II /
  Rotating nozzle — `backend/app/services/bis_categories.py`), with real
  opening-balance/carry-forward/running-total arithmetic
  (`backend/app/services/ledger.py`) computed live on every request rather
  than cached — see `API_SPEC.md` "Ledger arithmetic" for the exact rules.
  Purchase quantities are hand-entered per bill against these nine
  categories directly (decoupled from the shop's own priced product
  catalog, matching the reference form). Sales quantities are derived from
  each sold `invoice_item`'s catalog product via a `component_category`
  mapping (seed data maps "Pipe"→PVC pipe, "Lateral"→Lateral,
  "Filter"/"Sand Filter"→Filter); categories with no honest catalog
  correspondence yet (Dripper, Emitter, Sprinkler parts, Rotating nozzle —
  this build's catalog doesn't stock them as distinct SKUs) report a real,
  honest nil rather than a fabricated figure, and will populate
  automatically once the catalog carries matching products. Print/PDF now
  works (browser Print-to-PDF) for all three registers; Import/Export/
  Email are still rendered to match the reference layout but disabled —
  no such integration was built.
- The map's satellite tiles need outbound internet access to
  `server.arcgisonline.com` (Esri) at runtime — this was verified against
  a live server and confirmed to fail only in this sandboxed build
  environment (no outbound network), not in the application itself.

## Possible next features

The previous version of this list (link BOQ rows to products, show
remaining quantity per batch, a subsidy-rate entry form, CML auto-suggest,
print/PDF for the three registers, a login layer, a pre-sanction dashboard
widget, full Marathi coverage for Purchase/Sales/Stock, BOQ auto-linking,
configurable secure cookies, multi-user accounts, public self-signup,
Quick Quotation) has all been built — see `TEST_REPORT.md` §4h–§4k for
what each one does and how it was verified. Since then:

- The "Still to Complete" checklist (Farmer Filing Step 3) is now fully
  bilingual — the backend returns translation keys
  (`checklist.farmer_identity_number`, etc.) instead of raw English text,
  looked up client-side the same way every other label in the app is.
- Reports gained a date-range picker (Sales/Purchase/Quotations — the
  three report types with a real per-record date) and a Print/PDF view
  for every report, including Stock and Farmers, which have no date
  range to filter by.
- Purchase/Sales/Stock's Export buttons are real now (CSV, built from the
  exact same figures the on-screen register and its PDF view already
  show). Purchase also gained a real Import: bulk-adding historical
  Annexure 5(A) bills from a CSV at the category-quantity level the
  register tracks — never priced items, since a CSV of old bills has no
  honest per-line rate to invent. A bill number already on file is
  skipped, never overwritten, so re-uploading the same file twice is
  always safe. Sales/Stock stay import-only-via-the-real-flow (an invoice
  through quotation → convert-to-invoice, a stock balance computed live)
  — importable raw records for either would bypass the numbering/GST/
  stock-movement logic that makes them trustworthy in the first place.

- Purchase and Sales' Print/PDF views were rebuilt to match the real
  government Marathi forms exactly, page by financial-year month, built
  directly against an actual reference Parishisht ड PDF the shop owner
  supplied (previously a single-page, English-labelled layout). See
  "What's genuinely functional right now" above and `TEST_REPORT.md`
  §4m.

- The app can now be run as an actual single-window desktop app
  (`run_desktop.bat`) instead of two dev-mode browser tabs — see
  "Running it" above and `TEST_REPORT.md` §4n.
- It can also be packaged as one standalone `PushkarIrrigation.exe`, or
  a real installer with a Start Menu entry and uninstaller
  (`Pushkar-Irrigation-Setup.exe`, via `build_exe.bat`) that needs no
  Python or Node install to run — and needs no separate installer-
  building tool either (no NSIS, no Inno Setup): `setup_app.py` is a
  second, small PyInstaller build that IS the installer, with nothing
  but Python's own standard library. The frozen build was also directly
  audited to confirm no project source, dev files, or secrets reach a
  customer. See "Running it" above and `TEST_REPORT.md` §4o–§4v.
- All 36 Maharashtra districts, ~355 talukas and ~44,600 villages are
  seeded from a real government dataset — see "Known simplifications"
  above for the source and what's still a visible placeholder. The Farmer
  Filing wizard's District/Taluka/Village fields also keep a live
  "+ Add ... not listed" control for anything this dataset doesn't have.
  Once a village is picked, the field map (Step 2) auto-locates itself
  there via the same Nominatim lookup its own place-name search box
  already used, instead of opening on the state-wide default view. See
  `TEST_REPORT.md` §4p and §4x.
- A fresh install no longer carries this project's own business
  identity — `Settings.shop_name`/mobile/address seed blank now (this
  app is distributed to other dealers, not just one shop), and a banner
  prompts a new owner to fill theirs in until they do. The taluka/
  village "+ Add" controls above also now open themselves with a plain-
  language hint the moment a selected district/taluka's list comes back
  empty, instead of sitting behind an easy-to-miss link. The `.exe`/
  installer path no longer shows a console window at all — closing the
  app's own window quits it, the same as any other desktop program. See
  `TEST_REPORT.md` §4t.
- A design-system pass, scoped after a screenshot from a different
  commercial dealer app: refined shared card/sidebar/table styling
  (used by every page) and rebuilt the Dashboard specifically with a
  one-line summary, per-stat explanatory hints, and two genuinely new
  cards — quotations broken down **by scheme** and a **Lately** recent-
  activity feed with real farmer names and amounts, neither of which
  existed before. See `TEST_REPORT.md` §4u for what this did and didn't
  cover — it's a shared-primitives refinement plus one flagship page,
  not a bespoke rebuild of every page.
- The Windows build now actually runs on real Windows, not just this
  project's own Linux environment — see "Running it" above and
  `TEST_REPORT.md` §4w. It caught (and this fixed) a real bug on its
  first attempt: `--icon`'s path was resolved wrong in exactly the same
  way `--add-data` was in §4r, missed because the fix wasn't
  re-verified locally before pushing. Second attempt passed completely,
  including actually starting the built `.exe` and getting a real `200`
  from `/api/health`.

See `TEST_REPORT.md` §4l–§4w for the full detail on this and the
previous batches. Since then:

- **PMKSY now has its own real papers and a seeded subsidy rate** (it
  previously reused PoCRA's forms under a different scheme name, and had
  no rate seeded at all), plus a digitized government cost-limit table
  that caps a quotation's subsidy instead of computing it on the full
  bill — see "Known simplifications" above for exactly what was
  transcribed and the AI-transcription caveat attached to it.
- **An optional survey-number → field-corner lookup** (LegiScore), off by
  default and additive to manual map-tapping, never a replacement for it
  — see "Government integration" above for what's actually been verified
  about it versus just built from documentation.
- **The application-status pipeline is no longer dead past pre-sanction.**
  Set Installed / Subsidy Claimed / Subsidy Received are now real,
  manually-triggered stages with dates (and, for the last two, actual
  claimed/received ₹ amounts reconciled against the quotation's own
  estimate) — previously `STATUS_STAGES` listed all five stages but
  nothing anywhere ever set the last three.
- **Lateral pipe size (12mm/16mm) is fixed once and reused** for BOQ
  auto-fill/auto-filter, instead of the Lateral row always being left
  unlinked with no honest size to match against.
- **Delivery Challan** — a new, numbered, pricing-free document for what
  was actually handed to the farmer, supporting delivery across more
  than one visit.
- The Farmer Filing wizard's last step now has a real **Save & Exit**
  action, and the **left sidebar is a collapsible grouped tree** instead
  of one flat 24-item list.

What's left:

- **Email** for the Purchase/Sales/Stock registers — the button stays
  disabled; it needs real SMTP credentials this build doesn't have, and
  won't be faked into "working."
- **Excel** (`.xlsx`) export/import specifically, as opposed to CSV —
  CSV opens in Excel/Sheets/LibreOffice directly, so this was judged not
  worth a new dependency unless a real need for native `.xlsx` (formulas,
  multiple sheets, formatting) comes up.

## Test farmer used throughout development

Matches the master specification's own test case and the reference
recording: village **kekatnibhora** — seeded under its real LGD spelling,
**Kekat Nimbore**, since §4x moved the location master onto that
government dataset — taluka **Jamner**, district
**Jalgaon**, Gat No. **152/2**, 7/12 area **1.21 ha**, crop कापूस
(Cotton), spacing 1.2×0.6 m, scheme **PoCRA**. Running the seed script and
walking through Farmer Filing with these values reproduces the reference
recording's own numbers (10,083 m suggested lateral, 16,806 estimated
plants, ₹1,57,913.18 quotation grand total at the sample rates in
`TEST_REPORT.md`).
