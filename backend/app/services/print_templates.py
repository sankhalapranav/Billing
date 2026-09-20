"""Server-rendered A4 print views. Plain HTML + print CSS (`@page`, mm
units) so the browser's own Print / Save-as-PDF handles both Print and
PDF from one template — matching how the reference app's own
Preview/Print/PDF buttons behave (Section 23: must actually work, not a
broken popup)."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Crop, Farmer, LandParcel, ManufacturingCompany, Quotation, Scheme, SchemeFile, Settings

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
"""


def rupees(paise: int) -> str:
    return f"{paise / 100:,.2f}"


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

    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>Quotation {quotation.quotation_number}</title>
<style>{PRINT_CSS}</style></head><body>
<div class="no-print">
  <button class="btn" onclick="window.print()">Print</button>
  <button class="btn" onclick="window.print()">Save PDF</button>
</div>
{f'''<div class="dealer-badge"><span>AUTHORIZED DEALER</span><div>अधिकृत वितरक: {company.name}</div></div>''' if company else ''}
<h1>{settings.shop_name if settings else 'Pushkar Irrigation'}</h1>
<div class="subtitle">{settings.address if settings else ''} · {settings.mobile if settings else ''}</div>
<h2 style="text-align:center;font-size:14px;">QUOTATION — {quotation.quotation_number}</h2>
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
<tr><td colspan="4"></td><td>Subsidy ({quotation.subsidy_pct:g}%)</td><td class="right">{rupees(quotation.subsidy_paise)}</td></tr>
<tr><td colspan="4"></td><td><b>Farmer Payable</b></td><td class="right"><b>{rupees(quotation.farmer_payable_paise)}</b></td></tr>
</table>
<div class="terms">
This quotation is valid for 30 days. Rates are as of today's price list and may change.
Transport and unloading are the buyer's responsibility. Goods are warranted on the manufacturer's terms.
</div>
</body></html>"""
