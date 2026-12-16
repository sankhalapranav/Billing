# Hydraulic & Pump-Sizing Calculations — Engineering Requirements (Future Work)

**Status: DEFERRED — not implemented in v1.1.0, not to be implemented
without validated references and qualified engineering review.** This
document defines *what would need to be captured and calculated*, not the
calculation itself. No formula is proposed here as authoritative; every
formula referenced below is a widely published standard (cited by name) and
still requires sign-off by a qualified irrigation/agricultural engineer
before being coded and relied on for real scheme filings, per the explicit
instruction not to invent or claim engineering accuracy without validated
references and review.

## 1. What exists today (for contrast — do not regress)

`backend/app/models/design.py` already models:
- `Design`: one design per `scheme_file_id` (see
  `MULTIPLE_DESIGNS_PER_LAND_PROPOSAL.md` for why that 1:1 link is a
  separate, also-deferred concern), water-source type/position,
  submain count/direction, `lateral_max_length_m`.
- `DesignZone`: per-zone `lateral_count`, `lateral_length_m`, `flow_lph`
  (already zone-wise flow, entered or derived from layout — not yet tied to
  a required-pressure calculation).
- `DesignLine`: mainline/submain/lateral geometry, `length_m`, a free-text
  `size_spec` (pipe diameter is recorded as a spec string today, not a
  structured, calculation-usable number+material).
- `DesignComponent`: valves/filters/grommets/takeoffs with a free-text
  `spec` and quantity.

None of this is currently used to calculate friction loss, required
operating pressure, or pump sizing — flow and pipe size are presently
entered/derived for BOQ and layout purposes only, not hydraulic validation.
That is the real gap this document scopes.

## 2. Inputs required (data capture gap, before any calculation can run)

| Input | Currently captured? | Where it would need to live |
|---|---|---|
| Water source type (well/canal/pond/pipeline) | Yes (`Design.water_source_type`) | — |
| Available discharge from the source (e.g. LPH/LPS or well yield) | **No** | New field on `Design` or a new `WaterSource` detail |
| Pump flow rate and rated head/pressure | **No** | New `Pump` entity (model, flow @ head curve point(s), or at minimum rated duty point) |
| Elevation differences (source to each zone/field high point) | **No** | New elevation fields, likely per zone or per key points along mainline/submain |
| Mainline/submain pipe lengths | Yes (`DesignLine.length_m`, by `line_type`) | — |
| Pipe material and diameter, structured | Partially — `size_spec` is free text | Needs splitting into `material` (PVC/HDPE/etc.) + `nominal_diameter_mm` as real, calculation-usable fields |
| Lateral length and emitter/dripper discharge rate | Partially — `lateral_length_m` yes; per-emitter discharge (LPH) not separately modeled from zone `flow_lph` | Needs an explicit emitter-discharge-rate field distinct from aggregate zone flow |
| Required operating pressure at the emitter (manufacturer spec) | **No** | Needs linking to product/manufacturer catalog data (already has a manufacturer master — could reference emitter product specs from there rather than re-entering) |
| Zone-wise flow and pressure requirement | Flow yes, pressure **no** | Extend `DesignZone` |
| Filter and valve requirements (type, capacity) | Partially — `DesignComponent.spec` is free text | Needs structured capacity/type fields to be calculation-usable |

**This table is itself the first deliverable of this requirements effort**:
before any formula is coded, the schema needs these structured fields. That
is a schema change and, per the release-freeze rule, is explicitly out of
scope for v1.1.0 — captured here for the next development phase.

## 3. Calculation scope (named methods only — not derived here)

Any implementation should use established, named, citable methods — for
example (not prescribing which; an engineer must choose and validate):

- **Friction loss in pipes**: Hazen–Williams or Darcy–Weisbach equations,
  as published in standard irrigation engineering references (e.g. USDA
  NRCS National Engineering Handbook, or an equivalent Indian standard such
  as relevant IS codes for micro-irrigation, where applicable to this
  scheme type).
- **Required operating pressure**: sum of emitter's manufacturer-rated
  operating pressure + friction losses along the longest/critical path
  (mainline + submain + lateral) + elevation difference (static head) +
  minor losses at fittings/valves.
- **Pump sizing**: required flow (sum of simultaneously operating zones'
  discharge) at the required total dynamic head (friction + elevation +
  emitter pressure + safety margin), matched against a pump's
  manufacturer-published performance curve — not an assumed/derived curve.
- **Zone-wise flow and pressure**: per `DesignZone`, using actual emitter
  count × per-emitter discharge, validated against the lateral's own
  allowable length (already partially bounded by `lateral_max_length_m`)
  for acceptable pressure variation along the lateral (a standard
  design-uniformity check in drip irrigation engineering, e.g. targeting
  emission uniformity within an accepted tolerance band per
  manufacturer/industry guidance).

## 4. Assumptions, units, and limitations (to be stated explicitly in-app, not hidden)

Whatever is eventually implemented must clearly show, next to any computed
number:
- Units used (metric throughout this app — LPH, meters, mm, bar/meters of
  head — must be explicit and consistent, no silent unit mixing).
- Which friction-loss method was used and its validity range (e.g. Hazen–
  Williams coefficients vary by pipe material/age and are not universally
  accurate for all flow regimes).
- That results are a design aid, not a substitute for a qualified
  engineer's sign-off on the actual installed system — especially for
  subsidy-scheme filings where an incorrect pump/pipe recommendation has
  real cost and compliance consequences for the farmer.
- Any safety margin applied (e.g. a percentage added to calculated pump
  head) and why, rather than silently baking in a margin the user can't see.

## 5. Engineering validation and approval (hard requirement before release)

This is explicitly called out as a requirement, not a suggestion:
- A qualified agricultural/irrigation engineer must review the chosen
  formulas, their applicability to this app's real scheme types (drip
  irrigation subsidy filings), and the default assumptions/margins before
  this feature is exposed to real users for real filings.
- Test cases should include at least one hand-calculated reference design
  (worked by the reviewing engineer, not by this codebase) that the
  implementation is checked against before trusting it for production data.
- Until that review happens, this feature must remain unimplemented (as it
  is today) rather than shipped with placeholder/guessed formulas.

## 6. Recommendation

Do not implement in v1.1.0 or any release until: (a) the schema additions
in §2 are designed and reviewed on their own merits (likely alongside the
multiple-designs-per-land work, since both touch the same `Design`/
`DesignZone`/`DesignLine` models), and (b) a qualified engineer has signed
off on the specific formulas and default assumptions to be used.
