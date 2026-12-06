"""Tally-compatible XML export -- the reference app's own Tally Export
screen. Produces an <ENVELOPE> of <VOUCHER> entries Tally's own
"Import Data" (Gateway of Tally > Import Data > Vouchers) can read
directly: one Sales voucher per Invoice, one Purchase voucher per
Purchase, and one Receipt/Payment voucher per Voucher row, each with
balanced ALLLEDGERENTRIES.LIST debit/credit pairs. GST is split the
same way GST Summary (app/routers/reports.py::gst_summary) already
does -- Invoice already carries its own CGST/SGST, Purchase only a
combined gst_pct per line, split evenly.
"""
from xml.sax.saxutils import escape


def _rupees(paise: int) -> str:
    return f"{paise / 100:.2f}"


def _ledger_entry(ledger_name: str, amount_rupees: str, is_deemed_positive: bool) -> str:
    return (
        "<ALLLEDGERENTRIES.LIST>"
        f"<LEDGERNAME>{escape(ledger_name)}</LEDGERNAME>"
        f"<ISDEEMEDPOSITIVE>{'Yes' if is_deemed_positive else 'No'}</ISDEEMEDPOSITIVE>"
        f"<AMOUNT>{amount_rupees}</AMOUNT>"
        "</ALLLEDGERENTRIES.LIST>"
    )


def _tally_date(iso_date: str) -> str:
    """2026-04-10 -> 20260410, Tally's own <DATE> format."""
    return iso_date.replace("-", "")


def _sales_voucher(invoice, farmer_name: str) -> str:
    entries = [_ledger_entry(farmer_name, f"-{_rupees(invoice.total_paise)}", True)]
    entries.append(_ledger_entry("Sales Account", _rupees(invoice.subtotal_paise), False))
    if invoice.cgst_paise:
        entries.append(_ledger_entry("CGST", _rupees(invoice.cgst_paise), False))
    if invoice.sgst_paise:
        entries.append(_ledger_entry("SGST", _rupees(invoice.sgst_paise), False))
    return (
        '<VOUCHER VCHTYPE="Sales" ACTION="Create">'
        f"<DATE>{_tally_date(invoice.date)}</DATE>"
        "<VOUCHERTYPENAME>Sales</VOUCHERTYPENAME>"
        f"<VOUCHERNUMBER>{escape(invoice.invoice_number)}</VOUCHERNUMBER>"
        f"<PARTYLEDGERNAME>{escape(farmer_name)}</PARTYLEDGERNAME>"
        f"{''.join(entries)}"
        "</VOUCHER>"
    )


def _purchase_voucher(purchase, supplier_name: str, taxable_paise: int, cgst_paise: int, sgst_paise: int) -> str:
    entries = [_ledger_entry(supplier_name, f"-{_rupees(purchase.total_paise)}", False)]
    entries.append(_ledger_entry("Purchase Account", _rupees(taxable_paise), True))
    if cgst_paise:
        entries.append(_ledger_entry("CGST", _rupees(cgst_paise), True))
    if sgst_paise:
        entries.append(_ledger_entry("SGST", _rupees(sgst_paise), True))
    return (
        '<VOUCHER VCHTYPE="Purchase" ACTION="Create">'
        f"<DATE>{_tally_date(purchase.bill_date)}</DATE>"
        "<VOUCHERTYPENAME>Purchase</VOUCHERTYPENAME>"
        f"<VOUCHERNUMBER>{escape(purchase.bill_no)}</VOUCHERNUMBER>"
        f"<PARTYLEDGERNAME>{escape(supplier_name)}</PARTYLEDGERNAME>"
        f"{''.join(entries)}"
        "</VOUCHER>"
    )


def _voucher_entry(voucher) -> str:
    is_receipt = voucher.voucher_type == "receipt"
    vch_type = "Receipt" if is_receipt else "Payment"
    cash_bank_ledger = "Cash" if voucher.payment_mode == "Cash" else "Bank Account"
    entries = [
        _ledger_entry(cash_bank_ledger, _rupees(voucher.amount_paise), is_receipt),
        _ledger_entry(voucher.party_name, f"{'-' if is_receipt else ''}{_rupees(voucher.amount_paise)}", not is_receipt),
    ]
    return (
        f'<VOUCHER VCHTYPE="{vch_type}" ACTION="Create">'
        f"<DATE>{_tally_date(voucher.date)}</DATE>"
        f"<VOUCHERTYPENAME>{vch_type}</VOUCHERTYPENAME>"
        f"<VOUCHERNUMBER>{escape(voucher.voucher_number)}</VOUCHERNUMBER>"
        f"<PARTYLEDGERNAME>{escape(voucher.party_name)}</PARTYLEDGERNAME>"
        f"{''.join(entries)}"
        "</VOUCHER>"
    )


def render_tally_export(invoices_with_farmer, purchases_with_supplier_and_gst, vouchers, company_name: str) -> str:
    messages = []
    for invoice, farmer_name in invoices_with_farmer:
        messages.append(_sales_voucher(invoice, farmer_name))
    for purchase, supplier_name, taxable_paise, cgst_paise, sgst_paise in purchases_with_supplier_and_gst:
        messages.append(_purchase_voucher(purchase, supplier_name, taxable_paise, cgst_paise, sgst_paise))
    for voucher in vouchers:
        messages.append(_voucher_entry(voucher))

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
<HEADER><TALLYREQUEST>Import Data</TALLYREQUEST></HEADER>
<BODY>
<IMPORTDATA>
<REQUESTDESC>
<REPORTNAME>Vouchers</REPORTNAME>
<STATICVARIABLES><SVCURRENTCOMPANY>{escape(company_name)}</SVCURRENTCOMPANY></STATICVARIABLES>
</REQUESTDESC>
<REQUESTDATA>
<TALLYMESSAGE xmlns:UDF="TallyUDF">
{''.join(messages)}
</TALLYMESSAGE>
</REQUESTDATA>
</IMPORTDATA>
</BODY>
</ENVELOPE>"""
