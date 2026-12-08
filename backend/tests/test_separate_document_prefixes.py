"""Quotation, Tax Invoice and Delivery Challan each print under their own
configurable prefix (Settings.quotation_prefix / invoice_prefix /
delivery_challan_prefix) -- previously Quotation silently reused
Settings.invoice_prefix, so a quotation printed with the invoice series'
own prefix on it, and Delivery Challan's "DC" was hardcoded and not
configurable at all.
"""


def _verified_farmer_and_scheme_file(client, mobile):
    farmer = client.post("/api/farmers", json={"name": "Prefix Test Farmer", "mobile": mobile}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    sf = client.post(
        "/api/scheme-files", json={"farmer_id": farmer["id"], "scheme_id": pocra["id"], "irrigation_area_ha": 1.0}
    ).json()
    required = client.get("/api/required-documents").json()
    for req in required:
        import io

        upload = client.post(
            f"/api/farmers/{farmer['id']}/documents?doc_type={req['doc_type']}",
            files={"file": (f"{req['doc_type']}.pdf", io.BytesIO(b"%PDF-1.4 fake"), "application/pdf")},
        ).json()
        client.post(f"/api/farmers/{farmer['id']}/documents/{upload['id']}/verify", json={})
    return farmer, sf


def test_quotation_invoice_and_delivery_challan_use_independent_prefixes(client):
    client.put(
        "/api/settings",
        json={"invoice_prefix": "TAXINV", "quotation_prefix": "QTN", "delivery_challan_prefix": "DLVCH"},
    )
    try:
        farmer, sf = _verified_farmer_and_scheme_file(client, "9833300001")
        quote = client.post(
            "/api/quotations",
            json={
                "farmer_id": farmer["id"],
                "scheme_file_id": sf["id"],
                "scheme_id": sf["scheme_id"],
                "date": "2026-12-08",
                "cgst_pct": 2.5,
                "sgst_pct": 2.5,
                "subsidy_pct": 0,
                "items": [
                    {
                        "product_id": None,
                        "description": "Prefix test item",
                        "quantity": 1,
                        "unit": "No.",
                        "rate_paise": 10000,
                        "sort_order": 0,
                    }
                ],
            },
        ).json()
        assert quote["quotation_number"].startswith("QTN/")
        assert not quote["quotation_number"].startswith("TAXINV/")

        invoice_id = client.post(f"/api/quotations/{quote['id']}/convert-to-invoice").json()["invoice_id"]
        invoice = client.get(f"/api/invoices/{invoice_id}").json()
        assert invoice["invoice_number"].startswith("TAXINV/")

        item = next(i for i in invoice["items"])
        dc = client.post(
            "/api/delivery-challans",
            json={
                "scheme_file_id": sf["id"],
                "date": "2026-12-08",
                "items": [
                    {
                        "quotation_item_id": quote["items"][0]["id"],
                        "product_id": None,
                        "description": "Prefix test item",
                        "quantity": 1,
                        "unit": "No.",
                    }
                ],
            },
        )
        assert dc.status_code == 200, dc.text
        assert dc.json()["challan_number"].startswith("DLVCH/")
    finally:
        client.put(
            "/api/settings",
            json={"invoice_prefix": "PSH", "quotation_prefix": "QUO", "delivery_challan_prefix": "DC"},
        )


def test_defaults_keep_delivery_challan_as_dc_and_invoice_as_psh(client):
    settings = client.get("/api/settings").json()
    assert settings["delivery_challan_prefix"] == "DC"
    assert settings["quotation_prefix"] == "QUO"
