"""Batch No. on Tax Invoice lines, and Batch No. + CML No. on Delivery
Challan lines -- both picked (or typed, for CML) at document time, never
inherited from QuotationItem, which stays deliberately batch-free (it's
drafted before any real stock is allocated against it).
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


def _scheme_file_with_verified_docs(client, mobile):
    farmer = client.post("/api/farmers", json={"name": "Batch Tracking Farmer", "mobile": mobile}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    sf = client.post(
        "/api/scheme-files", json={"farmer_id": farmer["id"], "scheme_id": pocra["id"], "irrigation_area_ha": 1.0}
    ).json()
    _verify_required_docs(client, farmer["id"])
    return farmer, sf


def test_delivery_challan_item_accepts_batch_and_cml_no(client):
    farmer, sf = _scheme_file_with_verified_docs(client, "9888800001")
    resp = client.post(
        "/api/delivery-challans",
        json={
            "scheme_file_id": sf["id"],
            "date": date.today().isoformat(),
            "items": [
                {
                    "description": "16mm Lateral Pipe",
                    "quantity": 500,
                    "unit": "m",
                    "batch_no": "LOT-2026-001",
                    "cml_no": "CML/MH/001",
                }
            ],
        },
    )
    assert resp.status_code == 200, resp.text
    item = resp.json()["items"][0]
    assert item["batch_no"] == "LOT-2026-001"
    assert item["cml_no"] == "CML/MH/001"


def test_delivery_challan_item_batch_and_cml_are_optional(client):
    farmer, sf = _scheme_file_with_verified_docs(client, "9888800002")
    resp = client.post(
        "/api/delivery-challans",
        json={
            "scheme_file_id": sf["id"],
            "date": date.today().isoformat(),
            "items": [{"description": "Drippers", "quantity": 100, "unit": "No."}],
        },
    )
    assert resp.status_code == 200, resp.text
    item = resp.json()["items"][0]
    assert item["batch_no"] is None
    assert item["cml_no"] is None


def test_print_delivery_challan_shows_batch_and_cml_columns(client):
    farmer, sf = _scheme_file_with_verified_docs(client, "9888800003")
    dc = client.post(
        "/api/delivery-challans",
        json={
            "scheme_file_id": sf["id"],
            "date": date.today().isoformat(),
            "items": [
                {
                    "description": "16mm Lateral Pipe",
                    "quantity": 500,
                    "unit": "m",
                    "batch_no": "LOT-2026-001",
                    "cml_no": "CML/MH/001",
                }
            ],
        },
    ).json()
    printed = client.get(f"/api/delivery-challans/{dc['id']}/print")
    assert printed.status_code == 200
    assert "LOT-2026-001" in printed.text
    assert "CML/MH/001" in printed.text
    assert "Batch No." in printed.text
    assert "CML No." in printed.text


def _quotation_with_item(client, farmer_id, scheme_id, product):
    return client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer_id,
            "scheme_id": scheme_id,
            "date": date.today().isoformat(),
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [
                {
                    "product_id": product["id"],
                    "description": "Test item",
                    "quantity": 2,
                    "unit": product["unit"],
                    "rate_paise": 5000,
                    "sort_order": 0,
                }
            ],
        },
    ).json()


def test_invoice_item_has_no_batch_no_until_set(client):
    farmer = client.post("/api/farmers", json={"name": "Invoice Batch Farmer", "mobile": "9888800004"}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    product = client.get("/api/products/categories").json()[0]["products"][0]
    quote = _quotation_with_item(client, farmer["id"], pocra["id"], product)

    resp = client.post(f"/api/quotations/{quote['id']}/convert-to-invoice")
    assert resp.status_code == 200, resp.text
    invoice_id = resp.json()["id"] if "id" in resp.json() else None

    # convert-to-invoice's own response shape isn't asserted elsewhere in
    # this suite -- fetch by farmer's invoices to get a definite id either way.
    invoices = client.get("/api/invoices").json()
    invoice = next(i for i in invoices if i["farmer_id"] == farmer["id"])
    fetched = client.get(f"/api/invoices/{invoice['id']}").json()
    assert len(fetched["items"]) == 1
    assert fetched["items"][0]["batch_no"] is None


def test_setting_an_invoice_items_batch_no(client):
    farmer = client.post("/api/farmers", json={"name": "Invoice Batch Farmer 2", "mobile": "9888800005"}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    product = client.get("/api/products/categories").json()[0]["products"][0]
    quote = _quotation_with_item(client, farmer["id"], pocra["id"], product)
    client.post(f"/api/quotations/{quote['id']}/convert-to-invoice")

    invoices = client.get("/api/invoices").json()
    invoice = next(i for i in invoices if i["farmer_id"] == farmer["id"])
    fetched = client.get(f"/api/invoices/{invoice['id']}").json()
    item = fetched["items"][0]

    resp = client.put(f"/api/invoices/{invoice['id']}/items/{item['id']}/batch", json={"batch_no": "LOT-2026-099"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["batch_no"] == "LOT-2026-099"

    refetched = client.get(f"/api/invoices/{invoice['id']}").json()
    assert refetched["items"][0]["batch_no"] == "LOT-2026-099"


def test_setting_batch_no_on_an_item_from_another_invoice_is_rejected(client):
    farmer1 = client.post("/api/farmers", json={"name": "Invoice Batch Farmer A", "mobile": "9888800006"}).json()
    farmer2 = client.post("/api/farmers", json={"name": "Invoice Batch Farmer B", "mobile": "9888800007"}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    product = client.get("/api/products/categories").json()[0]["products"][0]

    quote1 = _quotation_with_item(client, farmer1["id"], pocra["id"], product)
    client.post(f"/api/quotations/{quote1['id']}/convert-to-invoice")
    quote2 = _quotation_with_item(client, farmer2["id"], pocra["id"], product)
    client.post(f"/api/quotations/{quote2['id']}/convert-to-invoice")

    invoices = client.get("/api/invoices").json()
    invoice1 = next(i for i in invoices if i["farmer_id"] == farmer1["id"])
    invoice2 = next(i for i in invoices if i["farmer_id"] == farmer2["id"])
    item1 = client.get(f"/api/invoices/{invoice1['id']}").json()["items"][0]

    resp = client.put(f"/api/invoices/{invoice2['id']}/items/{item1['id']}/batch", json={"batch_no": "Hijacked"})
    assert resp.status_code == 404


def test_print_invoice_shows_batch_no_column(client):
    farmer = client.post("/api/farmers", json={"name": "Invoice Print Batch Farmer", "mobile": "9888800008"}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    product = client.get("/api/products/categories").json()[0]["products"][0]
    quote = _quotation_with_item(client, farmer["id"], pocra["id"], product)
    client.post(f"/api/quotations/{quote['id']}/convert-to-invoice")

    invoices = client.get("/api/invoices").json()
    invoice = next(i for i in invoices if i["farmer_id"] == farmer["id"])
    fetched = client.get(f"/api/invoices/{invoice['id']}").json()
    item = fetched["items"][0]
    client.put(f"/api/invoices/{invoice['id']}/items/{item['id']}/batch", json={"batch_no": "LOT-PRINT-01"})

    printed = client.get(f"/api/invoices/{invoice['id']}/print")
    assert printed.status_code == 200
    assert "LOT-PRINT-01" in printed.text
    assert "Batch No." in printed.text
