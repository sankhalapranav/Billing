# Manufacturer and GST Configuration

How the shared manufacturer reference list, per-GSTIN authorisation
limits, and the district-based scheme-filing restriction actually work.
From `app/routers/manufacturer_master.py`,
`app/services/district_restriction.py`, and `app/seed.py`.

## 1. The manufacturer master

`app/data/manufacturer_master.csv` is 174 manufacturer records supplied
as a reviewed Excel sheet, transcribed verbatim into
`ManufacturerMasterEntry` (`app/seed.py::_seed_manufacturer_master`,
idempotent — matched by name so re-running it never creates
duplicates). **Global, not tenant-scoped** — every business searches
the same list, the same way every business already searches the same
`District`/`Taluka`/`Village` tables.

Only `name`, `address`, `contact_person`, `mobile`, `email`, `pan` and
`pin_code_candidates` were carried over. The source sheet's own notes
are explicit that GSTIN, CML and district were deliberately left blank
rather than invented — so this import carries no such columns at all.
`review_status` ("Ready for review") and `active_status` ("Pending
verification") are exactly what the sheet shipped with; nothing here is
treated as pre-verified.

Browse it: `GET /api/manufacturer-master?search=...` — read-only, any
signed-in business member, no capability needed (browsing the shared
list to decide what to request isn't itself a GST-registration change).

**No business can add to this list directly.** The only way a brand
new manufacturer enters it is the request/approve workflow in §1a — a
shop account has no endpoint that inserts into `ManufacturerMasterEntry`
at all.

### 1a. Requesting a manufacturer that isn't in the master yet

`POST /api/manufacturer-requests` (`manage_settings`-gated) — a
business asks for a manufacturer the search above didn't find, with
whatever contact details it has. This creates a `ManufacturerRequest`
row (global, not tenant-scoped — a super-admin reviews every business's
requests in one place), `status="pending"`. Rejected if the name
already exists in the master, or a pending request for the same name
from the same business already exists.

`GET /api/manufacturer-requests/mine` lets the requesting business
track its own requests' status (pending/approved/rejected, with the
rejection reason if any).

A **super-admin** — `User.is_superadmin`, an app-wide flag set directly
in the database, never through any API, held by the seeded `admin`
account by default (`app/seed.py`) — reviews the queue:

- `GET /api/manufacturer-requests` (optionally `?status=pending`) —
  every business's requests, with which business asked.
- `POST /api/manufacturer-requests/{id}/approve` — creates (or reuses,
  matched by name, so two businesses requesting the same real
  manufacturer never create two master rows) a `ManufacturerMasterEntry`
  and links it to the request.
- `POST /api/manufacturer-requests/{id}/reject` — `{reason}`, recorded
  on the request.

**Approval only makes a manufacturer searchable in the master — it
never authorises it for the requesting business.** That's still the
separate, explicit step in §2, under the same 2-per-GSTIN cap as any
other master entry. The frontend review screen
(`frontend/src/pages/ManufacturerRequestsAdmin.tsx`, reachable from a
banner on Settings that only a superadmin account sees) says this
explicitly so a reviewer doesn't assume approving grants access.

## 2. Authorising a manufacturer for your business

**Authorising** a master entry (`POST /{business_id}/authorized-
manufacturers`, `manage_settings`-gated) creates an ordinary
`ManufacturingCompany` row for your business, linked back to the master
entry via a nullable `manufacturer_master_id` column — not a second,
parallel list. This is deliberate: every existing dropdown across
products, purchase, OCR confirmation, stock, batch, delivery challan,
tax invoice and reports already queries `ManufacturingCompany` for the
active business, so an authorised manufacturer shows up in all of them
with **zero changes** to any of those call sites.

Requirements and limits, enforced server-side:

- Your business must have a GSTIN on file (`Settings.gstin`) before
  authorising anything — there is no GST registration to restrict
  against otherwise.
- **Maximum 2 manufacturers** per business.
- No duplicate authorisation of the same master entry.
- `GET /{business_id}/authorized-manufacturers` lists the current ones;
  `DELETE /{business_id}/authorized-manufacturers/{manufacturing_company_id}`
  revokes one.

Revoking only clears the `manufacturer_master_id` link — the
`ManufacturingCompany` row itself, and every past purchase, scheme file
or GSTR filing that already references it, is untouched. Historical
transactions always keep their original manufacturer reference, even
after the authorisation behind it is removed.

Every authorise/revoke writes an `AuditLog` row
(`app/services/audit.py`) naming the manufacturer and the GSTIN it was
authorised under.

### 2a. There is no other way to add a manufacturer

`POST /api/manufacturing-companies` — the old free-form "type any name,
no cap, no review" create endpoint — **no longer exists** (`app/routers/
crops.py`). It used to be reachable both from Settings and from a quick
"+ Add company" control embedded directly in the Purchase, Sales and
Stock Book pages (`frontend/src/components/CompanyPicker.tsx`) — the
exact bypass of the 2-per-GSTIN cap this whole workflow exists to close.
That control now only links to Settings; it creates nothing itself.

`PUT /manufacturing-companies/{id}` still works for a company's own
operational fields (technical representative, CML numbers, mobile,
address) — but for a master-linked company (`manufacturer_master_id`
set), it refuses to change `name` or `gstin`: those are the master
entry's identity, not this business's to rewrite, and renaming one in
place would let an authorised slot quietly become a different,
unauthorised manufacturer without ever going through authorise/revoke.
A company created the old way, before this restriction existed
(`manufacturer_master_id` is null), is unaffected — its name was always
this business's own to set, and nothing about its existing data changed.

`backend/tests/test_manufacturer_requests.py::
test_third_manufacturer_cannot_be_authorized_through_any_route` is the
standing regression test for all of this at once: the removed free-form
endpoint, a third authorize call (including against a brand-new,
just-approved master entry), and a PUT rename of an already-authorised
slot.

## 3. District-based scheme-filing restriction

A **separate** authorisation list, same shape: `POST /{business_id}/
authorized-districts` (`manage_settings`-gated, GSTIN required, max 2,
no duplicates, audit-logged), backed by `AuthorizedSchemeDistrict`
(tenant-scoped, FK to the real `District` table — see
`MAHARASHTRA_LOCATION_MASTER.md`).

**A business with no authorised districts yet is never restricted** —
this is the default for every install that predates this feature, or
simply hasn't set a GSTIN. The restriction is opt-in: it only starts
applying once an owner actually authorises at least one district.

Once authorised districts exist, `app/services/district_restriction.py`
checks the **land's own district** (never just the farmer's residential
village — a farmer can live in one district and farm land in another)
against that list, at every point a scheme file is created, edited, or
advanced through its pipeline, and at the moment a quotation converts
to a filing:

- `POST /api/scheme-files`, `PUT /api/scheme-files/{id}`
- `POST /api/scheme-files/{id}/advance/{status}` (so a restriction set
  up *after* a file already exists still stops it progressing further)
- `POST /api/quotations/{id}/convert-to-filing`

A blocked attempt gets **HTTP 403** with this exact message:

> This farmer's land district is not registered under your GST
> registration. You can manage farmer details, but scheme filing and
> subsidy processing are not permitted for this district.

**Ordinary farmer registration, land registration, quotations and sales
are never gated by this at all** — only government scheme filing
itself. Registering a farmer or recording their land in a
non-authorised district always works; starting or advancing a
*scheme file* for land in that district is what's blocked.

## 4. Where to configure this

Settings → "Manufacturers & Districts for Scheme Filing"
(`frontend/src/pages/Settings.tsx`), visible only to a role with
`manage_settings`. Shows the current GSTIN, both authorised lists with
their 2-item caps, a searchable manufacturer picker against the master
list, and a district dropdown.
