# Automatic Drip Design, Pipe Routing & BOQ Calculation Engine — Technical Design

**Status: DESIGN ONLY — no code, schema, or formula has been implemented.**
Per your decision, the v1.1.0 release freeze stays in place; this document
is for your and an engineer's review, to be scheduled as its own future
development phase. It supersedes/extends `HYDRAULIC_ENGINEERING_REQUIREMENTS.md`
and `MULTIPLE_DESIGNS_PER_LAND_PROPOSAL.md` with concrete algorithms and
real file/line references, rather than replacing their conclusions (both
remain correct: no implementation without engineering sign-off, and design
versioning is a prerequisite for "always refer to the same saved design
revision").

## 0. What the uploaded reference actually is — and a major finding

"Dipak Shenadu Pawar Graph.pdf" is a **परिशिष्ट-६ संकल्प आराखडा व प्रमाणपत्र**
("Annexure-6 Design Layout and Certificate") — the statutory survey
drawing + technical-representative certificate for a POCRA/PMKSY drip
subsidy filing. Read fields: beneficiary Dipak Shenadu Pawar, village
Pimpalkhed, taluka Jamner, gat no. 40, area 1.22 ha, scale 1cm=10m, all
four corners' GPS coordinates, side dimensions (120 m / 101 m), a legend
(विहीर/फिल्टर/मेन लाईन/सबमेन/लॅटरल/ड्रिपर संख्या/कंट्रोल व्हॉल्व/फ्लश व्हॉल्व/
दोन ओळीतील अंतर/दोन झाडातील अंतर/एकूण झाड संख्या), and a signed certificate
block (Paragon Irrigation Pvt. Ltd., Sales Officer).

**This is already built.** `backend/app/services/papers.py::render_annexure_6`
(line 308) and its diagram helper `_field_layout_diagram` (line ~218)
already generate an SVG+HTML paper with the *same* header wording, the
*same* 11-row legend in the *same* order, the *same* certificate paragraph
(near word-for-word), the *same* scale/area line, and the *same* signature
block — built from real survey geometry via `backend/app/services/geometry.py`
(Shapely + pyproj: `project_corners`, `field_area_ha`, `side_lengths_m`,
already projecting GPS corners into a proper local UTM metric frame, not an
approximation).

**What is not yet real:** the diagram's own comment (papers.py line 229)
says it draws a "representative (not exhaustive)" schematic — a fixed
number of tick marks per submain, not actual per-row-generated laterals.
`Design.estimated_drippers`/`estimated_plants` (shown in the legend) are
free-standing manually-entered estimates, not derived from real row/emitter
geometry. No valve/fitting quantity on the diagram or in the BOQ is
currently computed from real network topology — they're placed manually on
the existing `DesignCanvas` (frontend, task "Interactive drip/pipe layout
canvas", already shipped) or entered as BOQ line items directly.

**This reframes the whole engine**: Modules 1–7 below are about producing
*correct, real* `DesignLine`/`DesignZone`/`DesignComponent`/`BoqItem` rows
from actual land/crop/hydraulic inputs. Module 8 is about extending the
*already-correct* renderer to draw all of them exhaustively, not inventing
a new drawing style.

## 1. Current state inventory (concrete, file:line-grounded)

| Capability | Exists today? | Where |
|---|---|---|
| Land polygon (GPS corners) | Yes | `LandParcelCorner` (`backend/app/models/farmers.py`) |
| Metric projection, area, side lengths | Yes, real (Shapely+pyproj) | `backend/app/services/geometry.py` |
| Crop row spacing / plant spacing | Yes, one value per scheme file | `SchemeFile.row_spacing_m` / `.plant_spacing_m` |
| Multiple crop blocks with different spacing | **No** | Needs a new `CropBlock` entity (only if more than one block per land is actually needed — see §6) |
| Water source position/type | Yes | `Design.water_source_type/x_m/y_m` |
| Pump HP, discharge, operating pressure | **No** | Needs new fields (on `Design` or a small `Pump` entity) |
| Elevation/slope | **No** | Needs new input — source TBD, see §6 |
| Obstacles (roads/buildings/trees) | **No** | Needs a new `Obstacle` entity (optional for v1 of this engine) |
| Filtration configuration | **No** structured field | `Design` needs a `filtration_type` field |
| Mainline/submain/lateral geometry storage | Yes | `DesignLine` (`backend/app/models/design.py`) — `line_type`, `geometry_json`, `length_m`, `size_spec`, `zone_id` |
| Zone-wise lateral count/length/flow | Yes | `DesignZone` — `lateral_count`, `lateral_length_m`, `flow_lph` |
| Valves/filters/fittings storage | Yes, free-text spec | `DesignComponent` — `component_type`, `x_m/y_m`, `spec`, `qty` |
| BOQ storage, already linked to a design revision | Yes | `BoqItem` (`backend/app/models/catalog.py` line 57) — **already has `design_id`**, not just `scheme_file_id` |
| Manufacturer/pipe/emitter catalog | Partial | `Product`/`ProductCategory` (catalog.py) — has `size_spec` (free text), `unit`, rates; no structured discharge/diameter/max-length fields yet |
| Manual design editing UI | Yes | Frontend `DesignCanvas` + component toolbar (already shipped) |
| Audit trail pattern | Yes, used elsewhere | `AuditLog` model (used for manufacturer-request actions this session) |
| Automatic row generation from polygon + spacing | **No** | The actual new work — §3, Module 2 |
| Network-aware flow/pressure/BOQ calculation | **No** | The actual new work — §3, Modules 3–7 |

Nothing in this engine needs a parallel data model — it needs new fields on
existing tables and new *generation logic* that writes into the same
`DesignLine`/`DesignZone`/`DesignComponent`/`BoqItem` tables the existing
paper/BOQ renderers already read from.

## 2. Proposed data model additions (additive only, no renames/removals)

- `Design`: add `filtration_type` (`screen|sand|sand_screen|disc|custom`),
  `pump_hp`, `pump_rated_flow_lph`, `pump_rated_head_m`, `flush_method`.
- `DesignLine`: split free-text `size_spec` into `material` (PVC/HDPE/…) +
  `nominal_diameter_mm` (numeric, calculation-usable) — keep `size_spec` as
  a derived display string for backward compatibility with anything still
  reading it.
- `DesignZone`: add `required_pressure_m` (computed, nullable until Module 7
  runs).
- `DesignComponent`: extend `component_type` vocabulary (`air_release_valve`,
  `flush_valve`, `end_cap`, `tee`, `elbow`, `reducer`, `coupler`,
  `lateral_connector`, …); same `size_spec` → `material`+`nominal_diameter_mm`
  split as `DesignLine`.
- New `HydraulicCalculationResult` (one per design revision): emitter/
  lateral/submain/mainline flow, velocity, friction loss, elevation
  pressure, inlet/outlet pressure, pump requirement, plus
  `status: "complete"|"incomplete"` and a list of missing-input reasons.
  This is the object that gates "hydraulically approved" — never true
  merely because pipe quantities were calculated, per your explicit rule.
- `Product` (catalog.py): add `discharge_lph`, `max_lateral_length_m`,
  `nominal_diameter_mm`, `material`, `standard_length_m` where applicable —
  reuses the catalog this app already manages for BOQ/purchase pricing
  instead of a parallel emitter/pipe spec table.
- Optional, only if elevation input is approved (§6): `elevation_m` on
  `LandParcelCorner`, or a separate `LandElevationPoint`.
- `CropBlock`, `Obstacle`: only if multiple blocks/obstacle-avoidance are
  confirmed in scope for the first phase (§6) — otherwise the single
  `SchemeFile`-level spacing fields and the full parcel polygon are
  sufficient for a first implementation.

## 3. Module-by-module algorithm spec

### Module 2 — lateral generation (the core new geometry algorithm)

1. Project the parcel's corners via the existing `geometry.project_corners`
   into the local metric frame — already real UTM, not approximated.
2. For the crop block's `row_direction_deg` and `row_spacing_m`, generate a
   family of parallel candidate lines spanning the polygon's bounding box.
3. For each candidate line, intersect it with the block's Shapely `Polygon`
   (`polygon.intersection(LineString(...))`), and subtract any `Obstacle`
   buffer (`.difference(...)`) — this directly satisfies "do not extend
   laterals outside the land boundary" and "do not assume every lateral has
   the same length in an irregular field" using Shapely's own well-tested
   boolean geometry instead of hand-rolled polygon clipping.
4. Each resulting usable sub-segment becomes one lateral. If its length
   exceeds `Design.lateral_max_length_m` (already an existing field), it
   must be split or flagged for a submain repositioning — the exact choice
   needs a decision (§6), not an invented default.
5. Total lateral length = the real sum of generated segment lengths — the
   `Ceiling(width/spacing)` formula in the task brief is correctly scoped
   there as only the *preliminary* sanity estimate, never the final value.

### Module 3 — submain generation

- Candidate submains run perpendicular to `row_direction_deg`; each
  lateral's start point attaches to the nearest submain along its own row.
- "Nearest suitable submain, subject to hydraulic constraints" means: after
  Module 7 computes flow/pressure for a candidate assignment, a submain
  exceeding the project's own (engineer-approved, not invented) velocity or
  pressure-loss threshold must trigger either an added submain or a zone
  split — never silently accepted.
- Zone splitting reuses the existing `DesignZone` grouping — a zone is a
  contiguous run of laterals on one submain meant to operate
  simultaneously, and `DesignZone.flow_lph` becomes a computed value
  instead of a manual estimate.

### Module 4 — mainline (network-aware flow, not naive summation)

- Model the network explicitly as a tree: source → pump → filtration →
  mainline trunk → branch points → each submain. Nodes = junctions/
  components, edges = `DesignLine` segments.
- Flow through any mainline segment = the sum of only the flows of zones
  *downstream of that specific edge* (a reverse-BFS/post-order sum over the
  tree) — never "add every submain flow to every section," which the brief
  explicitly forbids and which would oversize every upstream segment.
- Branch points automatically become `DesignComponent` rows of type `tee`
  — ties directly into Module 6's tee count (exact, not guessed).

### Module 5 — valves

- Main valve: one at system inlet, always present once source+pump exist.
- Submain valves: one per `DesignZone` with independent control — the
  count falls directly out of the zone model, not a fixed per-area rule.
- Air-release valves: placed at local high points along mainline/submain —
  requires elevation data (§6); without it, this specific calculation is
  `INCOMPLETE` per Module 7's rule, never guessed at zero.
- Flush: driven by `Design.flush_method`, generating end-cap or flush-
  manifold `DesignComponent` rows at each line's terminal node.
- Additional valves (NRV, PRV) only when the design explicitly requires
  them (pump needs an NRV; a zone's pressure exceeds a threshold) — never
  default-included.

### Module 6 — fittings/BOQ (exact counts from the network, no percentages)

| Fitting | Rule |
|---|---|
| Tees | One per branch-point node from Module 4's network model |
| Elbows | One per vertex in a line's `geometry_json` where the turn angle exceeds a small tolerance (e.g. 5°, to avoid counting floating-point noise) |
| Reducers | One per adjacent-segment pair whose `nominal_diameter_mm` differs |
| Couplers | `ceil(length_m / standard_length_m) − 1` per line, using the manufacturer's real standard pipe length from the `Product` catalog (§2), never a guessed constant |
| End caps | One per terminal node with no downstream connection and no flush manifold there |
| Lateral connectors | One per lateral's attachment point to its submain — falls out of Modules 2/3 directly |

All of this writes into the existing `DesignComponent`/`BoqItem` tables —
no new BOQ-rendering code, only new generation logic feeding the tables
the existing Annexure-5/BOQ printing (`papers.py`, `register_print.py`)
already reads from.

### Module 7 — hydraulic validation

Binding on this engine exactly as already specified in
`HYDRAULIC_ENGINEERING_REQUIREMENTS.md` (named formulas only, no invented
limits, qualified engineering sign-off required before trusting results) —
not relitigated here, only wired to real input sources: the `Product`
catalog's discharge/diameter fields, `Design`'s new pump fields, elevation
data if approved. `HydraulicCalculationResult.status` can only be
`"complete"` when every input Module 1's table lists is present, and the
API/UI must name exactly which field is missing, not show a generic error.

**"Every calculated item must appear in both the drawing and BOQ"** is
satisfied structurally: both the diagram and the BOQ/Annexure-5 rendering
read from the same generated `DesignLine`/`DesignZone`/`DesignComponent`/
`BoqItem` rows for a given design revision. This is already true for BOQ
today; Module 8's extension work (below) is what makes the diagram read
from the same complete set instead of a representative subset.

### Module 8 — drawing generation (mostly already built — see §0)

- Extend `_field_layout_diagram` to draw every real generated `DesignLine`
  (not the current fixed tick-mark count), styled per `line_type` exactly
  as the existing legend defines.
- **One real discrepancy found while reading the reference closely**: the
  current code's legend shows सबमेन (submain) as a solid underscore and
  renders the mainline as the dashed line, while the uploaded reference's
  own legend lists सबमेन with a dashed symbol and लॅटरल with a solid arrow.
  Worth a pixel-check against the reference and a one-line symbol fix
  regardless of whether this larger engine is ever built — flagging
  separately since it's unrelated in size to everything else here.
- Add real `DesignComponent` markers (valve/filter/flush/tee/elbow) at
  their actual `x_m/y_m` once Modules 5/6 produce real positions — the SVG
  diagram currently draws no component markers beyond the well circle.
- No new rendering library needed — the existing SVG approach already
  produces the grid backdrop, ink color, GPS corner labels, north arrow,
  and scale line matching the reference closely.

### Module 9 — calculation summary

Direct implementation of the requested table and per-submain breakdown, as
a report-only query summing the (now real) `DesignZone`/`DesignLine`/
`DesignComponent`/`BoqItem` rows for a design — no new storage.

### Module 10 — manual editing, recalculation, audit trail

- Reuse the existing `DesignCanvas`/component toolbar as the editing
  surface, extended to call a new `/designs/{id}/recalculate` endpoint
  after any geometry-affecting edit, re-running Modules 2–7 and persisting
  updated derived values — never silently stale.
- Audit trail: reuse the existing `AuditLog` pattern (design id, field
  changed, old/new value, user, timestamp) rather than a second mechanism.
- "The drawing, BOQ and calculation report must always refer to the same
  saved design revision" depends on `MULTIPLE_DESIGNS_PER_LAND_PROPOSAL.md`
  being implemented first (or alongside) — `BoqItem.design_id` already
  exists for this (see the correction made to that proposal document this
  session); `Quotation`/`Invoice` still need the same column added, per
  that proposal.

### Module 11 — test plan

Each of your 15 listed scenarios maps to a concrete assertion, not just a
manual click-through:
- Irregular field → assert total lateral length equals the sum of
  Shapely-clipped segment lengths, not the `Ceiling()` estimate.
- Incomplete hydraulic input → assert
  `HydraulicCalculationResult.status == "incomplete"` and that the specific
  missing field is named in the response.
- Drawing vs. BOQ match → a literal cross-check test asserting every
  `DesignComponent`/`DesignLine` id the generation step produced appears
  exactly once in both the rendered diagram's data and the BOQ query
  result — not a visual-only comparison.
- Multiple submains/zones, different pump capacities, manual route
  modifications → each gets a recalculation test confirming Module 10's
  endpoint updates exactly the affected zone(s)/line(s), not the whole
  design.

## 4. Engineering validation gate (unchanged, restated)

Exactly as `HYDRAULIC_ENGINEERING_REQUIREMENTS.md` already states: no
formula in Module 7 is implemented or trusted for real filings until a
qualified irrigation/agricultural engineer has reviewed the specific
formulas, default assumptions, and at least one hand-calculated reference
design. This document does not relax that gate.

## 5. Suggested build order (once the freeze is lifted and this is scheduled)

1. New fields on `Design`/`DesignLine`/`DesignComponent`/`Product` (§2) —
   additive, low risk.
2. Module 2 (lateral generation) — pure geometry, testable without any
   hydraulics, immediately checkable against the uploaded reference's own
   field dimensions.
3. Modules 3–4 (submain/mainline network + flow aggregation).
4. Module 7 (hydraulics) — build behind the engineering-review gate; do not
   expose to real filings before sign-off.
5. Modules 5–6 (valves/fittings) — depend on 3/4/7's network+flow results.
6. Module 8 extension (drawing) — small, since most of it already exists.
7. Module 9 (summary) — report-only, cheap once 2–6 are real.
8. Module 10 (editing/recalc) — needs `MULTIPLE_DESIGNS_PER_LAND_PROPOSAL.md`
   either already shipped or built alongside.
9. Module 11 tests written alongside every step above, not bolted on at
   the end.

## 6. Open questions needing your or an engineer's answer before implementation

1. When a generated lateral exceeds `lateral_max_length_m`: split it into
   two laterals on the same row, or force an additional submain? Not
   specified in the brief.
2. Elevation/slope input source: manual per-corner entry, or an external
   elevation API/DEM lookup? The brief lists elevation as required input
   without naming a source — this must not be guessed.
3. Standard commercial pipe length per manufacturer (needed for Module 6's
   coupler math) — confirm this data exists in/can be added to the
   `Product` catalog per manufacturer rather than assumed.
4. The legend symbol discrepancy noted in Module 8 — confirm correct
   styling against the reference.
5. Fertigation equipment ("when selected") — no fertigation entity exists
   yet; confirm whether this is in scope for the first phase of this engine
   or a later one.
6. Whether multiple crop blocks with different spacing (test scenario 5) is
   needed from day one, or whether the existing single-spacing-per-scheme-
   file model is acceptable for a first release of this engine (affects
   whether `CropBlock` is built now or deferred).

## 7. What this document explicitly does not do

No code, schema change, or formula has been implemented. This stays
design-only until you choose to schedule it as its own development phase,
separate from the v1.1.0 release this session has been preparing for
sign-off.
