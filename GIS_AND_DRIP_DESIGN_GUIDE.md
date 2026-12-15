# GIS and Drip Design Guide

The real workflow is: Farmer → Land → field boundary (GIS lookup or
manual drawing) → drip layout design → BOQ → Quotation. From
`app/services/survey_lookup.py`, `app/services/design_engine.py`,
`app/services/boq_engine.py`, `app/services/lateral_rule.py` and
`frontend/src/features/design/`.

## 1. Getting a field's boundary

**Manual drawing is the baseline and always works.** A field's corners
can always be tapped/drawn on the map (`FieldMap.tsx`) and saved via
`PUT /api/land-parcels/{id}/corners` — nothing below is required for
the rest of this workflow to function.

**Survey-number lookup** (`app/services/survey_lookup.py`) is an
optional shortcut on top of that, off by default (no provider/API key
configured). When a lookup fails or isn't configured, it raises a clear
message rather than fabricating a result — it never silently invents
coordinates. Two providers are named in Settings:

- **LegiScore** (`legiscore.in`) — the only one actually implemented.
  Its request/response shapes were transcribed from the shop owner's
  own supplied documentation, but **this code has never been exercised
  against a real response** — `legiscore.in` is not reachable from this
  project's own dev/build environment. The first real lookup against a
  real API key is this module's real integration test; if the live
  response doesn't match what's assumed here, it raises
  `SurveyLookupError` with the raw response body included (not a crash,
  not silently wrong coordinates).
- **MahaBhumi** (`api.mahabhumi.gov.in`, the official government
  portal) — **deliberately not implemented.** The available notes on it
  name endpoints but not a concrete, confirmed request/response
  contract, and guessing at a government API's exact shape would be
  worse than admitting the gap. Selecting it returns a clear
  "not supported yet" message.

Either way, **area and corner coordinates are never fabricated.** The
farmer's existing 7/12 area (`area_712_ha`) is kept entirely separate
from the map-measured area (`area_map_ha`) — a lookup or a hand-drawn
boundary only ever populates the latter, never silently overwrites the
government-record figure.

## 2. Generating a drip layout

`app/services/design_engine.py::generate_design()` takes the land's own
corners (≥3 required) and the crop's row/plant spacing, and produces:

- An auto-computed field orientation (`_auto_orientation_angle`) —
  overridable manually (`Design.orientation_mode`/`orientation_angle_deg`).
- Submain and lateral line geometry, clipped to the actual field
  polygon (`_clip_lines_to_polygon`) and split at a configurable maximum
  run length (`_split_long_segments`, `Design.lateral_max_length_m`,
  default 60m).
- `estimated_plants`/`estimated_drippers` — `floor(area / (row_spacing
  × plant_spacing))`, i.e. one dripper per plant at the plant's own
  spacing, the standard point-source drip-irrigation convention — and
  `estimated_lateral_length_m`, all persisted on `Design` so a later
  printed Annexure 6 shows exactly what was generated, not a silent
  recompute that might have since drifted.
- Valve/filter/grommet/takeoff placement (`DesignComponent`), editable
  on the design canvas (`frontend/src/features/design/DesignPanel.tsx`).

**Not computed by this app, by design, not oversight:** mainline
routing (only submain and lateral geometry are generated — a
mainline's own run from the water source is manual), and hydraulic
calculations (pressure/flow requirements, pump capacity/head sizing).
These were looked at and deliberately left out in Phase 6: this app has
no validated irrigation-engineering formula to build them from, and
publishing wrong pressure/pump-sizing numbers could cause a real
under-sized pump or a burst line on an actual farm — a worse outcome
than leaving `pump_capacity_hp` and pipe sizing as the manually-entered
fields they are today.

**One design per scheme file.** Creating a new design for a scheme file
that already has one replaces it (`designs.py::create_or_replace_design`)
rather than keeping multiple versions — a deliberate, working behaviour
kept as-is after being raised explicitly; a genuinely separate design
means starting a new scheme filing for that land.

## 3. BOQ generation

`POST /scheme-files/{id}/boq/use-calculated` derives Bill of Quantities
line items from the generated design's actual lateral/submain lengths
and component counts (`app/services/boq_engine.py::suggest_boq_lines`)
— never a flat per-hectare estimate. The result is fully editable
(`PUT /scheme-files/{id}/boq`) before it feeds into a Quotation.

## 4. The 12mm/16mm lateral rule

`app/services/lateral_rule.py` — below 2 hectares of **proposed drip
area** (not total landholding), either 12mm or 16mm is allowed; at 2
hectares or above, only 16mm, because 12mm tubing can't reliably carry
the flow a field that size needs. Enforced both as a disabled option in
the frontend and, independently, server-side
(`enforce_lateral_size`) — a direct API call can't bypass it by
skipping the UI. A farmer with 5ha of land putting only 1.5ha under
drip this time still gets the free 12mm/16mm choice, because the rule
reads the filing's own `irrigation_area_ha`, never the farmer's land
record.

## 5. What this guide is not

Not a BOQ/subsidy numbers reference (see `MAHADBT_PoCRA_WORKFLOW.md`
§5) and not a location-data reference (see
`MAHARASHTRA_LOCATION_MASTER.md`) — only the GIS/design-specific
pieces above.
