"""Farmer-centric list (GET /api/farmers/directory) -- the reference
app's own शेतकरी यादी screen: village/taluka/district names resolved,
document count, and quotation/invoice status for the filter tabs.
"""


def test_directory_row_shape_and_counts(client):
    farmer = client.post("/api/farmers", json={"name": "Test Farmer Directory", "mobile": "9998887776"}).json()

    rows = client.get("/api/farmers/directory").json()
    row = next(r for r in rows if r["id"] == farmer["id"])

    assert row["name"] == "Test Farmer Directory"
    assert row["mobile"] == "9998887776"
    assert row["quotation_count"] == 0
    assert row["invoice_count"] == 0
    assert row["document_count"] == 0
    assert row["has_quotation"] is False
    assert row["has_invoice"] is False


def test_directory_search_matches_name_and_mobile(client):
    client.post("/api/farmers", json={"name": "Searchable Unique Name", "mobile": "9112233445"})

    by_name = client.get("/api/farmers/directory", params={"search": "Searchable Unique"}).json()
    assert len(by_name) == 1
    assert by_name[0]["name"] == "Searchable Unique Name"

    by_mobile = client.get("/api/farmers/directory", params={"search": "9112233445"}).json()
    assert len(by_mobile) == 1
    assert by_mobile[0]["mobile"] == "9112233445"
