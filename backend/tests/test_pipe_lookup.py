"""Validates the dealer's Area(ha) -> pipe/lateral/valve lookup table
(digitized from drip_calculation.pdf, verified cell-by-cell against the
source PDF's own rendered tables) and its wiring into the BOQ endpoint.
"""
from app.services import pipe_lookup


def test_lookup_matches_source_pdf_rows():
    # Each of these was cross-checked directly against the PDF's own table.
    r = pipe_lookup.lookup(0.20, "1.20x0.60")
    assert r.pipe_lengths_m == {"50mm": 48, "63mm": 0, "75mm": 0, "90mm": 0}
    assert r.lateral_length_m == 1667
    assert [v.size_mm for v in r.control_valves] == ["50mm"]
    assert r.flush_valve.size_mm == "50mm" and r.flush_valve.count == 1

    r = pipe_lookup.lookup(1.00, "1.20x0.60")
    assert r.pipe_lengths_m == {"50mm": 0, "63mm": 102, "75mm": 54, "90mm": 0}
    assert r.lateral_length_m == 8333
    assert [(v.count, v.size_mm) for v in r.control_valves] == [(2, "63mm")]

    # This is the master spec's own test farmer (1.21 ha) -- and matches
    # the reference recording's own printed quotation exactly (see
    # REFERENCE_ANALYSIS.md): Main Line 75mm=59m, Sub Main 63mm=112m,
    # Lateral=10083m, Control Ball Valve 3x63mm, Flush Valve 2x63mm.
    r = pipe_lookup.lookup(1.21, "1.20x0.60")
    assert r.pipe_lengths_m["63mm"] == 112
    assert r.pipe_lengths_m["75mm"] == 59
    assert r.lateral_length_m == 10083
    assert [(v.count, v.size_mm) for v in r.control_valves] == [(3, "63mm")]
    assert (r.flush_valve.count, r.flush_valve.size_mm) == (2, "63mm")

    r = pipe_lookup.lookup(3.00, "1.50x0.60")
    assert r.pipe_lengths_m == {"50mm": 0, "63mm": 174, "75mm": 132, "90mm": 90}
    assert r.lateral_length_m == 20001
    assert [(v.count, v.size_mm) for v in r.control_valves] == [(4, "63mm"), (2, "75mm"), (1, "90mm")]

    r = pipe_lookup.lookup(5.00, "1.50x0.60")
    assert r.pipe_lengths_m == {"50mm": 0, "63mm": 456, "75mm": 342, "90mm": 168}


def test_lookup_clamps_out_of_range_area():
    below = pipe_lookup.lookup(0.05, "1.20x0.60")
    assert below.area_ha == 0.20
    above = pipe_lookup.lookup(50, "1.20x0.60")
    assert above.area_ha == 5.00


def test_boq_from_area_lookup_endpoint(client):
    farmer = client.post("/api/farmers", json={"name": "pranav", "mobile": "9999999999"}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    sf = client.post(
        "/api/scheme-files",
        json={
            "farmer_id": farmer["id"],
            "scheme_id": pocra["id"],
            "irrigation_area_ha": 1.21,
            "row_spacing_m": 1.2,
            "plant_spacing_m": 0.6,
        },
    ).json()

    resp = client.post(f"/api/scheme-files/{sf['id']}/boq/from-area-lookup?lateral_spacing=1.20x0.60")
    assert resp.status_code == 200
    items = {item["name"] + " " + (item["size_spec"] or ""): item["quantity"] for item in resp.json()}
    assert items["Main / Sub Main Line 63mm X 4 KG"] == 112
    assert items["Main / Sub Main Line 75mm X 4 KG"] == 59
    assert items["Control Ball Valve 63mm"] == 3
    assert items["Flush Valve 63mm"] == 2
    lateral_qty = next(v for k, v in items.items() if k.startswith("Lateral"))
    assert lateral_qty == 10083
