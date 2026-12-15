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
