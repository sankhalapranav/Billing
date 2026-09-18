"""CSV export/import for the Purchase Register, Sales Register and Stock
Book (services/register_csv.py). Export reuses the exact same
ledger.py figures already shown on screen / printed; only Purchase
supports import, at the category-quantity level the register itself
tracks, never priced items.
"""
import csv
import io

from tests.test_ledger import FY, _company, _purchase, _supplier

CSV_FY = "2097-98"


def test_purchase_register_csv_export_matches_the_register(client):
    supplier_id = _supplier(client)
    company_id = _company(client)
    _purchase(client, supplier_id, company_id, "CSV-P-1", "2099-04-10", {"pvc_pipe": 12}, financial_year=FY)

    resp = client.get(f"/api/purchases/annexure-5a/csv?company_id={company_id}&financial_year={FY}")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")

    rows = list(csv.DictReader(io.StringIO(resp.text)))
    assert len(rows) == 1
    assert rows[0]["bill_no"] == "CSV-P-1"
    assert rows[0]["bill_date"] == "2099-04-10"
    assert rows[0]["supplier"]  # a real supplier name, not blank
    assert float(rows[0]["pvc_pipe"]) == 12


def test_sales_register_csv_export_has_a_header_row(client):
    resp = client.get(f"/api/sales/annexure-d/csv?financial_year={FY}")
    assert resp.status_code == 200
    rows = list(csv.DictReader(io.StringIO(resp.text)))
    # No sales fixture needed here -- just confirms the endpoint/columns
    # exist and match what render_sales_register_csv promises.
    assert rows == [] or "invoice_number" in rows[0]
    header = resp.text.splitlines()[0]
    assert "invoice_number" in header and "farmer_name" in header


def test_stock_book_csv_export_has_opening_and_closing_rows(client):
    company_id = _company(client)
    resp = client.get(f"/api/stock/book/csv?company_id={company_id}&financial_year={FY}")
    assert resp.status_code == 200
    rows = list(csv.DictReader(io.StringIO(resp.text)))
    assert [r["balance"] for r in rows] == ["Opening balance", "Closing balance"]


def test_purchase_import_creates_bills_from_csv(client):
    supplier_id = _supplier(client)
    company_id = _company(client)

    csv_content = "bill_no,bill_date,pvc_pipe,lateral\nIMP-1,2099-05-01,10,5\nIMP-2,2099-06-01,7,0\n"
    resp = client.post(
        f"/api/purchases/annexure-5a/import?company_id={company_id}&supplier_id={supplier_id}&financial_year={CSV_FY}",
        files={"file": ("bills.csv", csv_content, "text/csv")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body == {"created": 2, "skipped_duplicates": 0, "total_rows": 2}

    reg = client.get(f"/api/purchases/annexure-5a?company_id={company_id}&financial_year={CSV_FY}").json()
    bill_nos = {b["bill_no"] for m in reg["months"] for b in m["bills"]}
    assert {"IMP-1", "IMP-2"} <= bill_nos
    may = next(m for m in reg["months"] if m["name_en"] == "May")
    imp1 = next(b for b in may["bills"] if b["bill_no"] == "IMP-1")
    assert imp1["quantities"]["pvc_pipe"] == 10
    assert imp1["quantities"]["lateral"] == 5


def test_purchase_import_skips_bill_numbers_already_on_file(client):
    supplier_id = _supplier(client)
    company_id = _company(client)
    _purchase(client, supplier_id, company_id, "DUP-1", "2099-04-10", {"pvc_pipe": 3}, financial_year=CSV_FY)

    csv_content = "bill_no,bill_date,pvc_pipe\nDUP-1,2099-04-10,999\nNEW-1,2099-04-11,4\n"
    resp = client.post(
        f"/api/purchases/annexure-5a/import?company_id={company_id}&supplier_id={supplier_id}&financial_year={CSV_FY}",
        files={"file": ("bills.csv", csv_content, "text/csv")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body == {"created": 1, "skipped_duplicates": 1, "total_rows": 2}

    # And the already-on-file bill's real quantity was never overwritten
    # by the CSV's (deliberately wrong) 999 -- import only ever adds new
    # bills, it never edits an existing one.
    reg = client.get(f"/api/purchases/annexure-5a?company_id={company_id}&financial_year={CSV_FY}").json()
    april = next(m for m in reg["months"] if m["name_en"] == "April")
    dup = next(b for b in april["bills"] if b["bill_no"] == "DUP-1")
    assert dup["quantities"]["pvc_pipe"] == 3


def test_purchase_import_rejects_missing_columns(client):
    supplier_id = _supplier(client)
    company_id = _company(client)
    resp = client.post(
        f"/api/purchases/annexure-5a/import?company_id={company_id}&supplier_id={supplier_id}",
        files={"file": ("bills.csv", "not,the,right,columns\n1,2,3,4\n", "text/csv")},
    )
    assert resp.status_code == 400
    assert "bill_no" in resp.json()["detail"]


def test_purchase_import_rejects_non_numeric_quantity(client):
    supplier_id = _supplier(client)
    company_id = _company(client)
    resp = client.post(
        f"/api/purchases/annexure-5a/import?company_id={company_id}&supplier_id={supplier_id}",
        files={"file": ("bills.csv", "bill_no,bill_date,pvc_pipe\nBAD-1,2099-04-01,not-a-number\n", "text/csv")},
    )
    assert resp.status_code == 400
    assert "Row 2" in resp.json()["detail"]


def test_purchase_import_rejects_unknown_supplier(client):
    company_id = _company(client)
    resp = client.post(
        f"/api/purchases/annexure-5a/import?company_id={company_id}&supplier_id=999999",
        files={"file": ("bills.csv", "bill_no,bill_date\nX-1,2099-04-01\n", "text/csv")},
    )
    assert resp.status_code == 404
