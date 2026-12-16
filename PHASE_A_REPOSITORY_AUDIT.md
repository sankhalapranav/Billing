# Phase A — Repository Audit: Drip Design & Land Parcel Features

**Branch**: `claude/keen-pasteur-603k79` **HEAD at audit start**: `b5d08cc`
**Working tree**: clean. This audit reads real code, not documentation —
every row below is traced to a specific file/function, and several rows
correct claims made by this session's own earlier documents.

## Headline correction to this session's own prior work

`AUTOMATIC_DRIP_DESIGN_ENGINE_SPEC.md` (written earlier this session)
incorrectly treated automatic lateral/submain generation as entirely
greenfield future work. **It already exists, is wired end-to-end, and is
real** — `backend/app/services/design_engine.py::generate_design()` clips
candidate lateral lines to the actual field polygon via
`shapely.Polygon.intersection()` (the exact technique that spec document
proposed as new), auto-detects orientation via the minimum-rotated-
rectangle, splits over-length segments, and generates submains the same
way. `POST /api/designs/{id}/generate` persists every lateral/submain as
a real `DesignLine` row, and `GET /api/designs/{id}/print` renders **every
one of them** (not a representative sample) as a real technical SVG
drawing. This was missed earlier because that spec's research focused on
`papers.py::render_annexure_6` (a different, deliberately simplified
*statutory certificate* renderer) and `design.py` (models only), without
reading `design_engine.py`/`designs.py` directly. Correcting this now
rather than quietly letting it stand.

## Feature audit table

| Feature | Implemented | Partial | Missing | Evidence |
|---|---|---|---|---|
| Polygon-clipped lateral generation (irregular fields, not just rectangles) | ✅ | | | `design_engine.py::generate_design()` / `_clip_lines_to_polygon` |
| Auto orientation (minimum-rotated-rectangle long axis) | ✅ | | | `design_engine.py::_auto_orientation_angle` |
| Submain generation (N parallel bands, clipped to boundary) | ✅ | | | `design_engine.py` lines 137–150 |
| Mainline auto-routing | | | ✅ | **No code anywhere** — confirmed by grep across backend and frontend. `DESIGN_ENGINE.md` §4 describes "shortest routed path... simple L-shaped run in v1" as if built; it is not. Documentation bug. |
| Zones (`DesignZone`) populated from generation | | | ✅ | The model exists (`models/design.py`) but **`DesignZone(` is never instantiated anywhere in `app/`** (grep-confirmed) — fully dead/unused table. `DESIGN_ENGINE.md` §5 describes zone population as if built. |
| Valves/filters/flush points placed automatically from topology | | | ✅ | Only manual placement exists: `DesignPanel.tsx`'s `COMPONENT_TYPES` toolbar (valve/filter/grommet/takeoff only — no mainline, no zone, no water-source component type) |
| Tees/elbows/reducers/couplers from real network topology | | | ✅ | `boq_engine.py::suggest_boq_lines` reuses `takeoff_count` as a stand-in for Grommet/End-Cap/Joiner counts — not derived from any branch-point/direction-change/diameter-transition analysis, because no network topology model exists at all |
| BOQ advisory suggestion from design totals | ✅ (simplified) | | | `boq_engine.py` — correctly labeled "advisory," editable afterward |
| Technical drawing of complete, real design geometry | ✅ | | | `designs.py::print_design` — SVG built from every real `DesignLine` row |
| Government-style Annexure-6 certificate | ✅ | | | `papers.py::render_annexure_6`/`_field_layout_diagram` — a deliberately simplified, representative diagram for the statutory certificate; not the same renderer as the technical drawing above, and never claimed to be |
| Recalculate on parameter change | ✅ (full regenerate) | | | `POST /designs/{id}/recalculate` → same `generate()` — note: this fully replaces all `DesignLine` rows; manually placed `DesignComponent` rows (valves etc.) survive because they're a separate table, but `DESIGN_ENGINE.md` §7's claim of preserving "individually-edited line endpoints" has nothing to preserve, since there is no line-editing UI at all |
| Hydraulic validation (flow/pressure/friction loss/pump sizing) | | | ✅ | No formulas anywhere — correctly absent, consistent with the engineering-approval gate already established in `HYDRAULIC_ENGINEERING_REQUIREMENTS.md` |
| Land parcel: district/taluka/village/gat/hissa | ✅ | | | `LandParcel` model |
| Recorded (7/12) vs. map-derived area, tracked separately | ✅ | | | `area_712_ha` vs `area_map_ha`, `land_parcels.py::set_corners`/`get_geometry` |
| Boundary source / verification-status provenance | | | ✅ | No such fields exist on `LandParcel` — every boundary looks identical regardless of how it was captured |
| Original-boundary lock (protect against accidental edits) | | | ✅ | `set_corners` always overwrites unconditionally; no lock flag |
| Audit history of boundary changes | | | ✅ | No `AuditLog` write anywhere in `land_parcels.py` |
| Multiple land parcels per farmer | ✅ | | | `Farmer.land_parcels` relationship, already unrestricted |
| GPS walking survey capture | | | ✅ | No `navigator.geolocation`/Capacitor Geolocation usage anywhere in the frontend |
| Satellite map polygon drawing | ✅ | capped at exactly 4 corners; no add/move/delete-vertex for an arbitrary polygon, no redo (undo exists) | | `FieldMap.tsx` — `nextCornerIndex = corners.length < 4 ? corners.length : -1` |
| GeoJSON / KML file import | | | ✅ | Nothing found |
| Official government parcel auto-fetch | | | ✅ correctly not attempted | `survey_lookup.py` explicitly refuses the `"mahabhumi"` (official) provider with a clear "not supported yet" error rather than guessing |
| Third-party provider lookup (LegiScore) | ✅ coded | ⚠️ never exercised against a live response (network-blocked in every build environment to date, per its own docstring) | | `survey_lookup.py` |
| Partial land selection (`DesignSelectionPolygon`) | | | ✅ (design only) | `LAND_PARCEL_DATABASE_AND_IMPLEMENTATION_PLAN.md` — no code yet |
| Design revisioning (multiple designs per parcel) | | | ✅ (design only) | `MULTIPLE_DESIGNS_PER_LAND_PROPOSAL.md` — `Design` today is still 1:1 with `SchemeFile` |
| Crop row/plant spacing, lateral diameter business rule | ✅ | ⚠️ dripper spacing and emitter discharge (LPH) are not separately modeled fields | | `SchemeFile.row_spacing_m/plant_spacing_m`; `backend/app/services/lateral_rule.py` (12mm/16mm-by-area rule, backend-driven, mirrored in `frontend/src/lib/lateralRule.ts` for instant UI feedback — not a hidden frontend-only assumption) |
| Multiple crop blocks, different spacing, per parcel | | | ✅ | `SchemeFile` carries exactly one spacing pair; no `CropBlock` entity |
| Water source position + type | ✅ | ⚠️ pump HP/rated discharge/head, filter type, fertigation config are not captured anywhere | | `Design.water_source_type/x_m/y_m` |
| Dual PDF outputs as a matched pair (satellite survey + technical layout) | ⚠️ | two independent, non-integrated renderers exist (`render_annexure_6` and `print_design`) but were never designed as a matched "original + selected area" pair | ✅ combined output | — |
| Tenant isolation | ✅ | | | Consistent `TenantBase`/transitive-ownership pattern everywhere audited |
| Migration mechanism | ✅ (light, additive `ALTER TABLE`, no Alembic) | | | `db.py::run_light_migrations` — **`ARCHITECTURE.md` incorrectly states "Alembic migrations"; this is a real documentation bug, not just stale wording, since it would mislead anyone planning a schema change** |

## Other findings (bugs, risks, missing tests)

1. **Documentation bug**: `ARCHITECTURE.md`'s stack section claims Alembic
   migrations exist. They don't — confirmed in this session's own earlier
   release-closure work and reconfirmed here. Will fix as part of this
   pass (trivial, no behavior change).
2. **Documentation overstates test coverage**: `DESIGN_ENGINE.md` describes
   irregular-polygon clipping as the engine's key differentiating property
   ("remaining correct for irregular shapes too"), but no test exercises a
   non-rectangular polygon, and no test asserts `total_lateral_length_m`
   (the real clipped-geometry sum) at all — only `test_reference_numbers.py`
   checks `suggested_lateral_length_m` (the simple `Area/row_spacing`
   estimate) and the plant/dripper counts, for a rectangular field. This is
   a genuine coverage gap on the one property that actually matters for
   irregular fields. Will add a real test for this as part of this pass.
3. **Dead model**: `DesignZone` is defined but never populated by any code
   path. Either populate it (future work, tied to the mainline/topology
   gap above) or remove it — leaving an unused table silently drifting is
   worse than picking one. Not removing it in this pass (out of scope,
   and removing a model is riskier than leaving it inert); flagging for a
   decision.
4. **Provider architecture duplication risk**: this session's own
   `LAND_PARCEL_DATABASE_AND_IMPLEMENTATION_PLAN.md` proposed a *new*
   `LandParcelProvider` abstraction, without having found `survey_lookup.py`
   first — which already implements the same provider-selection concept
   (a `provider` string + API key under Settings, one real provider
   LegiScore, one explicitly-refused placeholder MahaBhumi). **Correction**:
   any real government/third-party boundary-fetch work should extend
   `survey_lookup.py`'s existing pattern, not build a second, parallel one.
5. **No security issue found** in the tenant-isolation pattern across the
   files audited (land_parcels.py, designs.py) — every parcel/design access
   is checked transitively through `business_id`, consistently.
6. **`FieldMap.tsx`'s 4-corner cap** is a reasonable, deliberate
   simplification for the common rectangular case (matches the reference
   app's own flow per its code comments), not a bug — but it is the actual
   blocker for "irregular field" support from the UI side: the backend
   engine already accepts an arbitrary polygon (`generate_design` takes
   `points_m: list[tuple[float, float]]` of any length ≥ 3), the UI simply
   never lets an operator mark a 5th+ corner.

## What this changes about the remaining work

The real gap is narrower than the master task assumed:
- **Already solid, reusable as-is**: lateral/submain generation, the
  technical drawing renderer, the advisory BOQ engine, tenant isolation,
  the Shapely/pyproj geometry stack, the manual component toolbar.
- **Genuinely missing, worth building now**: land-boundary provenance +
  lock + audit trail, `DesignSelectionPolygon` (partial-area selection),
  wiring that selection into `generate()` so it drives laterals from the
  selected area rather than the full parcel, an arbitrary-polygon upgrade
  to `FieldMap.tsx`, and real test coverage for irregular-polygon clipping.
- **Genuinely missing, large, and gated/deferred on purpose**: mainline
  auto-routing, zone/valve/fitting generation from real network topology,
  all hydraulics (behind the engineering-review gate), GPS walking survey,
  GeoJSON/KML import, dual matched PDF outputs, design versioning, and the
  full multi-step wizard UI. These remain real, substantial, separate
  pieces of work — not something this pass claims to finish.
