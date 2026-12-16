# Land Parcel Auto-Fetch & Partial Selection — Database Design & Implementation Plan

**Status: DESIGN ONLY — no schema change, no migration, no production
code.** Answers deliverables 5 and 6. This is a new development phase,
separate from v1.1.0; nothing here touches the frozen release. Production
implementation requires your explicit approval after review, per your
instruction.

## 1. What already exists (reuse, don't duplicate)

Re-inspecting the real schema (`backend/app/models/farmers.py`) found more
already in place than expected:

| Field | Already covers |
|---|---|
| `LandParcel.district_id/taluka_id/village_id` | District/taluka/village selection (Module 1 steps 1–4, state is implicitly "Maharashtra" everywhere already) |
| `LandParcel.survey_gat_no` | Gat/Survey number (Module 1 step 5) |
| `LandParcel.subdivision` | Hissa/subdivision number (Module 1 step 6) |
| `LandParcel.area_712_ha` | The **recorded** parcel area — exactly Module 2's "recorded parcel area," already modeled separately from map-derived area |
| `LandParcel.area_map_ha` | A **map/GIS-derived** area — already distinguished from the recorded figure, which is exactly the recorded-vs-computed distinction Module 2 and the demo report both call for |
| `LandParcel.seven_twelve_pdf_data/_path/_content_type` | An uploaded 7/12 document stored as DB bytes (not on disk — survives the cloud deployment's ephemeral filesystem) — already Module 2's "upload an official georeferenced map/document" fallback, for the 7/12 record itself |
| `LandParcelCorner` (lat/lon, `sequence`, `corner` label) | The original parcel's boundary polygon storage |
| `Farmer.land_parcels` (one-to-many) | "A farmer may own or cultivate multiple parcels" (Module 6) — already true today |

**What's genuinely missing**: provenance/verification metadata for the
*boundary* (as opposed to the 7/12 document), a provider abstraction, and
any notion of a **partial design-selection polygon** distinct from the
original parcel boundary — today `LandParcelCorner` only stores one
polygon per `LandParcel`, with no sub-selection concept at all.

## 2. Proposed additions (additive only)

### 2a. `LandParcel` — new nullable fields

```
boundary_source: str | None       # "official_cadastral" | "digitised_cadastral_map" |
                                   # "imported_document" | "gps_survey" | "manual_satellite" | "synthetic_demo"
boundary_verification_status: str | None   # "verified_official" | "unverified_import" | "unverified_demo_data" | ...
boundary_retrieved_at: datetime | None
boundary_provider_name: str | None  # which provider (see 2c) supplied this boundary, if any
```

Never defaults to `"official_cadastral"`/`"verified_official"` — every
write must set this explicitly from the actual source used, never assumed.
This directly satisfies Module 9's "never represent a manual or
GPS-derived boundary as an officially measured government boundary."

### 2b. New `DesignSelectionPolygon` (the real new entity)

```
__tablename__ = "design_selection_polygons"

land_parcel_id: FK -> land_parcels.id
name: str                          # e.g. "Design A", farmer-facing label
selected_area_ha: float            # computed from geometry at save time, never typed directly
status: str = "draft"              # draft | approved | archived (mirrors the
                                    # versioning pattern already proposed in
                                    # MULTIPLE_DESIGNS_PER_LAND_PROPOSAL.md)
created_by_user_id: FK -> users.id
created_at / updated_at            # TimestampedBase, as everywhere else

corners: relationship -> DesignSelectionPolygonCorner (ordered by sequence)
```

```
__tablename__ = "design_selection_polygon_corners"

design_selection_polygon_id: FK
sequence: int
x_m / y_m: float    # stored in the SAME projected metric frame as the
                     # parent LandParcel's own corners, so containment/
                     # overlap checks never need to re-derive the UTM zone
```

A `LandParcel` can have **zero or more** `DesignSelectionPolygon` rows
(Module 5's "multiple partial areas"). `Design` (the existing drip-design
model) gains a nullable `design_selection_polygon_id` FK — when null, a
design covers the full parcel (today's existing behavior, unchanged);
when set, Module 7 of the automatic-drip-design-engine work must use
*that* polygon's geometry, never the full parcel's, satisfying "never
calculate lateral quantities or BOQ using the full parcel when only part
of it is selected."

### 2c. Provider abstraction (code, not schema)

Exactly as demonstrated in `land_parcel_phase/demo_land_parcel_poc.py`:
an abstract `LandParcelProvider.fetch(...)` with one real implementation
today (`SyntheticDemoProvider`) and room for a future, named, authorised
provider once one is actually contracted (per
`LAND_PARCEL_FEASIBILITY_AND_API_REPORT.md`). This needs no schema of its
own — it only ever produces the fields that land in `LandParcel`/
`LandParcelCorner` above, tagged with the real `boundary_source` it used.

## 3. Validation rules (enforced in application code, at write time)

- A `DesignSelectionPolygon`'s geometry must satisfy
  `original_polygon.contains(selection_polygon)` (Shapely) — reject
  otherwise, exactly as demonstrated.
- `selection_polygon.is_valid` and not `is_empty` — reject self-
  intersecting or degenerate input.
- For multiple selections on the same parcel: pairwise
  `a.intersection(b).area == 0` (within a small floating-point tolerance,
  not exactly `0.0`) unless the business explicitly allows overlap (brief
  says "unless explicitly allowed" — recommend a feature flag per parcel,
  defaulting to disallowed).
- `selected_area_ha` is **always** computed via `polygon.area / 10_000`
  at save time, in the same projected frame — never accepted as a typed
  request field that could disagree with the actual submitted geometry.
- Remaining area is likewise always computed
  (`original.difference(union_of_selections).area`), never stored as a
  simple subtraction of possibly-stale numbers — recompute on every read
  or cache with an explicit invalidation on any selection change.

## 4. Tenant isolation

No new cross-tenant surface: `DesignSelectionPolygon` is only reachable
through `LandParcel`, which is already `TenantBase`-scoped exactly like
every other tenant-scoped entity in this codebase. Needs the same
regression-test treatment as any other tenant-scoped addition (a Business
B user cannot reach Business A's selection polygons) — not assumed from
reading the code alone.

## 5. Implementation plan (phased, once approved)

1. **Schema**: add the fields/tables in §2a/§2b via the existing light-
   migration mechanism (`run_light_migrations` — additive `ALTER
   TABLE`/`CREATE TABLE` only, same mechanism used for every other addition
   this project has made; no Alembic, no destructive change).
2. **Provider abstraction + `SyntheticDemoProvider`**: promote the demo
   file's classes into `backend/app/services/land_parcel_providers.py`,
   with a thin router (`POST /api/land-parcels/fetch`) that calls the
   configured provider and writes the result into `LandParcel`/
   `LandParcelCorner` with correct provenance fields — still synthetic
   only until a real provider is approved and added.
3. **Fallback intake paths** (Module 2's required fallbacks): KML/GeoJSON
   import and manual satellite-boundary drawing are genuinely new UI work;
   GPS walking survey and "upload a georeferenced map/file" partially
   overlap with the existing `seven_twelve_pdf_data` upload pattern and
   the existing manual corner-entry UI — extend rather than duplicate.
4. **Selection UI**: a map-based "draw/adjust a polygon inside the locked
   original boundary" tool, with live area/remaining-area display calling
   the same validation as §3 — this is the single largest net-new UI piece
   of this phase.
5. **Wire into Drip Design Studio**: `Design.design_selection_polygon_id`
   (nullable FK, §2b) — when set, every geometry-consuming calculation in
   the automatic-drip-design-engine work
   (`AUTOMATIC_DRIP_DESIGN_ENGINE_SPEC.md`) must read from the selection
   polygon, not the parent parcel. This phase and that one should land
   together or in a coordinated order, since this phase's whole purpose is
   feeding that engine the *right* polygon.
6. **Drawing outputs** (Module 8): extend the existing
   `render_annexure_6`/`_field_layout_diagram` (already proven able to draw
   a locked original boundary with GPS corners, per this session's earlier
   work) to optionally also draw a selection polygon overlay and a
   combined "original + selected" PDF — again extending proven code, not
   replacing it.

## 6. Test cases

1. Synthetic fetch round-trip: provider → `LandParcel`/`LandParcelCorner`
   with correct `boundary_source="synthetic_demo"` and
   `boundary_verification_status="unverified_demo_data"` persisted — never
   silently upgraded to "official."
2. Selection contained in original → accepted; selection partially outside
   original → rejected with a clear error, never silently clipped.
3. Self-intersecting selection polygon → rejected.
4. Two selections with deliberate overlap → rejected by default; accepted
   only when the business's overlap-allowed flag is explicitly set.
5. `selected_area_ha` always matches `Polygon.area/10_000` of the actually
   stored geometry — a test that mutates geometry without going through
   the write path (simulating drift) and confirms a read recomputes rather
   than trusting a stale stored scalar.
6. Remaining area recomputation after adding a second selection (0.50 ha +
   0.31 ha → 0.19 ha remaining, matching the demo).
7. Tenant isolation: Business B cannot read or write Business A's
   `DesignSelectionPolygon` rows via any route.
8. A `Design` with `design_selection_polygon_id` set only generates
   laterals/BOQ within that polygon's bounds, never the full parcel's —
   this test depends on the automatic-drip-design-engine phase landing
   first or alongside.
9. Drawing output: the combined "original + selected" PDF shows the locked
   original boundary unchanged regardless of which selection is active
   (the "original-boundary lock," Module 3) — a selection edit must never
   be able to alter the stored original corners.

## 7. Explicit non-actions in this document

No migration was run. No schema was changed. No route was added to the
live app. No government API was contacted or claimed. No real parcel
coordinates were invented for any actual gat/survey number — the only
geometry used anywhere in this phase's demonstration is clearly-labeled
synthetic data. Production implementation awaits your approval.
