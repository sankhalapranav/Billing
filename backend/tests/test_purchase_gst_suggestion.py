"""Product.gst_pct is a purchase-side GST *suggestion* only -- the real
rate the shop is charged buying a product from a supplier (18% for Pipe
and PVC Fittings, since that's the actual HSN rate; 0/no-suggestion for
everything else). It must never be read anywhere on the sale/quotation
path, which stays at its own flat rate regardless of product -- Pipe and
PVC Fittings purchases are taxed at 18%, but a Quotation/Invoice to the
farmer is a different, lower rate, and must not vary by product.
"""


def test_pipe_and_pvc_fittings_products_default_to_18_percent_purchase_gst(client):
    # Other tests create their own throwaway synthetic products under
    # whatever category happens to be first (often "Pipe", since it's
    # seeded first) -- so this checks the real seeded Pipe sizes by name,
    # not "every product in the category", which those synthetic rows
    # would otherwise pollute.
    categories = client.get("/api/products/categories").json()
    pipe = next(c for c in categories if c["name"] == "Pipe")
    seeded_pipe_sizes = {"90mm X 4 KG", "75mm X 4 KG", "63mm X 4 KG", "50mm X 4 KG"}
    seeded_pipes = [p for p in pipe["products"] if p["size_spec"] in seeded_pipe_sizes]
    assert len(seeded_pipes) == 4
    assert all(p["gst_pct"] == 18.0 for p in seeded_pipes)

    fitting_categories = [c for c in categories if c["section"] == "pvc_fittings"]
    assert fitting_categories, "expected at least one pvc_fittings category to exist"
    for cat in fitting_categories:
        assert all(p["gst_pct"] == 18.0 for p in cat["products"])


def test_other_categories_have_no_purchase_gst_suggestion_by_default(client):
    categories = client.get("/api/products/categories").json()
    lateral = next(c for c in categories if c["name"] == "Lateral")
    assert all(p["gst_pct"] == 0.0 for p in lateral["products"])


def test_product_gst_pct_is_editable(client):
    categories = client.get("/api/products/categories").json()
    pipe_product = next(c for c in categories if c["name"] == "Pipe")["products"][0]

    resp = client.put(
        f"/api/products/{pipe_product['id']}?default_rate_paise={pipe_product['default_rate_paise']}&gst_pct=12.5"
    )
    assert resp.status_code == 200
    assert resp.json()["gst_pct"] == 12.5


def test_quotation_gst_stays_flat_regardless_of_product_category(client):
    """The actual business rule this guards: purchasing Pipe/PVC Fittings
    is taxed at 18%, but selling them (or anything else) to a farmer on a
    Quotation is a single flat rate set on the quotation itself -- never
    varied per line/product, even though Pipe's own gst_pct is 18."""
    farmer = client.post("/api/farmers", json={"name": "GST Flat Rate Farmer", "mobile": "9777777777"}).json()
    categories = client.get("/api/products/categories").json()
    # products[1], not [0] -- another test in this file edits products[0]'s
    # gst_pct, and this shared-client fixture carries that mutation across
    # tests in the same run.
    pipe_product = next(c for c in categories if c["name"] == "Pipe")["products"][1]
    assert pipe_product["gst_pct"] == 18.0  # the purchase-side suggestion, not used below

    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "date": "2026-12-07",
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [
                {
                    "product_id": pipe_product["id"],
                    "description": "Pipe line item",
                    "quantity": 10,
                    "unit": "m",
                    "rate_paise": 10000,
                    "sort_order": 0,
                }
            ],
        },
    ).json()

    # 10 * 10000 = 100000 paise subtotal; flat 2.5%+2.5% = 5%, never 18%.
    assert quote["subtotal_paise"] == 100000
    assert quote["cgst_paise"] == 2500
    assert quote["sgst_paise"] == 2500
    assert quote["grand_total_paise"] == 105000
