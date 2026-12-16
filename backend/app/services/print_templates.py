"""Server-rendered A4 print views. Plain HTML + print CSS (`@page`, mm
units) so the browser's own Print / Save-as-PDF handles both Print and
PDF from one template — matching how the reference app's own
Preview/Print/PDF buttons behave (Section 23: must actually work, not a
broken popup)."""
from __future__ import annotations

import base64
import mimetypes

from sqlalchemy.orm import Session

from app.models import (
    CashSale,
    Crop,
    DeliveryChallan,
    District,
    Farmer,
    Invoice,
    LandParcel,
    ManufacturingCompany,
    Quotation,
    Scheme,
    SchemeFile,
    Settings,
    Taluka,
    Village,
)
from app.services.batch_categories import invoice_batch_numbers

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

/* -- Quotation/Tax Invoice specific: the top info strip (jurisdiction +
   GSTIN box on the right, document number badge on the left, the
   crop/spacing/area/system/village/gat/date/HSN/tax-rate grid in
   between) and the batch-number block below the item table, matching a
   real pre-printed dealer Quotation form. -- */
.doc-top-strip {{ display: flex; justify-content: space-between; align-items: flex-start; font-size: 11px; margin-bottom: 4px; }}
.doc-number-badge {{ border: 2px solid {GST_ACCENT}; border-radius: 4px; padding: 2px 14px; font-size: 20px; font-weight: 800; color: {GST_ACCENT}; }}
.doc-top-strip .jurisdiction-box {{ text-align: right; }}
.doc-top-strip .jurisdiction-box .gstin {{ font-weight: bold; }}
.doc-fields-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 0 18px; font-size: 11.5px; margin: 6px 0 2px; }}
.doc-fields-grid .field {{ display: flex; border-bottom: 1px dotted #ccc; padding: 2px 0; }}
.doc-fields-grid .field .label {{ color: #555; min-width: 90px; }}
.doc-fields-grid .field .value {{ font-weight: 600; }}
.batch-block {{ margin-top: 2px; }}
.batch-block table td {{ font-size: 11px; padding: 4px 9px; }}
.batch-block .batch-label {{ color: #444; width: 55%; }}
.batch-block .batch-value {{ font-weight: 600; border-bottom: 1px dotted #999; }}
.amount-in-words {{ margin-top: 6px; font-size: 12px; }}
.sig-row {{ display: flex; justify-content: space-between; margin-top: 40px; }}
.sig-row .sig {{ text-align: center; width: 45%; }}
.sig-line {{ border-top: 1px solid #333; margin-top: 40px; padding-top: 4px; font-size: 11px; }}
"""


def rupees(paise: int) -> str:
    return f"{paise / 100:,.2f}"


def _round_off_to_nearest_rupee(paise: int) -> tuple[int, int]:
    """(rounded_paise, round_off_paise) for a printed total -- Quotation/
    Invoice totals are deliberately kept paise-exact everywhere they're
    actually used (subsidy %, farmer payable, balance, GST summary, Tally
    export: see quotation_engine.py's docstring, validated against the
    reference recording's own printed example, which itself carries paise
    on its Grand Total). Only the printed page rounds to a whole rupee,
    the way a real tax invoice's own "Round Off" line does -- this was
    previously hardcoded to "0.00" regardless of the actual total, which
    was simply wrong whenever the total wasn't already a whole rupee."""
    rounded = round(paise / 100) * 100
    return rounded, rounded - paise


def logo_data_uri(settings: Settings | None) -> str | None:
    """The shop's uploaded logo (Settings -> Shop Logo) as a base64 data
    URI, so a printed or Saved-as-PDF document is fully self-contained --
    no separate request back to this server for an <img src> to resolve,
    which matters for a popup print window and for a PDF that might be
    opened on a different machine entirely. None when no logo is set."""
    if not settings or not settings.logo_data:
        return None
    mime = settings.logo_content_type or mimetypes.guess_type(settings.logo_path or "")[0] or "application/octet-stream"
    encoded = base64.b64encode(settings.logo_data).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _resolved_shop_name(settings: Settings | None) -> str:
    """The one place that decides what to print when a business hasn't
    filled in its own shop name yet -- shared by the header banner and
    the signature block so the two can never disagree."""
    return settings.shop_name if settings and settings.shop_name else "Pushkar Irrigation"


def shop_header_html(settings: Settings | None, title: str) -> str:
    """The shared header block for every printed document: logo (if any),
    shop name/address/mobile, GSTIN front and center (a real GST tax
    invoice is legally expected to show the seller's GSTIN, and nothing
    printed by this app showed it anywhere before this), then a banner
    with the document's own title (e.g. "TAX INVOICE")."""
    logo_uri = logo_data_uri(settings)
    logo_html = f'<img class="shop-logo" src="{logo_uri}" alt="Logo">' if logo_uri else ""
    shop_name = _resolved_shop_name(settings)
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


def _location_names(db: Session, district_id: int | None, taluka_id: int | None, village_id: int | None) -> tuple[str | None, str | None, str | None]:
    district_name = db.get(District, district_id).name_en if district_id else None
    taluka_name = db.get(Taluka, taluka_id).name_en if taluka_id else None
    village_name = db.get(Village, village_id).name_en if village_id else None
    return district_name, taluka_name, village_name


def _doc_top_strip_html(doc_number: str, settings: Settings | None) -> str:
    """The dealer form's own "Subject to ... jurisdiction" + GSTIN box
    (top-right) and a highlighted document-number badge (top-left) --
    both optional (see Settings.hsn_code/jurisdiction's own docstring),
    so a shop that hasn't filled these in just gets a plainer header
    rather than a half-empty-looking box."""
    jurisdiction_line = f"Subject to {settings.jurisdiction} jurisdiction<br>" if settings and settings.jurisdiction else ""
    gstin_line = f'<span class="gstin">GSTIN - {settings.gstin}</span>' if settings and settings.gstin else ""
    return f"""<div class="doc-top-strip">
  <div class="doc-number-badge">{doc_number}</div>
  <div class="jurisdiction-box">{jurisdiction_line}{gstin_line}</div>
</div>"""


def _fields_grid_html(
    *,
    crop_name: str | None,
    spacing_label: str | None,
    area: str | None,
    irrigation_set_type: str | None,
    village_name: str | None,
    gat_no: str | None,
    date: str,
    hsn_code: str | None,
    tax_rate_pct: float,
) -> str:
    def field(label: str, value: str | None) -> str:
        return f'<div class="field"><span class="label">{label}</span><span class="value">{value or "-"}</span></div>'

    left = (
        field("Crop", crop_name)
        + field("Spacing", spacing_label)
        + field("Area", area)
        + field("System", irrigation_set_type or "Drip")
    )
    right = (
        field("Shivar", village_name)
        + field("Gat No.", gat_no)
        + field("Date", date)
        + (field("HSN No.", hsn_code) if hsn_code else "")
        + field("Tax Rate", f"{tax_rate_pct:g}%")
    )
    return f'<div class="doc-fields-grid"><div>{left}</div><div>{right}</div></div>'


def _item_sections_html(items: list, rupees_fn=rupees) -> tuple[str, int, int]:
    """Splits items into the "Drip Main Item"/List of Material section
    (section == "fixed_cost") and "Fitting & Accessories"
    (section == "pvc_fittings"), each with its own subtotal row -- the
    same split BoqItem's own printed papers already use (see
    app/services/batch_categories.py for why this split exists at all,
    not just for this cosmetic grouping)."""
    fixed = [it for it in items if it.section != "pvc_fittings"]
    fittings = [it for it in items if it.section == "pvc_fittings"]

    def rows(items_, start):
        html = ""
        total = 0
        for i, item in enumerate(items_, start):
            total += item.amount_paise
            html += (
                f"<tr><td>{i}</td><td>{item.description}</td><td>{item.cml_no or ''}</td>"
                f"<td class='right'>{item.quantity:g}</td><td>{item.unit}</td>"
                f"<td class='right'>{rupees_fn(item.rate_paise)}</td><td class='right'>{rupees_fn(item.rate_paise)}</td>"
                f"<td class='right'>{rupees_fn(item.amount_paise)}</td></tr>"
            )
        return html, total

    fixed_html, fixed_total = rows(fixed, 1)
    fitting_html, fitting_total = rows(fittings, len(fixed) + 1)

    body = fixed_html
    if fittings:
        body += (
            f'<tr><td colspan="7" style="text-align:right; font-weight:bold;">Drip Main Item</td>'
            f'<td class="right" style="font-weight:bold;">{rupees_fn(fixed_total)}</td></tr>'
            f'{fitting_html}'
            f'<tr><td colspan="7" style="text-align:right; font-weight:bold;">Fitting &amp; Accessories</td>'
            f'<td class="right" style="font-weight:bold;">{rupees_fn(fitting_total)}</td></tr>'
        )
    return body, fixed_total, fitting_total


def _batch_block_html(batch_numbers: dict[str, str]) -> str:
    if not batch_numbers:
        return ""
    rows = "".join(
        f'<tr><td class="batch-label">Batch No. {label}</td><td class="batch-value">{value}</td></tr>'
        for label, value in batch_numbers.items()
    )
    return f'<div class="batch-block"><table>{rows}</table></div>'


def _signature_block_html(shop_name: str, other_party_label: str = "शेतकऱ्याची सही / अंगठा") -> str:
    """`shop_name` must be the active business's own Settings.shop_name
    -- this used to default to a literal "पुष्कर इरिगेशन" (Pushkar
    Irrigation) regardless of which business's document was actually
    being printed, which was wrong for any other business's name on
    its own Quotation/Tax Invoice signature block. Never pass a
    hardcoded shop name here."""
    return f"""<div class="sig-row">
  <div class="sig"><div class="sig-line">{other_party_label}</div></div>
  <div class="sig"><div class="sig-line">{shop_name} करीता<br>(प्रोप्रायटर)</div></div>
</div>"""


def render_quotation(quotation: Quotation, db: Session) -> str:
    farmer = db.get(Farmer, quotation.farmer_id)
    crop = db.get(Crop, quotation.crop_id) if quotation.crop_id else None
    scheme_file = db.get(SchemeFile, quotation.scheme_file_id) if quotation.scheme_file_id else None
    parcel = db.get(LandParcel, scheme_file.land_parcel_id) if scheme_file and scheme_file.land_parcel_id else None
    scheme_id = quotation.scheme_id or (scheme_file.scheme_id if scheme_file else None)
    scheme = db.get(Scheme, scheme_id) if scheme_id else None
    # The quotation's own pick takes priority -- a standalone quotation
    # (no scheme file yet) can declare a brand directly; one drafted from
    # a filing falls back to that filing's own manufacturing_company_id
    # so older filings (set before Quotation had this field of its own)
    # still show the right badge.
    company_id = quotation.manufacturing_company_id or (scheme_file.manufacturing_company_id if scheme_file else None)
    company = db.get(ManufacturingCompany, company_id) if company_id else None
    settings = db.query(Settings).filter(Settings.business_id == quotation.business_id).first()

    gat_no = (parcel.survey_gat_no if parcel else None) or quotation.survey_gat_no or "-"
    area_ha = (parcel.area_712_ha if parcel else None) or quotation.area_ha or quotation.land_area_ha
    area = f"{area_ha:g} ha" if area_ha else None

    if parcel:
        district_name, taluka_name, village_name = _location_names(db, parcel.district_id, parcel.taluka_id, parcel.village_id)
    else:
        district_name, taluka_name, village_name = _location_names(
            db, quotation.land_district_id, quotation.land_taluka_id, quotation.land_village_id
        )

    item_rows, fixed_total, fitting_total = _item_sections_html(quotation.items)
    quotation_rounded_total, quotation_round_off = _round_off_to_nearest_rupee(quotation.grand_total_paise)

    from app.models import QuotationSettings

    quotation_settings = db.query(QuotationSettings).filter(QuotationSettings.business_id == quotation.business_id).first()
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
{shop_header_html(settings, "QUOTATION")}
{_doc_top_strip_html(quotation.quotation_number, settings)}
<div class="subtitle" style="margin-bottom:4px;"><b>Scheme:</b> {scheme.name_en if scheme else 'Not set'}</div>
<table style="margin-top:0;">
<tr><td><b>Farmer Name</b><br>{farmer.name if farmer else ''}</td>
<td><b>A/P / Mobile</b><br>{farmer.address or '-' if farmer else '-'} · {farmer.mobile if farmer else ''}</td></tr>
</table>
{_fields_grid_html(
    crop_name=crop.name_en if crop else None,
    spacing_label=quotation.spacing_label,
    area=area,
    irrigation_set_type=quotation.irrigation_set_type,
    village_name=village_name,
    gat_no=gat_no,
    date=quotation.date,
    hsn_code=settings.hsn_code if settings else None,
    tax_rate_pct=quotation.cgst_pct + quotation.sgst_pct,
)}
<table>
<thead><tr><th>Sr.No</th><th>Drip Item Description</th><th>CML No.</th><th>Quantity</th><th>Unit</th>
<th colspan="2">Company Rate for Govt.</th><th>Amount</th></tr></thead>
<tbody>{item_rows}</tbody>
</table>
<table class="totals">
<tr><td colspan="4"></td><td>Total Amt.</td><td class="right">{rupees(quotation.subtotal_paise)}</td></tr>
<tr><td colspan="4"></td><td>CGST ({quotation.cgst_pct:g}%)</td><td class="right">{rupees(quotation.cgst_paise)}</td></tr>
<tr><td colspan="4"></td><td>SGST ({quotation.sgst_pct:g}%)</td><td class="right">{rupees(quotation.sgst_paise)}</td></tr>
<tr><td colspan="4"></td><td>Round Off</td><td class="right">{rupees(quotation_round_off)}</td></tr>
<tr><td colspan="4"></td><td><b>Grand Total</b></td><td class="right"><b>{rupees(quotation_rounded_total)}</b></td></tr>
{f'<tr><td colspan="4"></td><td>Govt. Indicative Cost</td><td class="right">{rupees(quotation.indicative_cost_paise)}</td></tr>' if quotation.indicative_cost_paise else ''}
<tr><td colspan="4"></td><td>Subsidy ({quotation.subsidy_pct:g}%{' · capped at Indicative Cost' if quotation.subsidy_capped else ''})</td><td class="right">{rupees(quotation.subsidy_paise)}</td></tr>
{f'<tr><td colspan="4"></td><td>File Expense</td><td class="right">{rupees(quotation.file_expense_paise)}</td></tr>' if quotation.file_expense_paise else ''}
<tr><td colspan="4"></td><td><b>Farmer Payable</b></td><td class="right"><b>{rupees(quotation.farmer_payable_paise)}</b></td></tr>
{f'<tr><td colspan="4"></td><td>Deposited by Farmer</td><td class="right">{rupees(quotation.amount_deposited_paise)}</td></tr><tr><td colspan="4"></td><td><b>Balance Due</b></td><td class="right"><b>{rupees(quotation.farmer_payable_paise - quotation.amount_deposited_paise)}</b></td></tr>' if quotation.amount_deposited_paise else ''}
</table>
<div class="amount-in-words"><b>Amount in words:</b> {amount_in_words(quotation_rounded_total, "en")}</div>
<div class="terms">{terms_html}</div>
{_signature_block_html(_resolved_shop_name(settings))}
</body></html>"""


def render_invoice(invoice: Invoice, db: Session) -> str:
    farmer = db.get(Farmer, invoice.farmer_id)
    settings = db.query(Settings).filter(Settings.business_id == invoice.business_id).first()
    quotation = db.get(Quotation, invoice.quotation_id) if invoice.quotation_id else None
    scheme_file = db.get(SchemeFile, invoice.scheme_file_id) if invoice.scheme_file_id else None
    parcel = db.get(LandParcel, scheme_file.land_parcel_id) if scheme_file and scheme_file.land_parcel_id else None
    company_id = invoice.manufacturing_company_id or (scheme_file.manufacturing_company_id if scheme_file else None)
    company = db.get(ManufacturingCompany, company_id) if company_id else None

    crop = db.get(Crop, quotation.crop_id) if quotation and quotation.crop_id else None
    gat_no = (parcel.survey_gat_no if parcel else None) or (quotation.survey_gat_no if quotation else None) or "-"
    area_ha = (
        (parcel.area_712_ha if parcel else None)
        or (quotation.area_ha if quotation else None)
        or (quotation.land_area_ha if quotation else None)
    )
    area = f"{area_ha:g} ha" if area_ha else None

    if parcel:
        _, _, village_name = _location_names(db, parcel.district_id, parcel.taluka_id, parcel.village_id)
    elif quotation:
        _, _, village_name = _location_names(db, quotation.land_district_id, quotation.land_taluka_id, quotation.land_village_id)
    else:
        village_name = None

    item_rows, fixed_total, fitting_total = _item_sections_html(invoice.items)
    batch_numbers = invoice_batch_numbers(invoice)
    cgst_pct = round(invoice.cgst_paise * 100 / invoice.subtotal_paise, 2) if invoice.subtotal_paise else 0.0
    sgst_pct = round(invoice.sgst_paise * 100 / invoice.subtotal_paise, 2) if invoice.subtotal_paise else 0.0
    invoice_rounded_total, invoice_round_off = _round_off_to_nearest_rupee(invoice.total_paise)

    footer = ""
    if settings and settings.bill_terms:
        footer += f'<div class="terms">{settings.bill_terms}</div>'
    if settings and settings.show_bank_details and (settings.bank_name or settings.bank_account_number):
        footer += (
            '<table style="margin-top:10px;"><tr><td><b>Bank Details</b><br>'
            f"{settings.bank_name or ''}<br>"
            f"{'A/c: ' + settings.bank_account_number if settings.bank_account_number else ''}"
            f"{' · IFSC: ' + settings.bank_ifsc if settings.bank_ifsc else ''}"
            "</td></tr></table>"
        )

    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>Tax Invoice {invoice.invoice_number}</title>
<style>{PRINT_CSS}</style></head><body>
<div class="no-print">
  <button class="btn" onclick="window.print()">Print</button>
  <button class="btn" onclick="window.print()">Save PDF</button>
</div>
{f'''<div class="dealer-badge"><span>AUTHORIZED DEALER</span><div>अधिकृत वितरक: {company.name}</div></div>''' if company else ''}
{shop_header_html(settings, "TAX INVOICE")}
{_doc_top_strip_html(invoice.invoice_number, settings)}
<table style="margin-top:0;">
<tr><td><b>Farmer Name</b><br>{farmer.name if farmer else ''}</td>
<td><b>A/P / Mobile</b><br>{farmer.address or '-' if farmer else '-'} · {farmer.mobile if farmer else ''}</td></tr>
</table>
{_fields_grid_html(
    crop_name=crop.name_en if crop else None,
    spacing_label=quotation.spacing_label if quotation else None,
    area=area,
    irrigation_set_type=quotation.irrigation_set_type if quotation else None,
    village_name=village_name,
    gat_no=gat_no,
    date=invoice.date,
    hsn_code=settings.hsn_code if settings else None,
    tax_rate_pct=cgst_pct + sgst_pct,
)}
<table>
<thead><tr><th>Sr.No</th><th>Drip Item Description</th><th>CML No.</th><th>Quantity</th><th>Unit</th>
<th colspan="2">Company Rate for Govt.</th><th>Amount</th></tr></thead>
<tbody>{item_rows}</tbody>
</table>
{_batch_block_html(batch_numbers)}
<table class="totals">
<tr><td colspan="4"></td><td>Total Amt.</td><td class="right">{rupees(invoice.subtotal_paise)}</td></tr>
<tr><td colspan="4"></td><td>CGST ({cgst_pct:g}%)</td><td class="right">{rupees(invoice.cgst_paise)}</td></tr>
<tr><td colspan="4"></td><td>SGST ({sgst_pct:g}%)</td><td class="right">{rupees(invoice.sgst_paise)}</td></tr>
<tr><td colspan="4"></td><td>Round Off</td><td class="right">{rupees(invoice_round_off)}</td></tr>
<tr><td colspan="4"></td><td><b>Grand Total</b></td><td class="right"><b>{rupees(invoice_rounded_total)}</b></td></tr>
<tr><td colspan="4"></td><td>Balance Due</td><td class="right">{rupees(invoice.balance_paise + invoice_round_off)}</td></tr>
</table>
<div class="amount-in-words"><b>Amount in words:</b> {amount_in_words(invoice_rounded_total, "en")}</div>
{footer}
{_signature_block_html(_resolved_shop_name(settings))}
</body></html>"""


def render_cash_sale(cash_sale: CashSale, db: Session) -> str:
    """A plain counter receipt -- no farmer, no scheme fields, paid in
    full on the spot, so none of the Tax Invoice's balance/payment
    machinery applies here.

    Column/total layout depends on cash_sale.gst_inclusive: a bill made
    under the old exclusive-of-GST path (gst_inclusive=False, see
    app/routers/cash_sales.py's own comment) prints its rate as a plain
    "Rate" with GST added on top, exactly as it always did -- reprinting
    a historical bill must never show numbers that didn't appear on the
    copy the customer actually walked out with. Only a gst_inclusive
    bill gets the GST%/Taxable Value columns and the inclusive-rate
    label."""
    settings = db.query(Settings).filter(Settings.business_id == cash_sale.business_id).first()
    village = db.get(Village, cash_sale.village_id) if cash_sale.village_id else None

    if cash_sale.gst_inclusive:
        rows = "".join(
            f"<tr><td>{i+1}</td><td>{item.description}</td><td class='right'>{item.quantity:g}</td>"
            f"<td>{item.unit}</td><td class='right'>{rupees(item.rate_paise)}</td>"
            f"<td class='right'>{item.gst_pct:g}%</td>"
            f"<td class='right'>{rupees(item.amount_paise)}</td></tr>"
            for i, item in enumerate(cash_sale.items)
        )
        header_row = "<tr><th>#</th><th>Item</th><th>Qty</th><th>Unit</th><th>Rate (Incl. GST)</th><th>GST%</th><th>Amount</th></tr>"
    else:
        rows = "".join(
            f"<tr><td>{i+1}</td><td>{item.description}</td><td class='right'>{item.quantity:g}</td>"
            f"<td>{item.unit}</td><td class='right'>{rupees(item.rate_paise)}</td>"
            f"<td class='right'>{rupees(item.amount_paise)}</td></tr>"
            for i, item in enumerate(cash_sale.items)
        )
        header_row = "<tr><th>#</th><th>Item</th><th>Qty</th><th>Unit</th><th>Rate</th><th>Amount</th></tr>"

    customer_bits = [b for b in [cash_sale.customer_name, cash_sale.customer_mobile] if b]
    if village:
        customer_bits.append(village.name_en)
    customer_line = " · ".join(customer_bits) or "Walk-in customer"

    if cash_sale.gst_inclusive:
        if cash_sale.is_interstate:
            tax_rows = f"<tr><td>IGST</td><td class='right'>{rupees(cash_sale.igst_paise)}</td></tr>"
        else:
            tax_rows = (
                f"<tr><td>CGST</td><td class='right'>{rupees(cash_sale.cgst_paise)}</td></tr>"
                f"<tr><td>SGST</td><td class='right'>{rupees(cash_sale.sgst_paise)}</td></tr>"
            )
        totals_html = f"""<table class="totals" style="width:300px;margin-left:auto;">
<tr><td>Taxable Value</td><td class="right">{rupees(cash_sale.taxable_value_paise)}</td></tr>
{tax_rows}
<tr><td><b>Total (incl. GST)</b></td><td class="right"><b>{rupees(cash_sale.total_paise)}</b></td></tr>
</table>"""
    else:
        totals_html = f"""<table class="totals" style="width:300px;margin-left:auto;">
<tr><td>Subtotal</td><td class="right">{rupees(cash_sale.subtotal_paise)}</td></tr>
<tr><td>CGST ({cash_sale.cgst_pct:g}%)</td><td class="right">{rupees(cash_sale.cgst_paise)}</td></tr>
<tr><td>SGST ({cash_sale.sgst_pct:g}%)</td><td class="right">{rupees(cash_sale.sgst_paise)}</td></tr>
<tr><td><b>Total</b></td><td class="right"><b>{rupees(cash_sale.total_paise)}</b></td></tr>
</table>"""

    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>Cash Bill {cash_sale.bill_number}</title>
<style>{PRINT_CSS}</style></head><body>
<div class="no-print">
  <button class="btn" onclick="window.print()">Print</button>
  <button class="btn" onclick="window.print()">Save PDF</button>
</div>
{shop_header_html(settings, f"CASH BILL — {cash_sale.bill_number}")}
<table>
<tr><td><b>Customer</b><br>{customer_line}</td>
<td><b>Date</b><br>{cash_sale.date}</td>
<td><b>Payment Mode</b><br>{cash_sale.payment_mode}</td></tr>
</table>
<table>
<thead>{header_row}</thead>
<tbody>{rows}</tbody>
</table>
{totals_html}
<div class="amount-in-words"><b>Amount in words:</b> {amount_in_words(cash_sale.total_paise, "en")}</div>
<div class="terms" style="margin-top:14px;">Goods once sold will not be taken back or exchanged.</div>
{_signature_block_html(_resolved_shop_name(settings), "Customer's Signature")}
</body></html>"""


def render_delivery_challan(challan: DeliveryChallan, db: Session) -> str:
    """Proof of what was actually handed to the farmer -- items and
    quantities only. Deliberately has no rate/amount/total column
    anywhere on this document; that's what the Quotation/Invoice are
    for."""
    farmer = db.get(Farmer, challan.farmer_id)
    scheme_file = db.get(SchemeFile, challan.scheme_file_id)
    settings = db.query(Settings).filter(Settings.business_id == challan.business_id).first()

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
