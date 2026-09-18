"""Browser Print-to-PDF views for the Purchase Register (Annexure 5A),
Sales Register (Annexure D) and Stock Book -- same pattern as
print_templates.py/papers.py (the browser's own Print/Save-as-PDF, never
a server-side PDF library), rendering exactly the figures
app/services/ledger.py already computes live for the on-screen registers.
"""
from __future__ import annotations

REGISTER_PRINT_CSS = """
@page { size: A4 landscape; margin: 10mm; }
body { font-family: 'Noto Sans', Arial, sans-serif; font-size: 10px; color: #1a1a1a; }
h1 { text-align: center; font-size: 16px; margin: 2px 0; }
.subtitle { text-align: center; font-size: 11px; color: #444; margin-bottom: 10px; }
table { width: 100%; border-collapse: collapse; margin-top: 8px; }
th, td { border: 1px solid #999; padding: 3px 4px; font-size: 9px; text-align: right; }
th { background: #f0f0f0; text-align: center; }
td:first-child, th:first-child { text-align: left; }
.nil { color: #999; font-style: italic; }
.section-title { font-weight: bold; background: #f7f7f7; text-align: left; padding: 4px 6px; font-size: 11px; }
.no-print { display: none; }
@media screen { body { max-width: 297mm; margin: 12px auto; border: 1px solid #ddd; padding: 10mm; }
  .no-print { display: block; margin-bottom: 12px; } }
.btn { padding: 6px 14px; margin-right: 6px; border: 1px solid #0a7; background: #0a7; color: #fff;
  border-radius: 4px; cursor: pointer; font-size: 13px; }
"""


def _num(v: float) -> str:
    if not v:
        return "-"
    return f"{v:g}"


def _page(title: str, body: str) -> str:
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>{title}</title>
<style>{REGISTER_PRINT_CSS}</style></head><body>
<div class="no-print"><button class="btn" onclick="window.print()">Print</button></div>
{body}
</body></html>"""


def render_purchase_register(reg: dict) -> str:
    cats = reg["categories"]
    header = "".join(f"<th>{c['label']}<br>{c['unit']}</th>" for c in cats)

    month_rows = ""
    bill_rows = ""
    for m in reg["months"]:
        month_rows += (
            f"<tr><td>{m['name_en']} {m['calendar_year']}</td>"
            f"<td>{'Nil' if m['is_nil'] else len(m['bills'])}</td>"
            + "".join(f"<td>{_num(m['closing'][c['code']])}</td>" for c in cats)
            + "</tr>"
        )
        for b in m["bills"]:
            bill_rows += (
                f"<tr><td>{m['name_en']} · {b['bill_no']}</td><td>{b['bill_date']}</td>"
                + "".join(f"<td>{_num(b['quantities'][c['code']])}</td>" for c in cats)
                + "</tr>"
            )

    body = f"""<h1>ANNEXURE 5(A) — PURCHASE REGISTER</h1>
<div class="subtitle">{reg.get('company_name') or ''} · FY {reg['financial_year']}</div>
<div class="section-title">Monthly closing balance (opening + received) per component</div>
<table><thead><tr><th>Month</th><th>Bills</th>{header}</tr></thead>
<tbody>{month_rows}</tbody></table>
<div class="section-title">Bills received</div>
<table><thead><tr><th>Bill</th><th>Date</th>{header}</tr></thead>
<tbody>{bill_rows or '<tr><td colspan="' + str(len(cats) + 2) + '" class="nil">No bills this year.</td></tr>'}</tbody></table>
"""
    return _page(f"Purchase Register — {reg['financial_year']}", body)


def render_sales_register(reg: dict) -> str:
    cats = reg["categories"]
    header = "".join(f"<th>{c['label']}<br>{c['unit']}</th>" for c in cats)

    month_rows = ""
    invoice_rows = ""
    for m in reg["months"]:
        month_rows += (
            f"<tr><td>{m['name_en']} {m['calendar_year']}</td>"
            f"<td>{'Nil' if m['is_nil'] else len(m['rows'])}</td>"
            f"<td>{m['sales_amount_paise'] / 100:,.2f}</td>"
            f"<td>{m['total_sales_amount_paise'] / 100:,.2f}</td>"
            + "".join(f"<td>{_num(m['sales_qty'][c['code']])}</td>" for c in cats)
            + "</tr>"
        )
        for r in m["rows"]:
            invoice_rows += (
                f"<tr><td>{r['invoice_number']}</td><td>{r['bill_date']}</td><td>{r['farmer_name']}</td>"
                f"<td>{r['village_en']}</td><td>{r['bill_amount_paise'] / 100:,.2f}</td>"
                + "".join(f"<td>{_num(r['quantities'][c['code']])}</td>" for c in cats)
                + "</tr>"
            )

    body = f"""<h1>ANNEXURE D — SALES REGISTER</h1>
<div class="subtitle">FY {reg['financial_year']}</div>
<div class="section-title">Monthly sales (TOTAL SALES is year-to-date, starts nil every April)</div>
<table><thead><tr><th>Month</th><th>Invoices</th><th>Sales ₹</th><th>Total Sales ₹</th>{header}</tr></thead>
<tbody>{month_rows}</tbody></table>
<div class="section-title">Invoices</div>
<table><thead><tr><th>Invoice</th><th>Date</th><th>Farmer</th><th>Village</th><th>Amount ₹</th>{header}</tr></thead>
<tbody>{invoice_rows or '<tr><td colspan="' + str(len(cats) + 5) + '" class="nil">No invoices this year.</td></tr>'}</tbody></table>
"""
    return _page(f"Sales Register — {reg['financial_year']}", body)


def render_stock_book(reg: dict) -> str:
    cats = reg["categories"]
    header = "".join(f"<th>{c['label']}<br>{c['unit']}</th>" for c in cats)

    def qty_row(label: str, values: dict) -> str:
        return f"<tr><td>{label}</td>" + "".join(f"<td>{_num(values.get(c['code'], 0))}</td>" for c in cats) + "</tr>"

    purchase_rows = "".join(
        f"<tr><td>{b['bill_no']}</td><td>{b['bill_date']}</td>"
        + "".join(f"<td>{_num(b['quantities'][c['code']])}</td>" for c in cats)
        + "</tr>"
        for b in reg["purchase_bills"]
    )
    sales_rows = "".join(
        f"<tr><td>{s['invoice_number']}</td><td>{s['bill_date']}</td><td>{s['farmer_name']}</td>"
        + "".join(f"<td>{_num(s['quantities'][c['code']])}</td>" for c in cats)
        + "</tr>"
        for s in reg["sales_bills"]
    )

    body = f"""<h1>STOCK BOOK</h1>
<div class="subtitle">{reg.get('company_name') or ''} · FY {reg['financial_year']}</div>
<table><thead><tr><th>Balance</th>{header}</tr></thead>
<tbody>
{qty_row("Opening balance", reg["opening_balances"])}
{qty_row("Closing balance (opening + purchased - sold, live)", reg["closing_balances"])}
</tbody></table>
<div class="section-title">Purchases (goods in)</div>
<table><thead><tr><th>Bill</th><th>Date</th>{header}</tr></thead>
<tbody>{purchase_rows or '<tr><td colspan="' + str(len(cats) + 2) + '" class="nil">No purchases this year.</td></tr>'}</tbody></table>
<div class="section-title">Sales (goods out)</div>
<table><thead><tr><th>Invoice</th><th>Date</th><th>Farmer</th>{header}</tr></thead>
<tbody>{sales_rows or '<tr><td colspan="' + str(len(cats) + 3) + '" class="nil">No sales this year.</td></tr>'}</tbody></table>
"""
    return _page(f"Stock Book — {reg['financial_year']}", body)
