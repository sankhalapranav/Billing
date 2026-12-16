# Land Parcel Auto-Fetch — Sample Retrieval & Polygon Selection Demonstration

**Status: WORKING DEMONSTRATION, SYNTHETIC DATA ONLY.** Answers
deliverables 3 and 4. The code lives at
`land_parcel_phase/demo_land_parcel_poc.py` — a new, additive file that is
**not imported by or wired into any existing route, model, or app startup
path**, so it does not modify the frozen v1.1.0 release. It reuses the
app's own real, already-validated projection code
(`backend/app/services/geometry.py` — Shapely + pyproj) rather than
reimplementing it. Run it yourself: `cd backend && python
../land_parcel_phase/demo_land_parcel_poc.py`.

**No real government data was fetched.** The only provider implemented is
`SyntheticDemoProvider`, which returns a fixed, clearly-labeled synthetic
rectangle and never contacts any external system. All coordinates in it
are deliberately made up and not claimed to correspond to any real gat
number, village, or surveyed point.

## 1. Module 1/2 demonstration — provider abstraction + synthetic fetch

```python
class LandParcelProvider:
    """Module 9's provider abstraction: authorised sources can be added or
    replaced without rewriting the application. Every concrete provider
    must honestly report its own `source` and `verification_status`."""
    def fetch(self, district, taluka, village, gat_no, hissa_no=None) -> ParcelFetchResult:
        raise NotImplementedError

class SyntheticDemoProvider(LandParcelProvider):
    """The ONLY provider implemented in this phase. No real government
    system is contacted."""
    def fetch(self, district, taluka, village, gat_no, hissa_no=None):
        ...  # returns a fixed synthetic ~1 ha rectangle, source="synthetic_demo"
```

Actual captured output from this session's run:

```
=== Module 1/2 demo: synthetic parcel fetch ===
source=synthetic_demo verification_status=unverified_demo_data
district=Jalgaon taluka=Jamner village=Pimpalkhed gat_no=40
recorded_area_ha (as the mock source reports it)=1.0
computed_area_ha (from actual projected geometry)=0.9939
Note: a small difference between recorded and computed area is expected and correct -- this is exactly why §Module4 requires computing from real geometry, never substituting the recorded scalar.
```

**Why the 1.0000 vs 0.9939 difference matters, and is not a bug**: the
synthetic corners were built from a fixed degrees-per-metre approximation,
so the UTM-projected shape isn't a perfect 100m×100m square — exactly the
kind of discrepancy a real cadastral record's *recorded* area (7/12) can
show against a *map-derived* area. This is precisely why your brief
requires computing area from actual geometry rather than trusting a typed/
recorded scalar — and conveniently, the existing schema already
distinguishes these two (`LandParcel.area_712_ha` vs `.area_map_ha` — see
the database report).

## 2. Module 4 demonstration — partial-area selection, contained, with remaining area from real geometry

```python
original_polygon = Polygon([(0, 0), (100, 0), (100, 100), (0, 100)])   # 1.00 ha
design_polygon   = Polygon([(0, 0), (90, 0), (90, 90), (0, 90)])        # 0.81 ha, inside by construction
assert original_polygon.contains(design_polygon)
assert design_polygon.area <= original_polygon.area
remaining_area_ha = original_polygon.difference(design_polygon).area / 10_000
```

Actual captured output:

```
=== Module 4 demo: partial-area selection + remaining area ===
original_area_ha=1.0000
design_area_ha=0.8100
remaining_area_ha=0.1900
contained_in_original=True
check: design + remaining == original -> True
```

This reproduces your own example (1.00 ha → 0.81 ha selected → 0.19 ha
remaining) with every figure computed from real `Polygon.area` /
`Polygon.difference()` calls — never a typed subtraction — and with
containment checked by `Polygon.contains()`, not assumed.

## 3. Module 5 demonstration — multiple non-overlapping partial areas

```python
design_a = Polygon([(0, 0), (50, 0), (50, 100), (0, 100)])     # 0.50 ha
design_b = Polygon([(50, 0), (81, 0), (81, 100), (50, 100)])   # 0.31 ha, adjacent not overlapping
overlap_area = design_a.intersection(design_b).area
assert overlap_area == 0
assert original_polygon.contains(design_a) and original_polygon.contains(design_b)
```

Actual captured output:

```
=== Module 5 demo: multiple non-overlapping partial areas ===
design_a_area_ha=0.5000
design_b_area_ha=0.3100
overlap_area_sqm=0.0
total_designed_ha=0.8100
remaining_ha=0.1900

All demo assertions passed: containment, non-overlap, and every area figure computed from real Shapely/pyproj geometry, not typed/subtracted scalars.
```

Again matches your own worked example (Design A 0.50 ha + Design B
0.31 ha = 0.81 ha designed, 0.19 ha remaining) with overlap and
containment both checked, not assumed.

## 4. What this demonstration proves, and what it does not

**Proves**: the core geometric operations this feature needs — containment
validation, overlap validation, and area/remaining-area computation from
real polygons rather than typed scalars — all work correctly using the
exact same geometry stack (Shapely + pyproj) already relied on elsewhere in
this codebase, with zero new dependencies.

**Does not prove**: anything about real government data retrieval (no real
source exists to retrieve from yet, per the feasibility report), the UI/UX
of drawing or adjusting a selection polygon on a map, or the full BOQ/
drip-design integration (Module 7 of the original brief) — those remain
future implementation work, not demonstrated here.
