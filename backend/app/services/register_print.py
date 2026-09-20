"""Browser Print-to-PDF views for the Purchase Register (Parishisht 5(अ)),
Sales Register (Parishisht ड) and Stock Book -- same pattern as
print_templates.py/papers.py (the browser's own Print/Save-as-PDF, never
a server-side PDF library), rendering exactly the figures
app/services/ledger.py already computes live for the on-screen registers.

Purchase and Sales are laid out one page per financial-year month,
matching the real government Parishisht 5(अ)/ड forms exactly (title,
तालुका/जिल्हा/वितरकाचे नाव header fields, a month banner reading
"{month} निरंकर" when there's nothing that month, Devanagari row
numbers padded to a minimum of eleven rows the way the government form
itself does) -- this is a deliberately closer replica than the previous
single-page-per-year English layout, built directly against an actual
Parishisht ड PDF the shop owner supplied as the reference. Stock Book has
no such government form (see REFERENCE_ANALYSIS.md section 9) and stays
a single Marathi-labelled page.
"""
from __future__ import annotations

import calendar

from app.services.ledger import MONTH_NAMES_MR, fy_calendar_year

REGISTER_PRINT_CSS = """
@page { size: A4 landscape; margin: 10mm; }
body { font-family: 'Noto Sans', Arial, sans-serif; font-size: 10px; color: #1a1a1a; }
.month-page { page-break-after: always; }
.month-page:last-child { page-break-after: auto; }
.annexure-label { text-align: right; font-weight: bold; font-size: 13px; margin-bottom: 2px; }
h1 { text-align: center; font-size: 13px; margin: 2px 0 8px; font-weight: bold; }
.header-fields { font-size: 11px; margin: 3px 0; }
.header-fields span { margin-right: 28px; }
.month-banner { text-align: center; font-weight: bold; font-size: 12px; margin: 8px 0; }
table { width: 100%; border-collapse: collapse; margin-top: 6px; }
th, td { border: 1px solid #666; padding: 3px 4px; font-size: 8.5px; text-align: center; }
th { background: #f0f0f0; font-weight: bold; }
td.text-cell { text-align: left; }
.total-row td { font-weight: bold; background: #f7f7f7; }
.section-title { font-weight: bold; background: #f7f7f7; text-align: left; padding: 4px 6px; font-size: 11px; margin-top: 10px; }
.nil { color: #999; font-style: italic; }
.no-print { display: none; }
@media screen { body { max-width: 297mm; margin: 12px auto; } .month-page { border: 1px solid #ddd; padding: 10mm; margin-bottom: 14px; }
  .no-print { display: block; margin-bottom: 12px; } }
.btn { padding: 6px 14px; margin-right: 6px; border: 1px solid #0a7; background: #0a7; color: #fff;
  border-radius: 4px; cursor: pointer; font-size: 13px; }
"""

# Padding every month's table out to this many rows (blank rows below any
# real data) matches the reference Parishisht ड PDF exactly -- an April
# with zero sales still printed eleven numbered rows, all empty.
_MIN_PADDED_ROWS = 11

_DEVANAGARI_DIGITS = "०१२३४५६७८९"


def _mr_num(n: int) -> str:
    return "".join(_DEVANAGARI_DIGITS[int(d)] for d in str(n))


def _num(v: float) -> str:
    if not v:
        return "-"
    return f"{v:g}"


def _rupees(paise: int) -> str:
    return f"{paise / 100:,.2f}"


def _month_date_range(financial_year: str, month: int) -> str:
    year = fy_calendar_year(financial_year, month)
    last_day = calendar.monthrange(year, month)[1]
    return f"दि. 01/{month:02d}/{year} ते {last_day:02d}/{month:02d}/{year}"


def _page(title: str, body: str) -> str:
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>{title}</title>
<style>{REGISTER_PRINT_CSS}</style></head><body>
<div class="no-print"><button class="btn" onclick="window.print()">Print</button></div>
{body}
</body></html>"""


def _header_fields(shop_name: str | None, company_name: str | None, extra: str = "") -> str:
    # तालुका/जिल्हा stay blank -- a register spans many farmers across
    # different villages/talukas (see the गाव/तालुका columns per row
    # below), so there's no single honest value for these top-level
    # fields the way there is for "वितरकाचे नाव" (this shop's own name).
    return f"""<div class="header-fields"><span>तालुका :-</span><span>जिल्हा :-</span><span>वितरकाचे नाव :- {shop_name or ''}</span></div>
<div class="header-fields">प्राधिकृत केलेल्या सूक्ष्म सिंचन कंपनीचे नाव :- {company_name or ''}{extra}</div>"""


def render_sales_register(reg: dict, shop_name: str | None = None) -> str:
    cats = reg["categories"]
    col_header = "".join(
        f"<th>वितरीत केलेले<br>{c['label_mr']}<br>{c['unit_mr']}</th>" for c in cats
    )
    n_cols = 9 + len(cats)

    pages = []
    for m in reg["months"]:
        month_mr = MONTH_NAMES_MR[m["month"]]
        rows_html = ""
        for i, r in enumerate(m["rows"], start=1):
            rows_html += (
                f"<tr><td>{_mr_num(i)}</td>"
                f"<td class='text-cell'>{r['scheme_name_mr']}</td>"
                f"<td class='text-cell'>{r['farmer_name']}</td>"
                f"<td class='text-cell'>{r['village_mr']}</td>"
                f"<td class='text-cell'>{r['taluka_mr']}</td>"
                f"<td>{_num(r['irrigation_area_ha'])}</td>"
                f"<td>{r['invoice_number']}</td>"
                f"<td>{r['bill_date']}</td>"
                f"<td>{_rupees(r['bill_amount_paise'])}</td>"
                + "".join(f"<td>{_num(r['quantities'][c['code']])}</td>" for c in cats)
                + "</tr>"
            )
        for i in range(len(m["rows"]) + 1, _MIN_PADDED_ROWS + 1):
            rows_html += f"<tr><td>{_mr_num(i)}</td>" + "<td>&nbsp;</td>" * (n_cols - 1) + "</tr>"

        month_banner = f'<div class="month-banner">{month_mr} निरंकर</div>' if m["is_nil"] else ""

        pages.append(f"""<section class="month-page">
<div class="annexure-label">परिशिष्ट ड</div>
<h1>सूक्ष्म सिंचन योजनेअंतर्गत {reg['financial_year']} मध्ये शेतकरी निहाय विक्री केलेल्या सूक्ष्म सिंचन संच घटकांचा महिनावार तपशील</h1>
{_header_fields(shop_name, None)}
<div class="header-fields">महिना :- {month_mr}</div>
{month_banner}
<table>
<thead><tr>
<th>अ.<br>क्र.</th>
<th>योजनेचे नाव</th>
<th>शेतकऱ्याचे नाव</th>
<th>गाव</th>
<th>तालुका</th>
<th>सूक्ष्म सिंचनाखालील<br>क्षेत्र</th>
<th>बिल क्रमांक</th>
<th>तारीख</th>
<th>बिल रक्कम</th>
{col_header}
</tr></thead>
<tbody>{rows_html}
<tr class="total-row"><td colspan="8" class="text-cell">TOTAL SALES</td><td>{_rupees(m['total_sales_amount_paise'])}</td>{'<td></td>' * len(cats)}</tr>
</tbody>
</table>
</section>""")

    return _page(f"परिशिष्ट ड — {reg['financial_year']}", "".join(pages))


def render_purchase_register(
    reg: dict,
    shop_name: str | None = None,
    shop_address: str | None = None,
    shop_gstin: str | None = None,
) -> str:
    # Header fields, row/column layout, the "OPNING BALANCE" row (its
    # exact spelling, not a typo fixed here) and the final row reading
    # "एकूण" (a plain sum of this month's own receipts -- see
    # ledger.py's `receipts`, not the running `closing` balance this
    # used to show here) all match a real Parishisht 5(अ) Excel workbook
    # the shop owner supplied as the reference (see TEST_REPORT.md's
    # register-format entry) -- this is a different, more detailed
    # header than Parishisht ड's own (render_sales_register, above),
    # which is why it isn't built from the shared _header_fields helper.
    cats = reg["categories"]
    col_header = "".join(
        f"<th>प्राप्त झालेले<br>{c['label_mr']}<br>{c['unit_mr']}</th>" for c in cats
    )
    n_cols = 5 + len(cats)
    company_name = reg.get("company_name") or ""
    company_gstin = reg.get("company_gstin") or ""

    pages = []
    for m in reg["months"]:
        month_mr = MONTH_NAMES_MR[m["month"]]
        opening_row = (
            "<tr><td colspan='5' class='text-cell'>OPNING BALANCE</td>"
            + "".join(f"<td>{_num(m['opening'].get(c['code'], 0))}</td>" for c in cats)
            + "</tr>"
        )
        rows_html = ""
        for i, b in enumerate(m["bills"], start=1):
            rows_html += (
                f"<tr><td>{_mr_num(i)}</td>"
                f"<td class='text-cell'>{company_name}</td>"
                f"<td>{company_gstin}</td>"
                f"<td>{b['bill_no']}</td>"
                f"<td>{b['bill_date']}</td>"
                + "".join(f"<td>{_num(b['quantities'][c['code']])}</td>" for c in cats)
                + "</tr>"
            )
        for i in range(len(m["bills"]) + 1, _MIN_PADDED_ROWS + 1):
            rows_html += f"<tr><td>{_mr_num(i)}</td>" + "<td>&nbsp;</td>" * (n_cols - 1) + "</tr>"

        month_banner = f'<div class="month-banner">{month_mr} निरंकर</div>' if m["is_nil"] else ""
        gstr3b = m.get("gstr3b_filed_on") or ""
        gstr1 = m.get("gstr1_filed_on") or ""

        pages.append(f"""<section class="month-page">
<div class="annexure-label">परिशिष्ट ५ (अ)</div>
<h1>सूक्ष्म सिंचन योजनेअंतर्गत {reg['financial_year']} मध्ये कंपनीकडून प्राप्त झालेल्या सूक्ष्म सिंचन संच घटकांचा महिनावार तपशील</h1>
<div class="header-fields">वितरकाचे नाव व पत्ता :- {shop_name or ''}{f', {shop_address}' if shop_address else ''}</div>
<div class="header-fields">वितरकाचे जिएसटी क्र.:- {shop_gstin or ''}</div>
<div class="header-fields">प्राधिकृत केलेल्या सूक्ष्म सिंचन कंपनीचे नाव :- {company_name}{f' <span>जीएसटी क्रमांक :- {company_gstin}</span>' if company_gstin else ''}</div>
<div class="header-fields">महिना /तिमाही :- {month_mr}</div>
<div class="header-fields">जिएसटीआर ३ बी फाईल केल्याची दि. :- {gstr3b}</div>
<div class="header-fields">जिएसटीआर १ फाईल केल्याची दि. :- {gstr1}</div>
<div class="header-fields">{_month_date_range(reg['financial_year'], m['month'])}</div>
{month_banner}
<table>
<thead><tr>
<th>अ.<br>क्र.</th>
<th>कंपनीचे नाव</th>
<th>जिएसटी क्र.</th>
<th>बिल क्रमांक</th>
<th>बिल तारीख</th>
{col_header}
</tr></thead>
<tbody>
{opening_row}
{rows_html}
<tr class="total-row"><td colspan="5" class="text-cell">एकूण</td>{"".join(f"<td>{_num(m['receipts'][c['code']])}</td>" for c in cats)}</tr>
</tbody>
</table>
</section>""")

    return _page(f"परिशिष्ट ५ (अ) — {reg['financial_year']}", "".join(pages))


def render_stock_book(reg: dict) -> str:
    cats = reg["categories"]
    header = "".join(f"<th>{c['label_mr']}<br>{c['unit_mr']}</th>" for c in cats)

    def qty_row(label: str, values: dict) -> str:
        return (
            f"<tr><td class='text-cell'>{label}</td>"
            + "".join(f"<td>{_num(values.get(c['code'], 0))}</td>" for c in cats)
            + "</tr>"
        )

    purchase_rows = "".join(
        f"<tr><td>{b['bill_no']}</td><td>{b['bill_date']}</td>"
        + "".join(f"<td>{_num(b['quantities'][c['code']])}</td>" for c in cats)
        + "</tr>"
        for b in reg["purchase_bills"]
    )
    sales_rows = "".join(
        f"<tr><td>{s['invoice_number']}</td><td>{s['bill_date']}</td><td class='text-cell'>{s['farmer_name']}</td>"
        + "".join(f"<td>{_num(s['quantities'][c['code']])}</td>" for c in cats)
        + "</tr>"
        for s in reg["sales_bills"]
    )

    body = f"""<section class="month-page">
<h1>साठा नोंदवही</h1>
<div class="header-fields">प्राधिकृत केलेल्या सूक्ष्म सिंचन कंपनीचे नाव :- {reg.get('company_name') or ''} &nbsp;&nbsp; आर्थिक वर्ष :- {reg['financial_year']}</div>
<table><thead><tr><th>शिल्लक</th>{header}</tr></thead><tbody>
{qty_row("सुरुवातीची शिल्लक", reg["opening_balances"])}
{qty_row("अंतिम शिल्लक (सुरुवातीची + खरेदी - विक्री, थेट गणना)", reg["closing_balances"])}
</tbody></table>
<div class="section-title">आवक माल — खरेदी</div>
<table><thead><tr><th>बिल क्रमांक</th><th>तारीख</th>{header}</tr></thead>
<tbody>{purchase_rows or '<tr><td colspan="' + str(len(cats) + 2) + '" class="nil">या वर्षी कोणतीही खरेदी नाही.</td></tr>'}</tbody></table>
<div class="section-title">जावक माल — विक्री</div>
<table><thead><tr><th>बिल क्रमांक</th><th>तारीख</th><th>शेतकऱ्याचे नाव</th>{header}</tr></thead>
<tbody>{sales_rows or '<tr><td colspan="' + str(len(cats) + 3) + '" class="nil">या वर्षी कोणतीही विक्री नाही.</td></tr>'}</tbody></table>
</section>"""
    return _page(f"साठा नोंदवही — {reg['financial_year']}", body)
