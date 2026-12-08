"""Quotation and Tax Invoice can now carry more than one batch number --
one per distinct main-item description, matching a real pre-printed
dealer Quotation form's own labelled Batch No. lines (Inline, Pipe 63mm,
Pipe 75mm, Filter, ...), never one per fitting/accessory item. Also
covers the new CML No. per line item, carried from Quotation through to
Invoice on convert-to-invoice."""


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


def test_quotation_batch_numbers_endpoint_merges_and_prints(client):
    quote, _ = _quotation_with_items(client)

    resp = client.put(f"/api/quotations/{quote['id']}/batch-numbers", json={"Inline ISI 12/16": "B-001"})
    assert resp.status_code == 200
    assert resp.json()["batch_numbers"]["Inline ISI 12/16"] == "B-001"

    # A second call for a different label doesn't clobber the first.
    resp2 = client.put(f"/api/quotations/{quote['id']}/batch-numbers", json={"PVC Pipe 63mm": "B-002"})
    merged = resp2.json()["batch_numbers"]
    assert merged["Inline ISI 12/16"] == "B-001"
    assert merged["PVC Pipe 63mm"] == "B-002"

    printed = client.get(f"/api/quotations/{quote['id']}/print")
    assert printed.status_code == 200
    assert "Batch No. Inline ISI 12/16" in printed.text
    assert "B-001" in printed.text
    assert "Batch No. PVC Pipe 75mm" in printed.text  # label present even with no value yet
    # Fittings never get a batch line of their own.
    assert "Batch No. Grommet" not in printed.text
    assert "CML No." in printed.text
    assert "7400046912" in printed.text


def test_editing_items_does_not_wipe_saved_batch_numbers(client):
    """A real risk with a generic "save the whole quotation" PUT: if it
    blindly applied whatever batch_numbers the item-editing form happened
    to send (nothing, normally), every ordinary item edit would silently
    erase what was saved via the dedicated batch-numbers endpoint."""
    quote, farmer = _quotation_with_items(client)
    client.put(f"/api/quotations/{quote['id']}/batch-numbers", json={"Inline ISI 12/16": "B-001"})

    update_payload = {
        "farmer_id": farmer["id"],
        "date": "2026-09-19",
        "cgst_pct": 2.5,
        "sgst_pct": 2.5,
        "subsidy_pct": 0,
        "items": [{"description": "Inline ISI 12/16", "quantity": 120, "unit": "Mtr.", "rate_paise": 1250, "section": "fixed_cost"}],
    }
    updated = client.put(f"/api/quotations/{quote['id']}", json=update_payload).json()
    assert updated["batch_numbers"]["Inline ISI 12/16"] == "B-001"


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
