"""Server-rendered A4 print views. Plain HTML + print CSS (`@page`, mm
units) so the browser's own Print / Save-as-PDF handles both Print and
PDF from one template — matching how the reference app's own
Preview/Print/PDF buttons behave (Section 23: must actually work, not a
broken popup)."""
from __future__ import annotations

import base64
import mimetypes

from sqlalchemy.orm import Session

from app.db import UPLOAD_DIR
from app.models import (
    Crop,
    DeliveryChallan,
    Farmer,
    LandParcel,
    ManufacturingCompany,
    Quotation,
    Scheme,
    SchemeFile,
    Settings,
)

# Font stack: Calibri first (a real Windows/Office font, present on
# every customer PC this desktop build actually ships to -- see
# build_exe.bat/README) for the clean, roomier look a dealer expects a
# "proper" printed government paper to have, matching the reference
# output this was checked against (see TEST_REPORT.md's papers-styling
# entry). Devanagari text has no glyphs in Calibri at all, so the
# browser/renderer automatically falls through per-character to Noto
# Sans Devanagari for that -- Latin/numerals render in Calibri, Marathi
# text in Noto Sans Devanagari, in the same document, with no extra code
# needed for that split. Arial/sans-serif are the last-resort fallback
# on a machine with neither (e.g. this project's own Linux dev/CI boxes).
PRINT_FONT_STACK = "'Calibri', 'Noto Sans Devanagari', 'Noto Sans', Arial, sans-serif"

# The GST-document accent color -- a muted teal/green, deliberately not
# a loud brand color, since this prints on plain paper (often a shop's
# own letterhead already has its own colors) and needs to still look
# right out of a black-and-white printer: every place it's used also
# carries a border/weight change that reads fine with no color at all.
GST_ACCENT = "#0a6e52"

PRINT_CSS = f"""
@page {{ size: A4; margin: 14mm; }}
body {{ font-family: {PRINT_FONT_STACK}; font-size: 12.5px; color: #1a1a1a; }}
h1 {{ text-align: center; font-size: 19px; margin: 2px 0; }}
.dealer-badge {{ text-align: center; font-size: 10px; letter-spacing: 1.5px; margin-bottom: 4px; }}
.dealer-badge span {{ border: 1px solid #333; padding: 4px 12px; font-weight: bold; }}
.dealer-badge div {{ font-size: 11px; font-weight: bold; margin-top: 3px; letter-spacing: normal; }}
.subtitle {{ text-align: center; font-size: 12px; color: #444; margin-bottom: 12px; }}
table {{ width: 100%; border-collapse: collapse; margin-top: 8px; }}
th, td {{ border: 1px solid #888; padding: 6px 9px; font-size: 11.5px; text-align: left; }}
th {{ background: #eef0f2; font-weight: bold; }}
.right {{ text-align: right; }}
.totals td {{ border: none; padding: 3px 9px; }}
.section-title {{ font-weight: bold; background: #eef0f2; }}
.terms {{ font-size: 10px; margin-top: 10px; }}
.no-print {{ display: none; }}
@media screen {{ body {{ max-width: 210mm; margin: 12px auto; border: 1px solid #ddd; padding: 14mm; }}
  .no-print {{ display: block; margin-bottom: 12px; }} }}
.btn {{ padding: 6px 14px; margin-right: 6px; border: 1px solid #0a7; background: #0a7; color: #fff;
  border-radius: 4px; cursor: pointer; font-size: 13px; }}

/* -- Document header: logo + shop identity + GSTIN, shared by every
   printed Quotation/Tax Invoice/Delivery Challan so they read as one
   consistent set of papers from the same shop. -- */
.doc-header {{ display: flex; align-items: center; gap: 14px; border-bottom: 2px solid {GST_ACCENT}; padding-bottom: 8px; margin-bottom: 4px; }}
.doc-header img.shop-logo {{ height: 54px; max-width: 110px; object-fit: contain; }}
.doc-header .shop-identity {{ flex: 1; text-align: center; }}
.doc-header h1 {{ margin: 0; color: {GST_ACCENT}; }}
.doc-header .gstin {{ font-size: 11.5px; font-weight: bold; margin-top: 2px; }}
.doc-title-banner {{ text-align: center; font-size: 14px; font-weight: bold; color: #fff; background: {GST_ACCENT};
  padding: 5px 0; margin: 8px 0 10px; letter-spacing: 0.5px; }}
"""


def rupees(paise: int) -> str:
    return f"{paise / 100:,.2f}"


def logo_data_uri(settings: Settings | None) -> str | None:
    """The shop's uploaded logo (Settings -> Shop Logo) as a base64 data
    URI, so a printed or Saved-as-PDF document is fully self-contained --
    no separate request back to this server for an <img src> to resolve,
    which matters for a popup print window and for a PDF that might be
    opened on a different machine entirely. None when no logo is set or
    the file is missing (e.g. deleted from disk out of band)."""
    if not settings or not settings.logo_path:
        return None
    path = UPLOAD_DIR / settings.logo_path
    if not path.is_file():
        return None
    mime, _ = mimetypes.guess_type(path.name)
    mime = mime or "application/octet-stream"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def shop_header_html(settings: Settings | None, title: str) -> str:
    """The shared header block for every printed document: logo (if any),
    shop name/address/mobile, GSTIN front and center (a real GST tax
    invoice is legally expected to show the seller's GSTIN, and nothing
    printed by this app showed it anywhere before this), then a banner
    with the document's own title (e.g. "TAX INVOICE")."""
    logo_uri = logo_data_uri(settings)
    logo_html = f'<img class="shop-logo" src="{logo_uri}" alt="Logo">' if logo_uri else ""
    shop_name = settings.shop_name if settings and settings.shop_name else "Pushkar Irrigation"
    contact_bits = [b for b in [(settings.address if settings else None), (settings.mobile if settings else None)] if b]
    contact_line = " · ".join(contact_bits)
    gstin_html = f'<div class="gstin">GSTIN: {settings.gstin}</div>' if settings and settings.gstin else ""
    return f"""<div class="doc-header">
  {logo_html}
  <div class="shop-identity">
    <h1>{shop_name}</h1>
    {f'<div class="subtitle" style="margin:2px 0 0;">{contact_line}</div>' if contact_line else ''}
    {gstin_html}
  </div>
</div>
<div class="doc-title-banner">{title}</div>"""


# Indian numbering system (crore/lakh/thousand/hundred), not the Western
# thousand/million grouping -- matches how amounts are conventionally
# written out on Indian invoices/cheques. Written from general/standard
# knowledge of Marathi numeral names, not checked against an external
# authoritative source -- worth a spot-check before relying on it for a
# real customer invoice (see TEST_REPORT.md).
_ONES_EN = [
    "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
    "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
    "Seventeen", "Eighteen", "Nineteen",
]
_TENS_EN = [
    "", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety",
]

_ONES_MR = [
    "", "एक", "दोन", "तीन", "चार", "पाच", "सहा", "सात", "आठ", "नऊ", "दहा",
    "अकरा", "बारा", "तेरा", "चौदा", "पंधरा", "सोळा", "सतरा", "अठरा", "एकोणीस",
    "वीस", "एकवीस", "बावीस", "तेवीस", "चोवीस", "पंचवीस", "सव्वीस", "सत्तावीस", "अठ्ठावीस", "एकोणतीस",
    "तीस", "एकतीस", "बत्तीस", "तेहतीस", "चौतीस", "पस्तीस", "छत्तीस", "सदतीस", "अडतीस", "एकोणचाळीस",
    "चाळीस", "एक्केचाळीस", "बेचाळीस", "त्रेचाळीस", "चव्वेचाळीस", "पंचेचाळीस", "सेहेचाळीस", "सत्तेचाळीस", "अठ्ठेचाळीस", "एकोणपन्नास",
    "पन्नास", "एक्कावन्न", "बावन्न", "त्रेपन्न", "चोपन्न", "पंचावन्न", "छप्पन्न", "सत्तावन्न", "अठ्ठावन्न", "एकोणसाठ",
    "साठ", "एकसष्ट", "बासष्ट", "त्रेसष्ट", "चौसष्ट", "पासष्ट", "सहासष्ट", "सदुसष्ट", "अडुसष्ट", "एकोणसत्तर",
    "सत्तर", "एक्काहत्तर", "बाहत्तर", "त्र्याहत्तर", "चौर्‍याहत्तर", "पंच्याहत्तर", "शहात्तर", "सत्याहत्तर", "अठ्ठ्याहत्तर", "एकोणऐंशी",
    "ऐंशी", "एक्क्याऐंशी", "ब्याऐंशी", "त्र्याऐंशी", "चौऱ्याऐंशी", "पंच्याऐंशी", "श्याऐंशी", "सत्त्याऐंशी", "अठ्ठ्याऐंशी", "एकोणनव्वद",
    "नव्वद", "एक्क्याण्णव", "ब्याण्णव", "त्र्याण्णव", "चौऱ्याण्णव", "पंच्याण्णव", "शहाण्णव", "सत्त्याण्णव", "अठ्ठ्याण्णव", "नव्याण्णव",
]


def _two_digit_en(n: int) -> str:
    if n < 20:
        return _ONES_EN[n]
    tens, ones = divmod(n, 10)
    return f"{_TENS_EN[tens]} {_ONES_EN[ones]}".strip()


def words_en(n: int) -> str:
    if n == 0:
        return "Zero"
    parts = []
    crore, n = divmod(n, 1_00_00_000)
    lakh, n = divmod(n, 1_00_000)
    thousand, n = divmod(n, 1_000)
    hundred, n = divmod(n, 100)
    if crore:
        parts.append(f"{_two_digit_en(crore)} Crore")
    if lakh:
        parts.append(f"{_two_digit_en(lakh)} Lakh")
    if thousand:
        parts.append(f"{_two_digit_en(thousand)} Thousand")
    if hundred:
        parts.append(f"{_ONES_EN[hundred]} Hundred")
    if n:
        parts.append(_two_digit_en(n))
    return " ".join(parts)


def words_mr(n: int) -> str:
    if n == 0:
        return "शून्य"
    parts = []
    crore, n = divmod(n, 1_00_00_000)
    lakh, n = divmod(n, 1_00_000)
    thousand, n = divmod(n, 1_000)
    hundred, n = divmod(n, 100)
    if crore:
        parts.append(f"{_ONES_MR[crore]} कोटी")
    if lakh:
        parts.append(f"{_ONES_MR[lakh]} लाख")
    if thousand:
        parts.append(f"{_ONES_MR[thousand]} हजार")
    if hundred:
        parts.append(f"{_ONES_MR[hundred]}शे")
    if n:
        parts.append(_ONES_MR[n])
    return " ".join(parts)


def amount_in_words(paise: int, lang: str = "mr") -> str:
    rupees_part, paise_part = divmod(round(paise), 100)
    if lang == "en":
        text = f"Rupees {words_en(rupees_part)}"
        if paise_part:
            text += f" and {words_en(paise_part)} Paise"
        return text + " Only"
    text = f"रुपये {words_mr(rupees_part)}"
    if paise_part:
        text += f" आणि {words_mr(paise_part)} पैसे"
    return text + " फक्त"


def render_quotation(quotation: Quotation, db: Session) -> str:
    farmer = db.get(Farmer, quotation.farmer_id)
    crop = db.get(Crop, quotation.crop_id) if quotation.crop_id else None
    scheme_file = db.get(SchemeFile, quotation.scheme_file_id) if quotation.scheme_file_id else None
    parcel = db.get(LandParcel, scheme_file.land_parcel_id) if scheme_file and scheme_file.land_parcel_id else None
    scheme_id = quotation.scheme_id or (scheme_file.scheme_id if scheme_file else None)
    scheme = db.get(Scheme, scheme_id) if scheme_id else None
    settings = db.query(Settings).first()
    company = (
        db.get(ManufacturingCompany, scheme_file.manufacturing_company_id)
        if scheme_file and scheme_file.manufacturing_company_id
        else None
    )

    rows = "".join(
        f"<tr><td>{i+1}</td><td>{item.description}</td><td>{item.quantity:g}</td>"
        f"<td>{item.unit}</td><td class='right'>{rupees(item.rate_paise)}</td>"
        f"<td class='right'>{rupees(item.amount_paise)}</td></tr>"
        for i, item in enumerate(quotation.items)
    )

    gat_no = parcel.survey_gat_no if parcel else "-"
    area_ha = (parcel.area_712_ha if parcel else None) or quotation.area_ha
    area = f"{area_ha:g} ha" if area_ha else "-"

    from app.models import QuotationSettings

    quotation_settings = db.query(QuotationSettings).first()
    terms_text = (quotation_settings.terms_text if quotation_settings else None) or (
        "This quotation is valid for 30 days. Rates are as of today's price list and may change.\n"
        "Transport and unloading are the buyer's responsibility. Goods are warranted on the manufacturer's terms."
    )
    terms_html = "<br>".join(line.strip() for line in terms_text.splitlines() if line.strip())

    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>Quotation {quotation.quotation_number}</title>
<style>{PRINT_CSS}</style></head><body>
<div class="no-print">
  <button class="btn" onclick="window.print()">Print</button>
  <button class="btn" onclick="window.print()">Save PDF</button>
</div>
{f'''<div class="dealer-badge"><span>AUTHORIZED DEALER</span><div>अधिकृत वितरक: {company.name}</div></div>''' if company else ''}
{shop_header_html(settings, f"QUOTATION — {quotation.quotation_number}")}
<div class="subtitle" style="margin-bottom:8px;"><b>Scheme:</b> {scheme.name_en if scheme else 'Not set'}</div>
<table>
<tr><td><b>Farmer</b><br>{farmer.name if farmer else ''}<br>{farmer.mobile if farmer else ''}{f'<br>{farmer.address}' if farmer and farmer.address else ''}</td>
<td><b>Date</b><br>{quotation.date}</td>
<td><b>Crop</b><br>{crop.name_en if crop else '-'}</td>
<td><b>Gat/Survey No.</b><br>{gat_no}</td>
<td><b>Area</b><br>{area}</td></tr>
</table>
<table>
<thead><tr><th>#</th><th>Material</th><th>Qty</th><th>Unit</th><th>Rate</th><th>Amount</th></tr></thead>
<tbody>{rows}</tbody>
</table>
<table class="totals">
<tr><td colspan="4"></td><td>Subtotal</td><td class="right">{rupees(quotation.subtotal_paise)}</td></tr>
<tr><td colspan="4"></td><td>CGST ({quotation.cgst_pct:g}%)</td><td class="right">{rupees(quotation.cgst_paise)}</td></tr>
<tr><td colspan="4"></td><td>SGST ({quotation.sgst_pct:g}%)</td><td class="right">{rupees(quotation.sgst_paise)}</td></tr>
<tr><td colspan="4"></td><td><b>Grand Total</b></td><td class="right"><b>{rupees(quotation.grand_total_paise)}</b></td></tr>
{f'<tr><td colspan="4"></td><td>Govt. Indicative Cost</td><td class="right">{rupees(quotation.indicative_cost_paise)}</td></tr>' if quotation.indicative_cost_paise else ''}
<tr><td colspan="4"></td><td>Subsidy ({quotation.subsidy_pct:g}%{' · capped at Indicative Cost' if quotation.subsidy_capped else ''})</td><td class="right">{rupees(quotation.subsidy_paise)}</td></tr>
{f'<tr><td colspan="4"></td><td>File Expense</td><td class="right">{rupees(quotation.file_expense_paise)}</td></tr>' if quotation.file_expense_paise else ''}
<tr><td colspan="4"></td><td><b>Farmer Payable</b></td><td class="right"><b>{rupees(quotation.farmer_payable_paise)}</b></td></tr>
{f'<tr><td colspan="4"></td><td>Deposited by Farmer</td><td class="right">{rupees(quotation.amount_deposited_paise)}</td></tr><tr><td colspan="4"></td><td><b>Balance Due</b></td><td class="right"><b>{rupees(quotation.farmer_payable_paise - quotation.amount_deposited_paise)}</b></td></tr>' if quotation.amount_deposited_paise else ''}
</table>
<div class="terms">{terms_html}</div>
</body></html>"""


def render_delivery_challan(challan: DeliveryChallan, db: Session) -> str:
    """Proof of what was actually handed to the farmer -- items and
    quantities only. Deliberately has no rate/amount/total column
    anywhere on this document; that's what the Quotation/Invoice are
    for."""
    farmer = db.get(Farmer, challan.farmer_id)
    scheme_file = db.get(SchemeFile, challan.scheme_file_id)
    settings = db.query(Settings).first()

    rows = "".join(
        f"<tr><td>{i+1}</td><td>{item.description}</td><td>{item.batch_no or '-'}</td>"
        f"<td>{item.cml_no or '-'}</td><td>{item.quantity:g}</td><td>{item.unit}</td></tr>"
        for i, item in enumerate(challan.items)
    )

    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>Delivery Challan {challan.challan_number}</title>
<style>{PRINT_CSS}</style></head><body>
<div class="no-print">
  <button class="btn" onclick="window.print()">Print</button>
  <button class="btn" onclick="window.print()">Save PDF</button>
</div>
{shop_header_html(settings, f"DELIVERY CHALLAN — {challan.challan_number}")}
<table>
<tr><td><b>Farmer</b><br>{farmer.name if farmer else ''}<br>{farmer.mobile if farmer else ''}</td>
<td><b>Date</b><br>{challan.date}</td>
<td><b>File No.</b><br>{scheme_file.file_number if scheme_file else '-'}</td></tr>
</table>
<table>
<thead><tr><th>#</th><th>Material</th><th>Batch No.</th><th>CML No.</th><th>Qty</th><th>Unit</th></tr></thead>
<tbody>{rows}</tbody>
</table>
{f'<div class="terms">{challan.note}</div>' if challan.note else ''}
<div class="terms" style="margin-top:14px;">Received the above material in good condition.</div>
<table style="margin-top:28px;border:none;"><tr style="border:none;">
<td style="border:none;width:50%;">&nbsp;</td>
<td style="border:none;text-align:right;">Farmer's Signature</td>
</tr></table>
</body></html>"""
