"""Tax Invoice can carry more than one batch number -- one per distinct
main-item description, matching a real dealer form's own labelled Batch
No. lines (Inline, Pipe 63mm, Pipe 75mm, Filter, ...), never one per
fitting/accessory item. Quotation deliberately never shows a batch
number at all (no real stock is allocated yet when one is drafted).
Also covers the new CML No. per line item, carried from Quotation
through to Invoice on convert-to-invoice, and the Authorized Dealer
badge following whichever manufacturing company is picked."""
from conftest import create_manufacturing_company


def _quotation_with_items(client, **overrides):
    farmer = client.post("/api/farmers", json={"name": "Batch Test Farmer", "mobile": "9333333333"}).json()
    payload = {
        "farmer_id": farmer["id"],
        "date": "2026-09-19",
        "cgst_pct": 2.5,
        "sgst_pct": 2.5,
        "subsidy_pct": 0,
        "items": [
            {"description": "Inline ISI 12/16", "quantity": 100, "unit": "Mtr.", "rate_paise": 1250, "cml_no": "7400046912", "section": "fixed_cost"},
            {"description": "PVC Pipe 63mm", "quantity": 50, "unit": "Mtr.", "rate_paise": 9000, "section": "fixed_cost"},
            {"description": "PVC Pipe 75mm", "quantity": 20, "unit": "Mtr.", "rate_paise": 12000, "section": "fixed_cost"},
            {"description": "Grommet", "quantity": 100, "unit": "No.", "rate_paise": 300, "section": "pvc_fittings"},
            {"description": "End Cap", "quantity": 100, "unit": "No.", "rate_paise": 300, "section": "pvc_fittings"},
        ],
    }
    payload.update(overrides)
    return client.post("/api/quotations", json=payload).json(), farmer


def test_quotation_item_cml_and_section_round_trip(client):
    quote, _ = _quotation_with_items(client)
    inline = next(i for i in quote["items"] if i["description"] == "Inline ISI 12/16")
    assert inline["cml_no"] == "7400046912"
    assert inline["section"] == "fixed_cost"
    grommet = next(i for i in quote["items"] if i["description"] == "Grommet")
    assert grommet["section"] == "pvc_fittings"

    fetched = client.get(f"/api/quotations/{quote['id']}").json()
    assert fetched["items"][0]["cml_no"] == "7400046912"


def test_quotation_print_never_shows_a_batch_number_block(client):
    """No real stock is allocated yet at Quotation stage -- unlike the Tax
    Invoice, it should never show a "Batch No." line of any kind, filled
    in or blank."""
    quote, _ = _quotation_with_items(client)
    printed = client.get(f"/api/quotations/{quote['id']}/print")
    assert printed.status_code == 200
    assert "Batch No." not in printed.text
    assert "CML No." in printed.text
    assert "7400046912" in printed.text


def test_quotation_has_no_batch_numbers_endpoint(client):
    quote, _ = _quotation_with_items(client)
    resp = client.put(f"/api/quotations/{quote['id']}/batch-numbers", json={"Inline ISI 12/16": "B-001"})
    assert resp.status_code in (404, 405)


def test_authorized_dealer_badge_follows_the_picked_manufacturing_company(client):
    company = create_manufacturing_company("Basant Agrotech India Limited")
    quote, _ = _quotation_with_items(client, manufacturing_company_id=company["id"])
    assert quote["manufacturing_company_id"] == company["id"]

    printed = client.get(f"/api/quotations/{quote['id']}/print")
    assert "AUTHORIZED DEALER" in printed.text
    assert "Basant Agrotech India Limited" in printed.text

    invoice_id = client.post(f"/api/quotations/{quote['id']}/convert-to-invoice").json()["invoice_id"]
    invoice_printed = client.get(f"/api/invoices/{invoice_id}/print")
    assert "AUTHORIZED DEALER" in invoice_printed.text
    assert "Basant Agrotech India Limited" in invoice_printed.text


def test_invoice_batch_numbers_derive_from_real_per_item_batches(client):
    quote, _ = _quotation_with_items(client)
    invoice_id = client.post(f"/api/quotations/{quote['id']}/convert-to-invoice").json()["invoice_id"]
    invoice = client.get(f"/api/invoices/{invoice_id}").json()

    inline_item = next(i for i in invoice["items"] if i["description"] == "Inline ISI 12/16")
    assert inline_item["cml_no"] == "7400046912"
    assert inline_item["section"] == "fixed_cost"

    pipe63_item = next(i for i in invoice["items"] if i["description"] == "PVC Pipe 63mm")

    client.put(f"/api/invoices/{invoice['id']}/items/{inline_item['id']}/batch", json={"batch_no": "B-100"})
    client.put(f"/api/invoices/{invoice['id']}/items/{pipe63_item['id']}/batch", json={"batch_no": "B-200", "cml_no": "CML-63"})

    printed = client.get(f"/api/invoices/{invoice['id']}/print")
    assert printed.status_code == 200
    assert "Batch No. Inline ISI 12/16" in printed.text
    assert "B-100" in printed.text
    assert "Batch No. PVC Pipe 63mm" in printed.text
    assert "B-200" in printed.text
    assert "CML-63" in printed.text
    # A fitting item never gets its own batch line on the invoice either.
    assert "Batch No. Grommet" not in printed.text


def test_invoice_shows_more_than_one_batch_number_for_the_same_item_type(client):
    """The actual point of "more than one batch number" -- two separate
    invoice lines under the same description, delivered from two
    different real stock batches, both show up rather than one silently
    winning."""
    farmer = client.post("/api/farmers", json={"name": "Two Batch Farmer", "mobile": "9444444444"}).json()
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "date": "2026-09-19",
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [
                {"description": "PVC Pipe 63mm", "quantity": 50, "unit": "Mtr.", "rate_paise": 9000, "section": "fixed_cost"},
                {"description": "PVC Pipe 63mm", "quantity": 30, "unit": "Mtr.", "rate_paise": 9000, "section": "fixed_cost"},
            ],
        },
    ).json()
    invoice_id = client.post(f"/api/quotations/{quote['id']}/convert-to-invoice").json()["invoice_id"]
    invoice = client.get(f"/api/invoices/{invoice_id}").json()
    items = [i for i in invoice["items"] if i["description"] == "PVC Pipe 63mm"]
    assert len(items) == 2
    client.put(f"/api/invoices/{invoice['id']}/items/{items[0]['id']}/batch", json={"batch_no": "B-A"})
    client.put(f"/api/invoices/{invoice['id']}/items/{items[1]['id']}/batch", json={"batch_no": "B-B"})

    printed = client.get(f"/api/invoices/{invoice['id']}/print")
    assert "B-A/B-B" in printed.text


def test_settings_hsn_and_jurisdiction_print_when_set(client):
    client.put("/api/settings", json={"hsn_code": "8424", "jurisdiction": "JAMNER"})
    quote, _ = _quotation_with_items(client)
    printed = client.get(f"/api/quotations/{quote['id']}/print")
    assert "8424" in printed.text
    assert "Subject to JAMNER jurisdiction" in printed.text
