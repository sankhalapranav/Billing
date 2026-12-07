"""Delivery Challan: what was actually handed to the farmer on one visit --
items and quantities only, never a rate/amount/total anywhere on the
document (costing stays on the Quotation/Invoice). A real, persisted,
numbered document (DC/{fy}/{seq:04d}), same as Quotation/Invoice, and a
scheme file can have more than one of these over time -- material
delivered across several visits.

These tests build a file with its required documents already verified
(see _verify_required_docs) -- the document-checklist gate on DC
creation has its own dedicated tests in test_document_checklist.py.
"""
import io
from datetime import date


def _verify_required_docs(client, farmer_id):
    required = client.get("/api/required-documents").json()
    for req in required:
        upload = client.post(
            f"/api/farmers/{farmer_id}/documents?doc_type={req['doc_type']}",
            files={"file": (f"{req['doc_type']}.pdf", io.BytesIO(b"%PDF-1.4 fake"), "application/pdf")},
        ).json()
        client.post(f"/api/farmers/{farmer_id}/documents/{upload['id']}/verify", json={})


def _build_scheme_file(client):
    farmer = client.post("/api/farmers", json={"name": "Delivery Challan Farmer", "mobile": "9666666666"}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    sf = client.post(
        "/api/scheme-files",
        json={"farmer_id": farmer["id"], "scheme_id": pocra["id"], "irrigation_area_ha": 1.0},
    ).json()
    _verify_required_docs(client, sf["farmer_id"])
    return sf


def test_create_delivery_challan_has_no_pricing_fields(client):
    sf = _build_scheme_file(client)
    resp = client.post(
        "/api/delivery-challans",
        json={
            "scheme_file_id": sf["id"],
            "date": date.today().isoformat(),
            "items": [
                {"description": "16mm Lateral Pipe", "quantity": 500, "unit": "m"},
                {"description": "Control Ball Valve 63mm", "quantity": 2, "unit": "No."},
            ],
        },
    )
    assert resp.status_code == 200, resp.text
    dc = resp.json()
    assert dc["farmer_id"] == sf["farmer_id"]
    assert dc["challan_number"].startswith("DC/")
    assert len(dc["items"]) == 2
    for item in dc["items"]:
        assert "rate_paise" not in item
        assert "amount_paise" not in item


def test_delivery_challan_numbers_increment_within_financial_year(client):
    sf = _build_scheme_file(client)
    dc1 = client.post(
        "/api/delivery-challans", json={"scheme_file_id": sf["id"], "date": date.today().isoformat(), "items": []}
    ).json()
    dc2 = client.post(
        "/api/delivery-challans", json={"scheme_file_id": sf["id"], "date": date.today().isoformat(), "items": []}
    ).json()
    seq1 = int(dc1["challan_number"].rsplit("/", 1)[1])
    seq2 = int(dc2["challan_number"].rsplit("/", 1)[1])
    assert seq2 == seq1 + 1


def test_a_scheme_file_can_have_more_than_one_delivery_challan(client):
    """Material delivered across several visits -- each visit gets its
    own numbered challan, not one that's edited/reused."""
    sf = _build_scheme_file(client)
    client.post(
        "/api/delivery-challans",
        json={"scheme_file_id": sf["id"], "date": date.today().isoformat(), "items": [{"description": "Pipe", "quantity": 10, "unit": "m"}]},
    )
    client.post(
        "/api/delivery-challans",
        json={"scheme_file_id": sf["id"], "date": date.today().isoformat(), "items": [{"description": "Drippers", "quantity": 100, "unit": "No."}]},
    )
    listed = client.get(f"/api/delivery-challans?scheme_file_id={sf['id']}").json()
    assert len(listed) == 2


def test_delivery_challan_not_found_404(client):
    resp = client.get("/api/delivery-challans/999999")
    assert resp.status_code == 404


def test_print_delivery_challan_shows_items_and_no_amount_column(client):
    sf = _build_scheme_file(client)
    dc = client.post(
        "/api/delivery-challans",
        json={
            "scheme_file_id": sf["id"],
            "date": date.today().isoformat(),
            "items": [{"description": "16mm Lateral Pipe", "quantity": 500, "unit": "m"}],
        },
    ).json()
    printed = client.get(f"/api/delivery-challans/{dc['id']}/print")
    assert printed.status_code == 200
    html = printed.text
    assert "16mm Lateral Pipe" in html
    assert dc["challan_number"] in html
    assert "Amount" not in html
    assert "Rate" not in html


def test_create_delivery_challan_unknown_scheme_file_404(client):
    resp = client.post(
        "/api/delivery-challans", json={"scheme_file_id": 999999, "date": date.today().isoformat(), "items": []}
    )
    assert resp.status_code == 404
