# Drip Design Engine — Pushkar Irrigation

## Two independent sizing paths

This app has **two separate ways** to get from a farmer's field to a
priced material list, and they don't depend on each other:

1. **Area-based lookup** (`services/pipe_lookup.py`) — the dealer's own
   reference table (`app/data/drip_pipe_lookup.csv`, digitized and
   verified cell-by-cell from their `drip_calculation.pdf`), indexed
   purely by Area (ha) and a lateral-spacing choice (1.50×0.60 m or
   1.20×0.60 m). Needs nothing else — no map, no corners, no "Generate
   Design" click. This is what the Farmer Filing wizard's Material &
   Layout step calls **automatically** the moment Area and a recognized
   spacing are set (see `POST /scheme-files/{id}/boq/from-area-lookup`),
   and it's what makes Main/Sub Main Line pipe sizing, lateral length, and
   control/flush valve counts show up without the operator doing anything
   else — matching how the shop already estimates jobs in Excel.
2. **Polygon-based generation** (`services/design_engine.py`, described
   below) — needs the field's corners marked on the map; produces an
   actual laid-out drawing (laterals/submains as real line geometry) for
   printing and for irregular fields where the area-only table doesn't
   apply. Both paths agree on the total lateral length for a rectangular
   field (see "Validated formulas" — `Area/row_spacing`), so they're
   cross-checked against each other in `backend/tests/test_pipe_lookup.py`
   and `test_reference_numbers.py`.

Either path can populate the BOQ; the operator can also hand-edit any row
afterward regardless of which path filled it in.

All geometry runs server-side in `backend/app/services/geometry.py` and
`design_engine.py` using Shapely + pyproj. The frontend Leaflet map only
collects/displays points; it never computes area, length, or lateral
placement itself (Section 35: "Do not perform important cadastral geometry
calculations only with rough JavaScript math").

## 1. From lat/lon corners to a local metric frame

1. Take the parcel's corner points (2–N vertices the operator placed on
   the map — the reference app's own flow uses exactly 4, but the engine
   accepts any simple polygon so an irregular field can be traced with
   more points, per the master prompt's Section 13 requirement).
2. Compute a local UTM zone from the polygon's centroid longitude
   (`pyproj.CRS` for the correct UTM band covering Maharashtra, zones
   43N/44N), and transform every vertex from EPSG:4326 to that projected
   CRS. All subsequent math (area, length, orientation, offsets) happens
   in metres in this projected frame — never in raw degrees.
3. Build a `shapely.Polygon` from the projected vertices. `polygon.area`
   is the map-derived area in m²; convert to ha for display, but **never
   overwrite** `land_parcels.area_712_ha` with it (Section 9) — store both,
   show both, label which is which.
4. For a simple 4-corner rectangle (the common case, matching the video),
   side lengths come directly from consecutive-vertex distances (e.g. NW→NE
   and NW→SW), matching the reference's printed "142.009 m" / "85.206 m".

## 2. Orientation

- **Automatic**: use the polygon's minimum-rotated-bounding-rectangle
  (Shapely `minimum_rotated_rectangle`) to find the long axis; lateral
  rows run parallel to the long side (this maximizes lateral run length
  per row, minimizing submain count — the standard drip-design heuristic
  and consistent with the reference's own rectangle layout).
- **Horizontal / Vertical**: force rows parallel to the projected
  frame's X or Y axis.
- **Custom angle**: rotate the working frame by the given degrees before
  generating rows, rotate the output back for storage.

## 3. Lateral generation (general polygon, not just a rectangle)

1. Rotate the polygon into the row-generation frame (0° = rows run along
   local X).
2. From the polygon's bounding box in that frame, step Y from `min_y` to
   `max_y` in increments of `row_spacing_m`, generating candidate
   infinite lines at each Y.
3. Intersect each candidate line with the polygon (`polygon.intersection`)
   — this yields one or more `LineString`/`MultiLineString` segments that
   are exactly clipped to the true field boundary, so an irregular/angled
   field produces shorter laterals near its edges rather than a
   rectangular grid bleeding outside the boundary (this is the general
   case the master prompt asks for; a rectangular field, as in the
   reference video, degenerates to full-width rows automatically since
   the intersection of a horizontal line with a rectangle is the full
   width — so the engine reproduces the video's own numbers exactly for
   that shape while remaining correct for irregular shapes too).
4. Drop segments shorter than `min_lateral_length_m` (default 1 m,
   configurable) — Section 13 step 8 "remove very short invalid
   segments."
5. Split any segment longer than `lateral_max_length_m` (configurable per
   product's pressure-loss limit) into multiple laterals fed from
   additional take-off points along the submain.
6. Sum all segment lengths → **total lateral length**. For an axis-aligned
   rectangle this equals `Area / row_spacing` exactly, matching the
   validated formula in REFERENCE_ANALYSIS.md.

## 4. Submains / mainline

- Submain(s) run perpendicular to the laterals, positioned to split the
  field into `submain_count` roughly-equal bands (default 1, editable);
  each submain's length = the polygon's extent along the lateral-run
  direction, clipped to the polygon the same way as laterals.
- Mainline is the shortest routed path from the water source point to the
  nearest submain/zone entry point (simple L-shaped or straight run in
  v1 — editable by dragging in the UI, matching the reference's own
  "click to mark" simplicity rather than a full pathfinding solver).

## 5. Zones, valves, takeoffs

- One zone per submain segment by default; the operator can merge/split
  zones in the UI. Each zone records its lateral count, total lateral
  length, and flow (`lateral_count × emitters_per_lateral × emitter_lph`).
- **Takeoffs/grommets** = one per lateral start (i.e., per lateral
  segment produced in step 3, including split segments from step 5).
- **Control valves** = one per zone (configurable to one per submain
  instead, since the reference shows `CONTROL VALVES` as a manually
  overridable count, not strictly 1:1).
- **Flush valves** = one per submain end (default), overridable.

## 6. Emitters / plants

- `plants = Area_m2 / (row_spacing_m × plant_spacing_m)`, rounding mode
  configurable (ceil for "Estimated Plants", floor for "Number of
  Drippers" reproduces the reference's own off-by-one pair exactly — see
  REFERENCE_ANALYSIS.md "Validated formulas").
- `drippers_per_lateral = floor(lateral_length_m / plant_spacing_m) + 1`,
  summed across all laterals as an alternative, more geometrically exact
  count, exposed alongside the area-based approximation so the operator
  can see both and pick via "Use calculated counts."

## 7. Recalculation

Any change to spacing, orientation, submain count/direction, or the
parcel polygon triggers `POST /designs/{id}/recalculate`, which re-runs
steps 1–6 but preserves any component the operator manually
repositioned (valves, water source, individually-edited line endpoints)
by keying them to stable IDs rather than array indices.

## 8. BOQ derivation

`boq_engine.py` takes the design's totals (lateral length, submain/
mainline lengths, valve/filter/takeoff counts) and maps them onto the
active product catalog's size defaults (the *first* row per category, per
Scheme Settings' own ordering rule — REFERENCE_ANALYSIS.md §7), producing
the Fixed Cost and PVC Fittings & Accessories line items with quantities
pre-filled and rates pulled from the rate card. This is advisory —
exactly like the reference's "Fill from calculation" / "Use calculated
counts" pattern — the operator can edit every row afterward.
