# Multiple Saved Drip Designs Per Land — Architecture Proposal (Future Work)

**Status: PROPOSAL ONLY — not implemented in v1.1.0, not to be implemented
without approval.** Per the deferred-feature instruction, this document
inspects the current design-to-land relationship and proposes a safe
architecture; it does not change any working code or schema in this
release.

## 1. Current relationship (inspected from the actual models, not assumed)

```
Farmer (farmers)
  └─ LandParcel (land_parcels)
        └─ SchemeFile (scheme_files)   -- land_parcel_id: nullable FK, no uniqueness
              │   (farmer_id FK also carried directly on SchemeFile)
              ├─ Design (designs)      -- scheme_file_id FK, relationship uselist=False
              │     ├─ DesignZone (design_zones)
              │     ├─ DesignLine (design_lines)
              │     └─ DesignComponent (design_components)
              └─ BoqItem (boq_items)   -- scheme_file_id FK
Quotation / Invoice (billing.py)  -- scheme_file_id FK (nullable), NOT linked to Design directly
```

Key facts confirmed from `backend/app/models/scheme_files.py` and
`backend/app/models/design.py`:
- `SchemeFile.design` is declared `relationship(..., uselist=False)` —
  **today, one scheme file has exactly one Design**, enforced at the ORM
  level (not by a DB unique constraint, but treated as 1:1 everywhere in
  the app).
- A `LandParcel` can already have more than one `SchemeFile` (no
  uniqueness on `land_parcel_id`) — e.g. a farmer refiling in a later
  scheme year. Each of those scheme files gets its own, single Design.
- Quotations and Invoices link to `scheme_file_id`, not to a specific
  Design — so there is currently no way to say "this quotation was built
  from design revision 3" even in principle, because there has only ever
  been one Design per scheme file to begin with.

**The real gap this feature targets**: within a single scheme file (one
filing, one subsidy claim, one land), an operator may want to try several
design iterations (different submain layout, different lateral routing) and
keep more than one — not create a whole new scheme file (which would
incorrectly imply a separate filing/subsidy claim) just to try a second
layout.

## 2. Proposed database relationship changes

1. **Remove `uselist=False`** on `SchemeFile.design`; rename the
   relationship `design` → `designs` (plural) returning a list, ordered by
   `version_no`.
2. **Add to `Design`:**
   - `version_no: int` (1, 2, 3... per scheme file, assigned at creation,
     never reused/renumbered).
   - `state: str` — `"draft" | "approved" | "archived"`, default `"draft"`.
   - `created_by_user_id: int | None` (audit — who created this revision).
   - A **partial unique constraint** (or application-enforced invariant,
     since this is SQLite-first with Postgres in production and partial
     indexes behave slightly differently across the two — needs the real
     DB-support check before committing to a DB-level constraint vs.
     app-level enforcement) ensuring **at most one `approved` Design per
     `scheme_file_id` at a time** — promoting a new design to `approved`
     demotes the previous approved one to `archived` in the same
     transaction, never leaves two simultaneously approved.
3. **Add `design_id: int | None` (nullable FK to `designs.id`) on
   `Quotation` and `Invoice`** (`backend/app/models/billing.py`), alongside
   the existing `scheme_file_id`. Nullable so existing rows (created before
   this feature) remain valid with no backfill required beyond resolving
   old rows to "whichever Design existed for that scheme file" (§3).
4. **Correction on re-inspection: `BoqItem.design_id` already exists**
   (`backend/app/models/catalog.py` line 61, nullable FK to `designs.id`) —
   this part of the proposal is already built, not a gap. It is currently
   unused by any multi-revision logic (there is only ever one Design to
   point at today), so no schema change is needed here, only wiring it up
   once Design is no longer 1:1.
5. Printed-paper generation (Annexure 6, per the comment already in
   `Design.estimated_plants`/`estimated_drippers`) should read from the
   specific Design revision a quotation/invoice points to via its new
   `design_id`, falling back to the scheme file's single approved design
   when `design_id` is null (old rows).

## 3. Existing data migration

Using this project's existing light-migration mechanism (no Alembic — see
`backend/app/db.py::run_light_migrations`, which only adds columns with
`ALTER TABLE`, never renames/restructures):

1. `run_light_migrations` already handles adding the new nullable columns
   (`version_no`, `state`, `created_by_user_id` on `designs`; `design_id`
   on `quotations`/`invoices`/`boq_items`) automatically on next startup —
   same mechanism used for this session's `users.is_superadmin` addition.
2. **One-time backfill (needs an explicit script, since
   `run_light_migrations` only backfills plain scalar defaults, not
   relationship-derived values):** for every existing `Design` row, set
   `version_no = 1` and `state = "approved"` (every design that already
   exists today is, by definition, the only/current one for its scheme
   file — preserving current behavior exactly). For every existing
   `Quotation`/`Invoice`/`BoqItem` row, set `design_id` to that scheme
   file's single existing Design id (resolved via `scheme_file_id`).
3. **No existing row is deleted, renamed, or re-keyed.** This is purely
   additive — a scheme file with one Design today continues to behave
   identically (its one design is simply `version_no=1, state=approved`
   going forward) until an operator explicitly creates a second revision.

## 4. Design versioning, states, and historical preservation

- **Draft**: a design being actively edited; multiple drafts may coexist
  per scheme file (an operator trying out alternative layouts side by
  side).
- **Approved**: the one design currently considered final for BOQ/
  quotation/printed-paper purposes; at most one per scheme file (§2.2).
- **Archived**: a formerly-approved design, kept forever once superseded —
  **never deleted**, satisfying "preserve historical transactions and
  references" directly. Any quotation/invoice/BOQ that already points to an
  archived design's `design_id` continues to resolve correctly and print
  exactly what it printed at the time, which is the entire point of adding
  `design_id` to those tables instead of only ever following "the scheme
  file's current design."
- Promoting a draft to approved is the only state transition that affects
  another row (demotes the previous approved → archived); draft → archived
  (abandoning a draft without ever approving it) is a direct transition
  with no side effects.

## 5. BOQ version association and quotation linkage

- A BOQ generation action becomes "generate BOQ for design revision N,"
  writing `design_id = N` on the resulting `BoqItem` rows, not just
  `scheme_file_id`.
- Creating a quotation from a scheme file requires picking which design
  revision it is based on (defaulting to the current `approved` one, with
  an explicit override only if the operator deliberately wants to quote
  against a draft — flagged clearly in the UI since quoting against an
  unapproved draft is unusual and should not happen by accident).
- Once a quotation references a specific `design_id`, converting it to an
  invoice carries the same `design_id` forward (mirroring how
  `scheme_file_id` already flows quotation → invoice today).

## 6. Tenant isolation

No new cross-tenant surface is introduced: `Design` is already only
reachable through `SchemeFile`, which is `TenantBase`-scoped (confirmed by
the existing permission-checking pattern in this codebase, same as every
other tenant-scoped entity). The new `design_id` FKs on `Quotation`/
`Invoice`/`BoqItem` point at a `Design` that is transitively reachable only
through the same `SchemeFile` those rows already belong to — no new
business-scoping check is needed beyond what already exists, but this
should be covered by a regression test anyway (§7) rather than assumed from
reading the code alone.

## 7. Regression tests to add before this ships

1. Existing single-design scheme files continue to generate BOQ/quotation/
   invoice/printed-papers identically after the migration (golden-output
   comparison against pre-migration behavior).
2. Creating a second draft design on a scheme file that already has an
   approved one does not alter the approved design or anything already
   printed/quoted against it.
3. Approving a new draft correctly archives the previously approved design
   in the same transaction (no window where two are simultaneously
   approved, no window where zero are approved).
4. A quotation created against an archived design still resolves and
   prints the archived design's own zones/lines, not the currently-approved
   one — proving historical preservation actually works, not just that the
   column exists.
5. Cross-tenant isolation: a user from Business B cannot reach Business A's
   design revisions via any new `design_id`-based endpoint, mirroring the
   existing tenant-isolation test pattern used elsewhere in this suite.
6. Deleting/archiving a draft design that was never approved does not cascade
   into deleting any BOQ/quotation/invoice (since those should only ever
   point at approved-at-the-time designs in real usage; a test should still
   confirm the FK is nullable/protected rather than cascading destructively).

## 8. Recommendation

Do not implement in v1.1.0. This is a moderate schema change (new columns,
one relationship cardinality change, a new state-machine invariant) that
deserves its own development phase with the regression tests in §7 written
and passing before any production deploy — consistent with the current
release freeze.
