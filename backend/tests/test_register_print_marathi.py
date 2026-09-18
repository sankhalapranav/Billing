"""The Purchase Register (Parishisht 5(अ)) and Sales Register (Parishisht
ड) print views were rebuilt to match the real government Marathi form
the shop owner supplied as a reference (परिशिष्ट ड, month-by-month,
"{month} निरंकर" banner on a month with nothing, Devanagari row numbers
padded to eleven rows) -- see services/register_print.py's module
docstring. These tests check the structural claims that reference makes,
not just that *something* renders.
"""
from tests.test_ledger import (
    FY,
    _company,
    _farmer,
    _insert_invoice,
    _product_mapped_to,
    _purchase,
    _scheme_file_for_company,
    _supplier,
)


def test_sales_register_print_has_one_page_per_month_with_marathi_headers(client):
    company_id = _company(client)
    printed = client.get(f"/api/sales/annexure-d/print?company_id={company_id}&financial_year={FY}")
    assert printed.status_code == 200
    text = printed.text

    assert "परिशिष्ट ड" in text
    assert text.count('class="month-page"') == 12  # every FY month gets its own page
    assert "शेतकऱ्याचे नाव" in text
    assert "गाव" in text
    assert "बिल क्रमांक" in text
    assert "वितरीत केलेले" in text
    assert "TOTAL SALES" in text
    # April is always the first page and starts the year nil in a fresh company.
    assert "एप्रिल निरंकर" in text


def test_sales_register_print_row_numbers_are_devanagari_and_padded_to_eleven(client):
    farmer_id = _farmer(client)
    company_id = _company(client)
    product_id = _product_mapped_to("filter")
    scheme_file_id = _scheme_file_for_company(client, farmer_id, company_id)
    _insert_invoice(farmer_id, scheme_file_id, "2099-05-10", "INV-MR-1", product_id, 3)

    printed = client.get(f"/api/sales/annexure-d/print?company_id={company_id}&financial_year={FY}")
    text = printed.text
    assert "INV-MR-1" in text
    # Devanagari 1 and 11 -- the single real row plus blank padding rows,
    # matching the reference PDF's own eleven-row minimum.
    assert "<td>१</td>" in text
    assert "<td>११</td>" in text
    # May (the month the invoice actually falls in) must not show the nil banner.
    assert "मे निरंकर" not in text


def test_sales_register_print_shows_real_farmer_and_scheme_name_not_the_legend(client):
    farmer_id = _farmer(client)
    company_id = _company(client)
    product_id = _product_mapped_to("filter")
    scheme_file_id = _scheme_file_for_company(client, farmer_id, company_id)
    _insert_invoice(farmer_id, scheme_file_id, "2099-06-01", "INV-MR-2", product_id, 1)

    printed = client.get(f"/api/sales/annexure-d/print?company_id={company_id}&financial_year={FY}")
    text = printed.text
    assert "Ledger Test Farmer" in text
    # PoCRA is the scheme _scheme_file_for_company uses.
    assert "नानाजी देशमुख कृषि संजीवनी प्रकल्प" in text


def test_purchase_register_print_has_one_page_per_month_with_marathi_headers(client):
    supplier_id = _supplier(client)
    company_id = _company(client)
    _purchase(client, supplier_id, company_id, "PB-MR-1", "2099-04-15", {"dripper": 9})

    printed = client.get(f"/api/purchases/annexure-5a/print?company_id={company_id}&financial_year={FY}")
    assert printed.status_code == 200
    text = printed.text

    assert "परिशिष्ट ५ (अ)" in text
    assert text.count('class="month-page"') == 12
    assert "बिल क्रमांक" in text
    assert "प्राप्त झालेले" in text
    assert "महिना अखेर शिल्लक" in text
    assert "PB-MR-1" in text
    # April had a real bill -- must not show the nil banner.
    assert "एप्रिल निरंकर" not in text
    # Every other month in a company with only an April bill stays nil.
    assert "मे निरंकर" in text


def test_stock_book_print_uses_marathi_labels(client):
    company_id = _company(client)
    printed = client.get(f"/api/stock/book/print?company_id={company_id}&financial_year={FY}")
    assert printed.status_code == 200
    text = printed.text
    assert "साठा नोंदवही" in text
    assert "सुरुवातीची शिल्लक" in text
    assert "आवक माल" in text
    assert "जावक माल" in text
