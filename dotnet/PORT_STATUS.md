# .NET port status

Tracks progress porting Pushkar Irrigation from the Python/FastAPI +
React backend (`backend/`, `frontend/`) to C# / .NET 10, per the
customer's decision to move to:

- **Backend**: ASP.NET Core Web API + Entity Framework Core + SQLite
- **PDF generation**: QuestPDF (Annexures, Tax Invoice, Quotation)
- **Excel generation**: ClosedXML (Annexure 5K / register exports)
- **UI**: .NET MAUI + Blazor, native across Windows and iOS, replacing
  the React frontend entirely (the customer's explicit choice over
  keeping React in a WebView shell)

Decided and confirmed with the customer:

- The port runs **in parallel** with the live Python/React app. The
  Python app keeps getting bug fixes and features for the customer
  currently using it; nothing here replaces it until the port reaches
  full parity and is explicitly cut over.
- The UI layer is a **full native rewrite in MAUI/Blazor**, not a
  React-in-a-WebView shell -- a second rewrite on top of the backend
  one, done deliberately rather than reusing the existing frontend.

## What's real and tested right now

A vertical slice through the whole stack, built and verified in this
sandbox (not just written):

- **`PushkarIrrigation.Domain`** -- `QuotationEngine` (direct port of
  `backend/app/services/quotation_engine.py`'s totals formula) and
  `FinancialYear` (see "A bug found while porting" below). Plus seven
  EF Core entities: `Settings`, `QuotationSettings`,
  `ManufacturingCompany`, `Farmer`, `Quotation`/`QuotationItem`,
  `ProductCategory`/`Product`.
- **`PushkarIrrigation.Data`** -- `AppDbContext` (SQLite, EF Core) and
  `SeedData` (direct port of `backend/app/seed.py`'s
  `_seed_settings`/`_seed_quotation_settings`/`_seed_catalog`, same
  values, same "blank shop identity, no default crop" reasoning, same
  18-category real product catalog with the same rates and the same
  honest BIS component-category mapping).
- **`PushkarIrrigation.Api`** -- a real ASP.NET Core Web API with
  working controllers for Settings, QuotationSettings, Manufacturing
  Companies (full CRUD), Farmers (minimal), Products (categories list,
  filtered list, rate updates), and Quotations (create / list / get /
  update, with real totals recomputed via `QuotationEngine` on every
  save, and a `QuotationItem` can now reference a real seeded `Product`
  via an actual FK) -- confirmed by actually running `dotnet run` and
  hitting it with `curl`, not just passing unit tests. A live request
  round-trip for a quotation with subsidy + file expense returned the
  exact same numbers as the Python backend's own test fixture for the
  same inputs.
- **`PushkarIrrigation.Tests`** -- 28 xUnit tests, all passing, run 3x
  to confirm no flakiness. `QuotationEngineTests` cross-checks its
  numbers against `python3 -c "...compute_totals(...)"` run on the
  actual Python source, not just reasoned about; `ProductsControllerTests`
  does the same for the seeded catalog (18 categories, Pipe's
  `pvc_pipe` component-category mapping, and exact rates, all
  cross-checked by actually running the Python seed against a scratch
  database and reading its output, not by re-typing the Python source
  and hoping it matches). The API tests use `WebApplicationFactory<Program>`
  -- a real HTTP pipeline against a fresh SQLite file per test, the
  same idea as the Python backend's own `tests/conftest.py` TestClient
  fixture.
- **CI**: `.github/workflows/dotnet-backend.yml` builds, tests, and
  smoke-tests the API on every push touching `dotnet/`, on **both**
  `ubuntu-latest` and `windows-latest` -- not just Linux, after a real
  Windows run caught a bug Linux couldn't (next section).

## Deferred within this catalog slice (scoping decision, not an oversight)

`BoqItem` and `ProductRate` (Python's `app/models/catalog.py`) are not
ported yet. `BoqItem` has real foreign keys to `SchemeFile` and
`Design`, neither of which exist here yet -- porting it now would mean
either faking those relationships or porting the entire Farmer Files
workflow and drip-design engine as a side effect of "just the catalog."
Deferred until `SchemeFile`/`Design` get their own pass, tracked below
under "Not started yet."

## A real cross-platform bug, caught by an actual Windows run

The first version of this port passed 20/20 tests in this sandbox
(Linux) and in CI (Linux-only at the time) -- then failed 8/20 on the
customer's own Windows machine with:

```
System.IO.IOException: The process cannot access the file
'...\Temp\pushkar_test_....db' because it is being used by another
process.
```

Root cause: `Microsoft.Data.Sqlite` (via `SQLitePCLRaw`) pools native
SQLite file handles for reuse across connections, independently of the
`DbContext`/host lifetime -- disposing the test host does not release
them. **POSIX lets you delete a file that something else still has
open** (Linux/macOS `unlink` semantics), so `TestApiFactory`'s original
cleanup (`File.Delete(DbPath)` right after disposing the host) worked
by accident on Linux and would have kept silently "passing" in CI
forever. Windows refuses to delete a file with any open handle, full
stop -- so the very first real Windows run surfaced a bug that had been
latent since the port's first commit.

Fixed by calling `SqliteConnection.ClearAllPools()` before deleting the
file (forces the native handles closed on every OS), plus a short retry
loop as a second line of defense against Windows' own antivirus/search-
indexer transiently locking a brand-new temp file. Re-verified: 20/20
passing, 3 consecutive runs, no flakiness -- and CI now runs the whole
suite on `windows-latest` too, so a regression of this exact class of
bug fails the build instead of reaching a customer again. Same lesson
this repo already learned once before for the Python app's own Windows
`.exe` (`build-windows.yml` exists for exactly that reason) -- applied
here proactively rather than after a second surprise.

Run it yourself:

```bash
cd dotnet
dotnet build
dotnet test
dotnet run --project src/PushkarIrrigation.Api   # serves on :5000/:5001 by default
```

## A bug found while porting (flagged, not silently fixed only here)

Porting `numbering.py::next_quotation_number` surfaced a real latent bug
in the **live Python app**: it stamps a new quotation's financial-year
label using `financial_year_label(datetime.now().year)` -- today's
calendar year with no April cutoff. For a quotation created in
January-March, this gives the *next* financial year's label instead of
the current one (e.g. a quotation on 2027-02-10 gets numbered
"…/2027-28/…" instead of the correct "…/2026-27/…"). The correct,
April-aware logic already exists elsewhere in the same Python codebase
(`ledger.py::current_financial_year`) and is used for everything else
(Scheme Settings defaults, register month tabs) -- just not for
quotation/invoice numbering specifically.

This port's `FinancialYear.Current()` uses the correct April-aware
logic from the start (see its own doc comment). The Python bug is not
yet fixed in `backend/` -- it's a small, safe, well-scoped fix (change
one call site in `app/routers/quotations.py` and its `invoices.py`
counterpart to use `ledger.current_financial_year()` instead of
`numbering.financial_year_label(datetime.now().year)`), worth doing
regardless of the .NET port's timeline since it affects the live app
every January-March. Ask if you want it fixed now.

## Deliberately not ported (design decisions, not oversights)

- **Financial-year start month as a user setting.** The reference video
  showed a "Year starts in" dropdown; neither this port nor the current
  Python app expose it as editable, because India's financial year is
  fixed by law to April-March and every register in this app
  hard-depends on that. Kept as a schema column (`Settings.FyStartMonth`)
  for parity, never exposed via the API.
- **Partial-update PUT semantics on `QuotationSettingsController`/
  `SettingsController`** don't yet distinguish "field omitted" from
  "field explicitly sent as null" the way the Python backend's
  `model_dump(exclude_unset=True)` does -- a client currently can't
  clear a text field back to null via PUT. Not exercised by any current
  test; worth a proper fix (e.g. an `Optional<T>` wrapper type) before
  this matters for a real field.
- **Manufacturing Company delete guard.** The Python backend refuses to
  delete a company still referenced by a Purchase, opening balance,
  GSTR filing, or scheme file. Deferred until those tables are ported --
  right now delete is unconditional. Not a silent gap: flagged in the
  controller's own doc comment.

## Not started yet

Everything else in the Python backend: Districts/Talukas/Villages
location master, LandParcel/LandParcelCorner + GPS geometry, Scheme/
SchemeSettings/SchemeSubsidyRate, SchemeFile + the 3-step Farmer Files
workflow, Design/DesignLine/DesignZone (the drip layout engine),
BoqItem + the material list engine (deferred, see above -- needs
SchemeFile/Design first), Invoice, Purchase/Sale/StockMovement + the
ledger (Annexure 5(A)/D/Stock Book), GSTR filing, auth (multi-user +
sessions), Reports, and every printed paper (Annexure 5/6/7, Tax
Invoice, the registers) -- the QuestPDF work. None of this has C# code
yet.

The entire MAUI/Blazor UI has not been started, and **cannot even be
scaffolded from this Linux sandbox**: `dotnet workload install maui`
fails outright with "Workload ID maui isn't supported on this
platform" -- confirmed by actually trying it, not assumed. MAUI's
iOS/Mac Catalyst/Windows workload packs require a Windows or macOS
host even to install, before any question of building for a specific
target arises; iOS builds specifically need Xcode, which only runs on
macOS. The `dotnet-backend.yml` CI workflow deliberately excludes the
MAUI project for this reason. The concrete next step is a second CI
workflow on `windows-latest` (for the Android/Windows workloads, which
that runner supports) and eventually `macos-latest` (for iOS/Mac
Catalyst) -- mirroring exactly how `build-windows.yml` was built for
the Python app's own PyInstaller `.exe`, where real bugs (an
`--icon` path, a missing `--add-data` entry) were only caught by an
actual run on a real Windows machine, not by local reasoning.

## Suggested order for continuing this port

1. ~~Fix the Python numbering bug above~~ -- done, on `claude/keen-pasteur-603k79`.
2. ~~Port Product/ProductCategory~~ -- done, this branch. `BoqItem`
   itself deferred to whenever `SchemeFile`/`Design` get ported (see
   "Deferred within this catalog slice" above).
3. Port Purchase/Supplier/StockMovement + `ledger.py`'s register math --
   the single most-tested, most-validated piece of the Python backend
   (its own formulas were checked against a real government Excel
   export), so it deserves the same numeric-parity-test treatment
   `QuotationEngineTests` got here.
4. Stand up the QuestPDF printing pipeline against one paper (the Tax
   Invoice is the smallest) before attempting all of them.
5. Get a `windows-latest` CI job actually scaffolding and building a
   MAUI Blazor Hybrid project for real, before writing much Razor UI
   code blind.
