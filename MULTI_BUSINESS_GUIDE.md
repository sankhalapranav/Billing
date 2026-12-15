# Multi-Business Guide

How Pushkar Irrigation isolates one dealer/shop ("business") from
another in the same shared cloud database. Written from the real code
(`app/models/base.py`, `app/services/tenancy.py`,
`app/routers/businesses.py`), not from the original design intent —
where the two differ, this document follows what's actually running.

## 1. The core idea

One shop using this ERP is one row in `businesses` (`app/models/business.py`).
A single login (`User`) can belong to more than one business at once —
each one through its own `BusinessMembership` row, which is also where
that account's *role in that specific business* lives (see
`USER_ROLES_AND_PERMISSIONS.md`). A person who helps run two unrelated
shops signs in once and switches between them from the Business
Switcher; their access in one is completely independent of their role,
or even their existence, in the other.

Nearly every table that holds a shop's own data — farmers, land
parcels, quotations, invoices, stock, scheme files, vouchers, and so on
— carries a `business_id` foreign key. Every router that touches one of
those tables takes `business: Business = Depends(get_active_business)`
(or `Depends(require_permission(...))`, which resolves it the same way)
and filters every query by `business.id`. There is no second mechanism,
no separate "tenant" concept, and no per-table opt-out: either a model
extends `TenantBase` and is scoped, or it doesn't and isn't.

## 2. Which tables are scoped, and which are deliberately global

`TenantBase` (`app/models/base.py`) is the one place `business_id` gets
added; `TimestampedBase` is everything else (id, created_at, updated_at,
no business_id). As of Phase 5, by table:

**Tenant-scoped (`TenantBase`) — one business's own data:**
`Farmer`, `FarmerDocument`, `LandParcel`, `Quotation`, `Invoice`,
`CashSale`, `DeliveryChallan`, `Voucher`, `CreditDebitNote`,
`SchemeFile`, `SchemeSettings`, `Purchase`, `Supplier`, `StockMovement`,
`ComponentOpeningBalance`, `GstrFiling`, `Product`, `ProductCategory`,
`ManufacturingCompany`, `AuthorizedSchemeDistrict`, `Settings`,
`QuotationSettings`, `RequiredDocumentType`.

**Global (`TimestampedBase`) — shared reference data, or child rows
reached only through a scoped parent's own id:**
- Government/location reference data nobody should fork a private copy
  of: `District`, `Taluka`, `Village` (the full real Maharashtra
  location master — see `MAHARASHTRA_LOCATION_MASTER.md`),
  `GovtRecordLink`, `Crop`, `Scheme`, `SchemeSubsidyRate`.
- The shared manufacturer reference list: `ManufacturerMasterEntry`
  (see `MANUFACTURER_AND_GST_CONFIGURATION.md` — *authorising* one for
  a business is scoped, via `ManufacturingCompany`; the master list
  itself is not).
- Pure child rows always reached through a parent's own id, so scoping
  them a second time would be redundant: `QuotationItem`, `InvoiceItem`,
  `CashSaleItem`, `DeliveryChallanItem`, `PurchaseItem`,
  `PurchaseComponentItem`, `CreditDebitNoteItem`, `Payment`, `BoqItem`,
  `LandParcelCorner`, `JointHolder`, `Design`/`DesignZone`/
  `DesignLine`/`DesignComponent`, `ProductRate`, `SupplierScanTemplate`.
- Identity/account-level, not business-level: `User`, `UserSession`,
  `Business`, `BusinessMembership`, `BusinessInvitation`.
- Cross-cutting infrastructure: `AuditLog` (nullable `business_id` —
  some actions, like a business being registered at all, have no
  business to attach to yet), `IdempotencyRecord` (deliberately global
  — its keys are client-generated UUIDs, so there's no cross-tenant
  path through it to begin with).

## 3. How a request resolves "which business"

`get_active_business` (`app/services/tenancy.py`) is the one function
every tenant-aware endpoint depends on:

1. The frontend's Business Switcher sends `X-Business-Id` on every
   request (`frontend/src/api/client.ts`). A request that can't carry a
   custom header at all — a file upload via plain `fetch`, a print/PDF
   link opened with `window.open` — appends `?business_id=` to the URL
   instead (`api.printUrl(...)`); both are read the same way.
2. Whichever value arrives, it's checked against the signed-in user's
   own active `BusinessMembership` rows — **never trusted on its own**.
   Sending another business's id gets a 403, not that business's data.
3. No header/param at all (an older client) falls back to the user's
   own first active membership — correct for any install that has only
   ever had the one business.
4. The resolved `Business`, the caller's `role` in it, and the full
   `BusinessMembership` row are stashed on `request.state` so
   `require_permission` (see `USER_ROLES_AND_PERMISSIONS.md`) doesn't
   need a second query.

Every `/{business_id}/...`-shaped endpoint additionally calls
`require_matching_business(business_id, business)`
(`app/services/permissions.py`) so a URL's own path parameter can never
disagree with the header-resolved business either.

## 4. Registering a new business, and adding staff to it

`POST /api/businesses` (self-service, any signed-in account) creates a
business and its creator's own `owner` membership in one transaction —
never a half-created business with no owner. `POST /api/join` redeems
an invite code (see `USER_ROLES_AND_PERMISSIONS.md`) to add membership
to an *existing* business; nothing in this app lets "adding staff"
accidentally create a second business instead of a membership in the
one that's active.

A brand-new business always starts with an empty transactional
workspace: no farmers, no quotations, no stock carried over from any
other business, because every query a new business's owner can run is
itself filtered by that business's own (nonexistent yet) rows. The
counters that matter (quotation/invoice/delivery-challan numbering,
`app/services/numbering.py`) are themselves per-business, so a new
business's documents start fresh instead of continuing another
business's sequence.

## 5. Upgrading an existing (pre-multi-business) install

`backfill_default_business` (`app/services/tenancy.py`) runs once, at
startup, only when zero `Business` rows exist yet. It creates one
business from whatever `Settings` the install already had (shop name,
mobile, address, GSTIN), gives every existing `User` a membership in it
at their existing role, and back-fills every tenant-scoped table's
`business_id` to that one business. Nothing is deleted or reset; an
install mid-upgrade keeps working on its own data throughout, which is
why every `business_id` column is nullable at the schema level even
though the application layer never actually leaves one null after this
runs.

## 6. Offline and sync

The frontend's write-outbox (`frontend/src/lib/offlineOutbox.ts`)
and local read cache (`frontend/src/lib/readCache.ts`) are each
business-partitioned on their own terms — see `OFFLINE_SYNC_GUIDE.md`
for the full mechanics and the real bug (an unpartitioned outbox) that
made this necessary.

## 7. What this document is not

It is not a schema reference (see `DATABASE_SCHEMA.md`) and not a
permissions reference (see `USER_ROLES_AND_PERMISSIONS.md`) — it only
covers the one cross-cutting concern, business isolation itself, that
both of those build on.
