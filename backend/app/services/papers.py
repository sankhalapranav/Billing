"""Government scheme papers -- Annexure 5, 6, 7, and the Marathi Tax
Invoice -- transcribed verbatim from a real output of the reference
product (a completed POCRA file for farmer "pranav", kekatnibhora /
Jamner / Jalgaon, Gat 152/2, 1.21 ha, cotton) supplied by the shop owner.

This is the one place in the app where getting the wording wrong would
actually matter -- these are submitted to the department. Every fixed
sentence below is copied character-for-character from that reference
document; only the bracketed placeholders are filled from this file's
own data. Anything the file doesn't have on record (a date not yet set,
a technical representative not yet configured) prints as the same blank
line the reference document itself prints in that situation -- never a
guess.
"""
from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.models import (
    BoqItem,
    Crop,
    Design,
    DesignLine,
    Farmer,
    Invoice,
    LandParcel,
    ManufacturingCompany,
    Quotation,
    Scheme,
    SchemeFile,
    SchemeSettings,
    Settings,
)
from app.services import geometry
from app.services.print_templates import PRINT_CSS, PRINT_FONT_STACK, amount_in_words, rupees

# The Tax Invoice is the shop's own commercial document (unlike Annexure
# 5/6/7, which are fixed government legal text and stay Marathi-only,
# see this module's own docstring) -- printable in either language on
# request. "AUTHORIZED DEALER" used to be hardcoded English even when
# the rest of the invoice printed in Marathi; both the badge and every
# other label now come from here, keyed by the same `lang` the caller
# picks. Location names (village/taluka/district) stay English in both
# languages -- that's `_context()`'s own existing choice, not new here.
TAX_INVOICE_LABELS = {
    "mr": {
        "authorized_dealer": "अधिकृत वितरक",
        "title": "कर पावती",
        "date": "दिनांक",
        "customer_details": "ग्राहकाचा तपशील",
        "bill_no": "देयक क्र.",
        "name": "नाव",
        "mobile": "मोबाईल",
        "address": "पत्ता",
        "gat_no": "गट क्रमांक",
        "area": "क्षेत्र",
        "ha": "हे.",
        "village_prefix": "मु.",
        "taluka_prefix": "ता.",
        "district_prefix": "जि.",
        "crop": "पीक",
        "spacing": "अंतर",
        "system": "प्रणाली",
        "sr_no": "अ.क्र.",
        "item_name": "बाबीचे नाव",
        "batch_no": "बॅच नं.",
        "cml_no": "सीएमएल नं.",
        "size": "साईज",
        "quantity": "परिमाण",
        "unit": "एकक",
        "govt_rate": "शासकीय दर",
        "rate": "दर",
        "amount": "रक्कम",
        "fixed_cost": "स्थिर खर्च (Fixed Cost)",
        "fixed_cost_total": "स्थिर खर्च एकूण",
        "fittings": "पीव्हीसी फिटिंग व ॲक्सेसरीज",
        "fittings_total": "फिटिंग व ॲक्सेसरीज एकूण",
        "subtotal": "एकूण रक्कम",
        "cgst": "सी.जी.एस.टी.",
        "sgst": "एस.जी.एस.टी.",
        "payable": "देय रक्कम",
        "amount_in_words": "रक्कम अक्षरी",
        "sig_farmer": "शेतकऱ्याची सही",
        "sig_owner": "मालकाची सही",
        "sig_engineer": "सेल्स इंजिनिअर शिक्का",
    },
    "en": {
        "authorized_dealer": "AUTHORIZED DEALER",
        "title": "TAX INVOICE",
        "date": "Date",
        "customer_details": "Customer Details",
        "bill_no": "Bill No.",
        "name": "Name",
        "mobile": "Mobile",
        "address": "Address",
        "gat_no": "Survey/Gat No.",
        "area": "Area",
        "ha": "ha",
        "village_prefix": "Village",
        "taluka_prefix": "Tal.",
        "district_prefix": "Dist.",
        "crop": "Crop",
        "spacing": "Spacing",
        "system": "System",
        "sr_no": "Sr. No.",
        "item_name": "Item Name",
        "batch_no": "Batch No.",
        "cml_no": "CML No.",
        "size": "Size",
        "quantity": "Quantity",
        "unit": "Unit",
        "govt_rate": "Government Rate",
        "rate": "Rate",
        "amount": "Amount",
        "fixed_cost": "Fixed Cost",
        "fixed_cost_total": "Fixed Cost Total",
        "fittings": "PVC Fittings & Accessories",
        "fittings_total": "Fittings & Accessories Total",
        "subtotal": "Total Amount",
        "cgst": "CGST",
        "sgst": "SGST",
        "payable": "Payable",
        "amount_in_words": "Amount in Words",
        "sig_farmer": "Signature of Farmer",
        "sig_owner": "Signature of Owner",
        "sig_engineer": "Sales Engineer Stamp",
    },
}

IRRIGATION_SOURCE_MR = {
    "Well": "विहीर",
    "Borewell": "बोअरवेल",
    "Farm pond": "शेततळे",
    "Canal": "कालवा",
    "Tank": "टाकी",
}

PAPERS_CSS = (
    PRINT_CSS
    + f"""
.paper {{ page-break-after: always; }}
.paper:last-child {{ page-break-after: auto; }}
.mr-doc {{ font-family: {PRINT_FONT_STACK}; line-height: 1.6; }}
.mr-doc h1 {{ text-align: center; font-size: 16px; margin: 0 0 3px; letter-spacing: 0.5px; }}
.mr-doc h2 {{ text-align: center; font-size: 13.5px; margin: 0 0 16px; font-weight: normal; }}
.mr-doc h3 {{ text-align: center; font-size: 12.5px; margin: 0 0 10px; }}
.blank {{ display: inline-block; min-width: 90px; border-bottom: 1px solid #333; text-align: center; }}
.blank.wide {{ min-width: 220px; }}
.amount-in-words {{ margin-top: 6px; font-size: 12px; }}
.sig-row {{ display: flex; justify-content: space-between; margin-top: 40px; }}
.sig-row .sig {{ text-align: center; width: 45%; }}
.sig-line {{ border-top: 1px solid #333; margin-top: 40px; padding-top: 4px; font-size: 11px; }}
.clause {{ margin: 8px 0; text-align: justify; }}
.legend-cert {{ display: flex; gap: 22px; margin-top: 16px; }}
.legend-cert .legend {{ width: 42%; }}
.legend-cert .cert {{ width: 58%; font-size: 11.5px; text-align: justify; }}
.legend-cert .section-heading {{ font-weight: bold; margin-bottom: 6px; color: #7a1f2b; }}
.legend-table {{ border: 1px solid #888; }}
.legend-table td {{ border: 1px solid #888; padding: 5px 9px; font-size: 11.5px; }}
.legend-table tr:nth-child(even) {{ background: #f7f7f8; }}
.witness-row {{ display: flex; gap: 40px; margin-top: 6px; font-size: 11px; }}
"""
)


def _blank(value, width_class: str = "") -> str:
    if value:
        return f"<b>{value}</b>"
    return f'<span class="blank {width_class}"></span>'


def _context(scheme_file: SchemeFile, db: Session) -> dict:
    farmer = db.get(Farmer, scheme_file.farmer_id)
    parcel = db.get(LandParcel, scheme_file.land_parcel_id) if scheme_file.land_parcel_id else None
    crop = db.get(Crop, scheme_file.crop_id) if scheme_file.crop_id else None
    scheme = db.get(Scheme, scheme_file.scheme_id)
    company = (
        db.get(ManufacturingCompany, scheme_file.manufacturing_company_id)
        if scheme_file.manufacturing_company_id
        else None
    )
    design = db.query(Design).filter(Design.scheme_file_id == scheme_file.id).first()

    village = parcel.village_id if parcel else None
    from app.models import Village

    village_name = None
    taluka_name = None
    district_name = None
    if parcel:
        if parcel.village_id:
            v = db.get(Village, parcel.village_id)
            village_name = v.name_en if v else None
        from app.models import District, Taluka

        if parcel.taluka_id:
            tk = db.get(Taluka, parcel.taluka_id)
            taluka_name = tk.name_en if tk else None
        if parcel.district_id:
            d = db.get(District, parcel.district_id)
            district_name = d.name_en if d else None

    return {
        "farmer": farmer,
        "parcel": parcel,
        "crop": crop,
        "company": company,
        "design": design,
        "scheme_name_mr": scheme.name_mr if scheme else None,
        "village_name": village_name or (farmer.address if farmer else None),
        "taluka_name": taluka_name,
        "district_name": district_name,
        "financial_year": scheme_file.financial_year,
    }


def _field_layout_diagram(parcel: LandParcel | None, design: Design | None, db: Session) -> str:
    """The marked-corners field diagram shared by every scheme's own
    layout+certificate paper (POCRA's Annexure-6, PMKSY's unnumbered
    "संकल्प आराखडा व प्रमाणपत्र") -- built once here so a second scheme's
    paper reuses the real survey geometry/rendering instead of a second,
    drifting copy of it (the project's own FieldPlot/DesignCanvas
    duplication mistake this is written to avoid repeating). Returns ""
    when there aren't at least 3 marked corners to draw from.
    """
    # --- diagram: real rectangle from the marked corners, with a small
    # representative (not exhaustive -- the source document itself only
    # draws a handful of illustrative laterals, not all of them) set of
    # submain/lateral tick marks. Styling (grid backdrop, navy ink, a
    # dashed main line distinct from the solid submains, all four corner
    # GPS pins) matches a real reference technical-drawing layout checked
    # against this build -- see TEST_REPORT.md's papers-styling entry --
    # the survey geometry itself (corners, side lengths, projection) is
    # untouched, only how it's drawn.
    diagram_svg = ""
    if parcel and len(parcel.corners) >= 3:
        pts = [{"latitude": c.latitude, "longitude": c.longitude} for c in parcel.corners]
        field = geometry.project_corners(pts)
        side_lengths = geometry.side_lengths_m(field)
        xs = [p[0] for p in field.points_m]
        ys = [p[1] for p in field.points_m]
        min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
        w, h = max_x - min_x, max_y - min_y
        pad = max(w, h) * 0.12 + 2
        view_box = f"{min_x - pad} {-(max_y + pad)} {w + 2*pad} {h + 2*pad}"
        ink = "#1c3f6e"

        submain_lines = db.query(DesignLine).filter(DesignLine.design_id == design.id, DesignLine.line_type == "submain").all() if design else []
        n_sub = max(len(submain_lines), 1)
        sub_svg = ""
        for i in range(n_sub):
            x = min_x + w * (i + 1) / (n_sub + 1)
            sub_svg += f'<line x1="{x}" y1="{-min_y}" x2="{x}" y2="{-max_y}" stroke="{ink}" stroke-width="{w/220}" />'
            for k in range(1, 6):
                y = min_y + h * k / 6
                sub_svg += f'<line x1="{x}" y1="{-y}" x2="{x - w*0.08}" y2="{-y}" stroke="{ink}" stroke-width="{w/500}" />'
                sub_svg += f'<line x1="{x}" y1="{-y}" x2="{x + w*0.08}" y2="{-y}" stroke="{ink}" stroke-width="{w/500}" />'
            sub_svg += f'<line x1="{x - w*0.015}" y1="{-min_y}" x2="{x + w*0.015}" y2="{-(min_y - h*0.02)}" stroke="{ink}" stroke-width="{w/300}" />'

        well_x, well_y = min_x, min_y
        # Main line: dashed, well -> field edge -- visually distinct from
        # the solid submains, matching the legend's own "मेन लाईन" symbol.
        main_line_svg = f'<line x1="{well_x}" y1="{-well_y}" x2="{well_x}" y2="{-(min_y + h*0.18)}" stroke="{ink}" stroke-width="{w/280}" stroke-dasharray="{w/45},{w/90}" />'
        well_svg = (
            f'<circle cx="{well_x}" cy="{-well_y}" r="{w/55}" fill="#fff" stroke="{ink}" stroke-width="{w/280}" />'
            f'<circle cx="{well_x}" cy="{-well_y}" r="{w/260}" fill="{ink}" />'
        )

        fs = max(w, h) / 45
        grid_step = max(w, h) / 22
        corner_labels = ""
        if len(parcel.corners) >= 4:
            corner_labels = (
                f'<text x="{min_x}" y="{-(min_y - pad*0.3)}" font-size="{fs*0.8}" fill="{ink}">{parcel.corners[3].latitude:.5f}, {parcel.corners[3].longitude:.5f}</text>'
                f'<text x="{max_x}" y="{-(min_y - pad*0.3)}" font-size="{fs*0.8}" fill="{ink}" text-anchor="end">{parcel.corners[2].latitude:.5f}, {parcel.corners[2].longitude:.5f}</text>'
            )
        diagram_svg = f"""
<svg viewBox="{view_box}" style="width:100%; height:360px; background:#fff;">
  <defs>
    <pattern id="fieldGrid" width="{grid_step}" height="{grid_step}" patternUnits="userSpaceOnUse">
      <path d="M {grid_step} 0 L 0 0 0 {grid_step}" fill="none" stroke="#dfe6ee" stroke-width="{w/1200}" />
    </pattern>
  </defs>
  <rect x="{min_x - pad}" y="{-(max_y + pad)}" width="{w + 2*pad}" height="{h + 2*pad}" fill="url(#fieldGrid)" />
  <rect x="{min_x}" y="{-max_y}" width="{w}" height="{h}" fill="none" stroke="{ink}" stroke-width="{w/220}" />
  {main_line_svg}
  {sub_svg}
  {well_svg}
  <text x="{well_x + w*0.02}" y="{-(well_y + h*0.04)}" font-size="{fs}" fill="{ink}">विहीर</text>
  <text x="{min_x}" y="{-(max_y + pad*0.3)}" font-size="{fs*0.8}" fill="{ink}">{parcel.corners[0].latitude:.5f}, {parcel.corners[0].longitude:.5f}</text>
  <text x="{max_x}" y="{-(max_y + pad*0.3)}" font-size="{fs*0.8}" fill="{ink}" text-anchor="end">{parcel.corners[1].latitude:.5f}, {parcel.corners[1].longitude:.5f}</text>
  {corner_labels}
  <text x="{min_x + w/2}" y="{-(max_y + pad*0.55)}" font-size="{fs}" text-anchor="middle" fill="{ink}" font-weight="bold">{side_lengths[0]:.3f} मी.</text>
  <text x="{min_x + w/2}" y="{-(min_y - pad*0.5)}" font-size="{fs}" text-anchor="middle" fill="{ink}" font-weight="bold">{side_lengths[2]:.3f} मी.</text>
  <text x="{min_x - pad*0.35}" y="{-(min_y + h/2)}" font-size="{fs}" text-anchor="middle" fill="{ink}" font-weight="bold" transform="rotate(-90 {min_x - pad*0.35} {-(min_y + h/2)})">{side_lengths[3] if len(side_lengths) > 3 else side_lengths[1]:.3f} मी.</text>
  <text x="{max_x + pad*0.35}" y="{-(min_y + h/2)}" font-size="{fs}" text-anchor="middle" fill="{ink}" font-weight="bold" transform="rotate(90 {max_x + pad*0.35} {-(min_y + h/2)})">{side_lengths[1]:.3f} मी.</text>
  <g transform="translate({max_x + pad*0.55} {-(max_y - pad*0.05)})">
    <line x1="0" y1="0" x2="0" y2="{-pad*0.5}" stroke="{ink}" stroke-width="{w/400}" />
    <path d="M {-w/220} {-pad*0.35} L 0 {-pad*0.55} L {w/220} {-pad*0.35} Z" fill="{ink}" />
    <text x="0" y="{pad*0.15}" font-size="{fs*1.1}" text-anchor="middle" font-weight="bold" fill="{ink}">N</text>
  </g>
</svg>"""
    return diagram_svg


def render_annexure_6(scheme_file: SchemeFile, db: Session) -> str:
    ctx = _context(scheme_file, db)
    farmer, parcel, crop, company, design = ctx["farmer"], ctx["parcel"], ctx["crop"], ctx["company"], ctx["design"]

    rep_name = _blank(company.technical_representative_name if company else None, "wide")
    company_line = _blank(company.name if company else None, "wide")

    area_ha = scheme_file.irrigation_area_ha
    area_str = f"{area_ha:g}" if area_ha else ""
    gat_no = parcel.survey_gat_no if parcel else "-"

    diagram_svg = _field_layout_diagram(parcel, design, db)
    corners_info = f"क्षेत्र : {area_ha:g} हे." if diagram_svg else ""

    control_valve_qty = _boq_qty(db, scheme_file.id, "Control Ball Valve")
    flush_valve_qty = _boq_qty(db, scheme_file.id, "Flush Valve")

    return f"""<div class="paper mr-doc">
<h1>परिशिष्ट - ६</h1>
<h2>संकल्प आराखडा व प्रमाणपत्र</h2>
<p class="clause">
लाभार्थीचे नाव श्री/सौ. {_blank(farmer.name if farmer else None)} गाव {_blank(ctx['village_name'])}
तालुका {_blank(ctx['taluka_name'])} जि. {_blank(ctx['district_name'])} यांचे शेतातील गट नं. {_blank(gat_no)}
क्षेत्र {area_str} हे. मध्ये सूक्ष्म सिंचन संच घटक बसविणे करिता मी {rep_name} या कंपनीचा
तांत्रिक प्रतिनिधी म्हणून आपले समक्ष तसेच संबंधीत कृषी पर्यवेक्षक यांचे समक्ष सर्वेक्षण केले असून खालील प्रमाणे
आराखडा तयार करण्यात आला असून आपणास सिंचन संच बसविणे करिता उपलब्ध करून देण्यात येत आहे.
</p>
<table style="border:none; margin-bottom:6px;"><tr>
<td style="border:none;">प्रमाण {design.scale_cm_to_m if design else 10:g} सें.मी. = १० मी.</td>
<td style="border:none; text-align:right;">{corners_info}</td>
</tr></table>
{diagram_svg}
<div class="legend-cert">
  <div class="legend">
    <div class="section-heading">सूची</div>
    <table class="legend-table" style="width:100%;">
      <tr><td>विहीर</td><td>○</td></tr>
      <tr><td>फिल्टर</td><td>□</td></tr>
      <tr><td>मेन लाईन</td><td>-------</td></tr>
      <tr><td>सबमेन</td><td>- - - -</td></tr>
      <tr><td>लॅटरल</td><td>——→</td></tr>
      <tr><td>ड्रिपर संख्या</td><td>{design.estimated_drippers if design and design.estimated_drippers else '-'}</td></tr>
      <tr><td>कंट्रोल व्हॉल्व</td><td>{control_valve_qty}</td></tr>
      <tr><td>फ्लश व्हॉल्व</td><td>{flush_valve_qty}</td></tr>
      <tr><td>दोन ओळीतील अंतर</td><td>{scheme_file.row_spacing_m or '-'}</td></tr>
      <tr><td>दोन झाडांतील अंतर</td><td>{scheme_file.plant_spacing_m or '-'}</td></tr>
      <tr><td>एकूण झाड संख्या</td><td>{design.estimated_plants if design and design.estimated_plants else '-'}</td></tr>
    </table>
  </div>
  <div class="cert">
    <div class="section-heading" style="text-align:center;">प्रमाणपत्र</div>
    वरीलप्रमाणे आराखडा शेतक-यांने दिलेला पाणी परिक्षण अहवाल तसेच पाणी उपलब्धता, डिझेल/ विद्युत मोटारीची क्षमता,
    मातीचा प्रकार, घ्यावयाचे पीक, जमिनीचा चढउतार, पाण्याच्या सुविधेपासुन ठिबक/तुषार सिंचन संचाचे अंतर इ.
    माहितीच्या आधारे व प्रत्यक्ष पाहणी करून तयार केलेले आहे. ठिबक सिंचन संच व्यवस्थित चालण्याच्या दृष्टीने वरील
    आराखडा तांत्रिक व आर्थिकदृष्ट्या योग्य आहे.
    <div style="margin-top:24px;">सही : <span class="blank wide"></span></div>
    <div style="margin-top:16px;">प्रतिनिधीचे नाव : {rep_name}</div>
    <div style="margin-top:16px;">कंपनीचे नाव / शिक्का : {company_line}</div>
  </div>
</div>
</div>"""


def render_annexure_5(scheme_file: SchemeFile, db: Session) -> str:
    ctx = _context(scheme_file, db)
    farmer, parcel, crop = ctx["farmer"], ctx["parcel"], ctx["crop"]
    gat_no = parcel.survey_gat_no if parcel else "-"
    area_ha = scheme_file.irrigation_area_ha
    area_str = f"{area_ha:g}" if area_ha else ""

    scheme_name = ctx["scheme_name_mr"]
    scheme_html = f"<b>{scheme_name}</b>" if scheme_name else _blank(None, "wide")

    return f"""<div class="paper mr-doc">
<h1>परिशिष्ट ५</h1>
<h2>काम पूर्णत्वाचा दाखला</h2>
<p style="text-align:center; font-weight:bold; font-size:12px;">
वितरक/कंपनीचे तांत्रिक प्रतिनिधी व शेतकरी यांनी संयुक्तपणे द्यावयाचा सूक्ष्म सिंचन संचाचा पूर्णत्वाचा दाखला.</p>
<p class="clause">
आम्ही मार्गदर्शक सुचनेतील मापदंडानुसार व संमतीनुसार खालील सही करणार लिहून देतो की, {scheme_html}
सन {_blank(ctx['financial_year'])} अंतर्गत लाभार्थी श्री/श्रीमती {_blank(farmer.name if farmer else None)}
मौजे {_blank(ctx['village_name'])} ता. {_blank(ctx['taluka_name'])} जि. {_blank(ctx['district_name'])} यांचे शेतावर
सर्वे नं./ गट नं. {_blank(gat_no)} मध्ये एकूण क्षेत्र {area_str} (हे.) वर पिकाचे नाव
{_blank(crop.name_mr if crop else None)} आज दिनांक {_blank(scheme_file.completion_date)} ठिबक/तुषार सिंचन संच उभारणी
पुर्वसंमती, योजनेच्या मार्गदर्शक सुचना व आराखड्यानुसार कार्यान्वित करुन दिला आहे.
</p>
<table style="border:none;"><tr>
<td style="border:none;">दिनांक : <span class="blank"></span></td>
<td style="border:none;">ठिकाण : {_blank(ctx['village_name'])}</td>
</tr></table>
<div class="sig-row">
  <div class="sig"><div class="sig-line">(कंपनी तांत्रिक प्रतिनिधी/अभियंता नाव)</div></div>
  <div class="sig"><div class="sig-line">(वितरकाचे नाव)</div></div>
</div>
<p class="clause" style="margin-top:30px;">
मी श्री/श्रीमती {_blank(farmer.name if farmer else None)} मौजे {_blank(ctx['village_name'])} ठिबक सिंचन/तुषार सिंचन
संच माझ्या शेतावरील वितरक यांनी उभारणी केली असुन मी स्वत: कार्यान्वित करुन खात्री केली आहे. तरी माझा प्रस्ताव
अनुदानासाठी तात्काळ सादर करण्यात यावा.
</p>
<div class="sig-row" style="justify-content:center;">
  <div class="sig" style="width:60%;"><div class="sig-line">(शेतकऱ्याचे नाव)<br/><b>{farmer.name if farmer else ''}</b></div></div>
</div>
</div>"""


def render_annexure_7(scheme_file: SchemeFile, db: Session) -> str:
    ctx = _context(scheme_file, db)
    farmer, parcel, crop = ctx["farmer"], ctx["parcel"], ctx["crop"]
    gat_no = parcel.survey_gat_no if parcel else "-"
    area_ha = scheme_file.irrigation_area_ha
    area_str = f"{area_ha:g}" if area_ha else ""
    pump_capacity_str = f"{scheme_file.pump_capacity_hp:g}" if scheme_file.pump_capacity_hp else None
    irrigation_source_mr = IRRIGATION_SOURCE_MR.get(scheme_file.irrigation_source or "", _blank(scheme_file.irrigation_source))
    power_mr = "विद्युत मोटार" if (scheme_file.power_source or "").lower().startswith("electric") else _blank(scheme_file.power_source)

    witnesses = ""
    for i in (1, 2):
        name = getattr(scheme_file, f"witness{i}_name", None)
        village = getattr(scheme_file, f"witness{i}_village", None)
        witnesses += (
            f'<div class="witness-row">'
            f'<span>नाव {_blank(name, "wide")}</span>'
            f'<span>रा. {_blank(village)}</span>'
            f'<span>सही <span class="blank"></span></span></div>'
        )

    return f"""<div class="paper mr-doc">
<h1>परिशिष्ट -७</h1>
<h2>(शेतकऱ्याने द्यावयाचे हमीपत्र)</h2>
<p class="clause">
मी {_blank(farmer.name if farmer else None)} रा. {_blank(ctx['village_name'])} ता. {_blank(ctx['taluka_name'])}
जि. {_blank(ctx['district_name'])} दि. {_blank(scheme_file.application_date)} रोजी स.न. {_blank(gat_no)} मधील
{area_str} हेक्टर क्षेत्रावर {_blank(crop.name_mr if crop else None)} पिकासाठी ठिबक/तुषार सिंचन
संचाच्या अनुदानासाठी अर्ज केला आहे. योजनेचा लाभ घेणेकरीता माझी निवड झाली असुन मी खालील प्रमाणे हमीपत्र देत आहे.
</p>
<p style="font-weight:bold;">मी सत्य प्रतिज्ञेवर प्रमाणित करतो की,</p>
<p class="clause">१) माझा शेतकरी ओळख क्रमांक {_blank(farmer.farmer_identity_number if farmer else None)} असुन शेतकरी
ओळखक्रमांकाकरीता जोडलेली सर्व कागदपत्रे बरोबर आहेत, याची सर्व जबाबदारी माझी राहील. मी पुर्वसंमती मिळाले नंतर
ठिबक/तुषार सिंचन संच उभारणी करुन खालील कागदपत्रे ऑनलाईन पद्धतीने सादर करेन. अ) कंपनी प्रतिनिधीने तयार केलेला सूक्ष्म
सिंचन आराखडा व प्रमाणपत्र ब) बिलाची प्रत (देयक) क) कार्य पुर्णत्वाचा दाखला.</p>
<p class="clause">२) सदर ठिबक/तुषार सिंचनासाठी आवश्यक असलेली सिंचनाची सुविधा — {irrigation_source_mr} — माझ्याकडे
उपलब्ध आहे.</p>
<p class="clause">३) ठिबक/तुषार सिंचनाच्या आवश्यक असलेली उर्जा साधने पुढीलप्रमाणे {_blank(pump_capacity_str)}
एचपी पंप ({power_mr}) माझ्याकडे उपलब्ध असुन अधिकृत विद्युत जोडणीची सुविधा उपलब्ध आहे.</p>
<p class="clause">४) ज्या क्षेत्रासाठी ठिबक/तुषार सिंचनाच्या साठी अर्ज केला आहे त्या क्षेत्रावर यापुर्वी ७ वर्षांमध्ये मी
शासनाच्या कोणत्याही योजनेतुन ठिबक/तुषार संचाचा अनुदानाचा लाभ घेतला नाही.</p>
<p class="clause">५) ज्या क्षेत्रासाठी ठिबक/तुषार सिंचन संचाच्या अनुदानाची मागणी केली आहे त्यासह एकूण ५ हे. क्षेत्रापेक्षा
जास्त क्षेत्रासाठी तसेच माझ्या एकूण जमीन धारणेपैकी (७-अ नुसार) जास्त क्षेत्रासाठी ठिबक/तुषार सिंचन अनुदानाचा लाभ घेत
नाही.</p>
<p class="clause">६) संयुक्त ७-१२ मध्ये इतर खातेदारांचा काही वाद निर्माण झाल्यास त्याची सर्वस्वी जबाबदारी माझी
राहील.</p>
<p class="clause">७) मी कृषी आयुक्तालय पुणे येथे माझ्या जिल्ह्याकरीता नोंदनोणीकृत असलेल्या सूक्ष्म सिंचन उत्पादक
कंपनीच्या अधिकृत वितरकाचे कोटेशन मला वितरक/उत्पादक प्रतिनिधी यांनी समजावून सांगितले असुन त्यामध्ये नमुद सर्व
साहित्याचे दर मला मान्य आहेत व सदर साहित्य योग्य दर्जाचे असल्याची मी खात्री करून ते स्विकारेल.</p>
<p class="clause">८) उत्पादक/वितरक यांचेकडुन संच उभारणी झाले नंतर त्यांचेकडुन मिळणाऱ्या मराठी भाषेतील संच देखभाल
मार्गदर्शक पुस्तिका (Operational &amp; Maintenance Manual) मला उपलब्ध करुन देण्यात आलेनंतर व मार्गदर्शक
पुस्तिकेमध्ये नमुद केलेल्या सुचनांचे पालन मी करेल.</p>
<p class="clause">९) अनुदान ठिबक/तुषार सिंचनाच्या साठी प्राप्त झाले नंतर पुढील ७ वर्षापर्यंत सदर संच सुस्थितीत
ठेवण्याची व वापरात ठेवण्याची माझी जबाबदारी असुन मी त्यांची कोणालाही भागीदार/विक्री करणार नाही.</p>
<p class="clause">१०) ठिबक/तुषार सिंचन संचाच्या कंपनीच्या इंजिनियरने करुन द्यावयाच्या आराखड्यासाठी आवश्यक
कागदपत्रे/माहिती, उदा. माती, पाणी परिक्षण अहवाल, विद्युत मोटार/डिझेल इंजिन क्षमता, सिंचन सुविधेपासुन ठिबक/तुषार
सिंचन संचाचे अंतर, हेड, घ्यावयाचे पिक, पाणी उपलब्धता इ. सर्व तांत्रीक बाबींची माहिती त्यांना उपलब्ध करुन द्यायची
जबाबदारी माझी असुन त्यांनी तयार केलेल्या आराखड्यामध्ये मी कोणताही बदल करणार नाही.</p>
<p class="clause">११) उत्पादक कंपनी किंवा त्यांचे प्रतीनिधीसोबत विहित नमुन्यातील साध्या कागदावरील करारनामा मी करुन
घेतला असुन तो माझ्याकडे ठेवला आहे.</p>
<p class="clause">१२) अंमलबजावणी यंत्रणेच्या अधिकारी/अधिकाऱ्यांना सदरचा संच तपासणी करण्यामध्ये माझी मुभा आहे. मी संच
तपासणीसाठी कोणत्याही प्रकारचा अडथळा अथवा हरकत करणार नाही. तपासणीसाठी अडथळा निर्माण केल्यास मी अनुदान मिळण्यास
अपात्र राहीन व चुकीचा प्रस्ताव करुन अनुदान काढले असल्याचे आढळल्यास मिळालेले अनुदान वसुल करण्याची व पुढील कायदेशीर
प्रक्रीयेस मी पात्र राहील याची मला जाणीव आहे.</p>
<p class="clause">१३) प्रधानमंत्री राष्ट्रीय कृषी विकास योजना व इतर पुरक योजनेत सूक्ष्म सिंचन घटकाचा लाभ मिळणेसाठी
सादर केलेली कागदपत्रे खरी आहेत. वरील सर्व माहिती सत्यप्रतिज्ञेवर प्रमाणून करून देत आहे. सदर माहिती खोटी आढळुन
आल्यास, भारतीय दंड संहिता अन्वये आणि किंवा संबंधीत कायद्यानुसार माझ्यावर खटला भरला जाईल व त्यानुसार मी शिक्षेस पात्र
राहील याची मला पुर्ण जाणीव आहे. तरी माझ्या अर्जाच्या अनुदानासाठी विचार करावा ही विनंती.</p>
<table style="border:none; margin-top:20px;"><tr>
<td style="border:none;">दिनांक : <span class="blank"></span></td>
<td style="border:none; text-align:right;">सही : <span class="blank"></span></td>
</tr><tr>
<td style="border:none;">स्थळ : {_blank(ctx['village_name'])}</td>
<td style="border:none; text-align:right;">शेतकऱ्याचे नाव : <b>{farmer.name if farmer else ''}</b></td>
</tr></table>
<p style="font-weight:bold; margin-top:16px;">साक्षीदार :</p>
{witnesses}
</div>"""


# ---- PMKSY (Pradhan Mantri Krishi Sinchayee Yojana / "DBT") papers --
# transcribed verbatim from a real filled MahaDBT set the shop owner
# supplied (Dbt_File.pdf). These are genuinely different documents from
# POCRA's own Annexure 5/6/7 above (different numbering -- "Parishishta"
# not "Annexure" -- different legal wording throughout, e.g. clause 9's
# upkeep period is 5 years here vs. POCRA's 7), not a reuse of them, as
# an earlier build of this app had incorrectly assumed before the real
# documents were available. One line from the source PDF's completion
# certificate ("बिल व फाईल बनवण्यासाठी संपर्क करा बादल परदेशी मो. ...")
# is deliberately dropped: it's a third party's own name/phone number
# added to that one filled sample, not official government form text,
# and has no place on this shop's own printed papers.


def render_pmksy_layout_certificate(scheme_file: SchemeFile, db: Session) -> str:
    ctx = _context(scheme_file, db)
    farmer, parcel, design = ctx["farmer"], ctx["parcel"], ctx["design"]
    area_ha = scheme_file.irrigation_area_ha
    area_ha_str = f"{area_ha:g}" if area_ha else ""
    gat_no = parcel.survey_gat_no if parcel else None

    diagram_svg = _field_layout_diagram(parcel, design, db)

    return f"""<div class="paper mr-doc">
<h2>संकल्प आराखडा व प्रमाणपत्र</h2>
{diagram_svg}
<table style="border:none;"><tr>
<td style="border:none;">शेतक-याचे नांव : {_blank(farmer.name if farmer else None, "wide")}</td>
<td style="border:none;">प्लॉट- पिक : {_blank(None, "wide")}</td>
</tr><tr>
<td style="border:none;">गांव : {_blank(ctx['village_name'])} ता. {_blank(ctx['taluka_name'])}</td>
<td style="border:none;">Scale : 1 c.m. = {design.scale_cm_to_m if design else 10:g} मी.</td>
</tr><tr>
<td style="border:none;">जि. {_blank(ctx['district_name'])}</td>
<td style="border:none;">दोन लॅटरलमधील अंतर : {scheme_file.row_spacing_m or _blank(None)} मी.</td>
</tr><tr>
<td style="border:none;"></td>
<td style="border:none;">दोन ड्रिपरमधील अंतर : {scheme_file.plant_spacing_m or _blank(None)} मी.</td>
</tr><tr>
<td style="border:none;"></td>
<td style="border:none;">एकूण ड्रिपर : {design.estimated_drippers if design and design.estimated_drippers else _blank(None)}</td>
</tr><tr>
<td style="border:none;"></td>
<td style="border:none;">क्षेत्र : {area_ha_str or _blank(None)} हे.</td>
</tr><tr>
<td style="border:none;"></td>
<td style="border:none;">गट नं. : {_blank(gat_no)}</td>
</tr></table>
<p style="text-align:center; font-weight:bold;">कंपनीच्या प्रतिनिधीने संकल्प चित्रावर द्यावयाचे प्रमाणपत्र</p>
<p class="clause">
वरीलप्रमाणे संकल्पचित्र शेतक-याने दिलेला पाणी परिक्षण अहवाल तसेच पाणी उपलब्धता, डिझेल/विद्युत मोटारीची क्षमता
मातीचा प्रकार घ्यावयाचे पिक, जमिनीचा चढ उतार, पाण्याच्या सुविधेपासुन सुक्ष्म संचाचे अंतर इ. माहितीच्या आधारे व
प्रत्यक्ष शेतपरिस्थितीची पाहणी करुन तयार केलेले आहे. सुक्ष्म सिंचन संच चालविण्याच्या दृष्टिने वरील संकल्प चित्र
तांत्रिकदृष्ट्या योग्य आहे.
</p>
<table style="border:none;"><tr>
<td style="border:none;">दिनांक : <span class="blank"></span></td>
<td style="border:none; text-align:right;">सही : <span class="blank"></span></td>
</tr><tr>
<td style="border:none;">ठिकाण : <span class="blank"></span></td>
<td style="border:none; text-align:right;">Sales Engineer</td>
</tr></table>
</div>"""


def render_pmksy_moka_inspection(scheme_file: SchemeFile, db: Session) -> str:
    """Parishishta-02's field-use MOKA inspection checklist. The source
    document's own "बिलाप्रमाणे"/"प्रत्यक्षात" value columns are that one
    sample's own actual bill figures, filled in by hand during a real
    inspection -- never a fixed table to print as if universal, so every
    data cell here stays blank for the inspecting officer to fill, the
    same way POCRA's own papers leave a signature or a date blank."""
    ctx = _context(scheme_file, db)
    farmer, crop = ctx["farmer"], ctx["crop"]
    area_ha = scheme_file.irrigation_area_ha
    area_str = f"{area_ha:g}" if area_ha else ""

    rows = [
        ("1", "स्क्रिन फिल्टर", "30m3/hr", "नग"),
        ("2", "व्हेंच्युरी व मेट्रिकोड", '3/4"', "नग"),
        ("3", "एयर रिलीज व्हाल्व", '1"/1.5"/2"', "नग"),
        ("4", "नॉन रिटर्न व्हाल्व", '1"/1.5"/2.5"', "नग"),
        ("5", "वायपास असेंब्ली", '2.5"x2", 2"x1.5"', "नग"),
        ("6", "PVC. पाईप (वर्ग-2)", "50/63/75/90 MM", "मीटर"),
        ("7", "प्लेन लॅटरल (वर्ग-2)", "12/16/20 MM", "मीटर"),
        ("8", "इमीटिंग पाईप (वर्ग-2)", "12mm/4LPH/0.4Mtr", "मीटर"),
        ("9", "रेग्युलेटेड/नॉन रेग्युलेटेड", "", "मीटर"),
        ("10", "इमीटिंग पाईप (वर्ग-2)", "16mm/4LPH/0.4Mtr", "मीटर"),
        ("11", "इमीटिंग पाईप (वर्ग-1)", "20mm/4LPH", "मीटर"),
        ("12", "इमीटर/ड्रीपर", "4LPH/8LPH", "नग"),
        ("13", "कंट्रोल व्हाल्व", "63mm/75mm", "नग"),
        ("14", "फ्लश व्हाल्व", "63mm/75mm", "नग"),
        ("16", "फिटिंग व असेसरीज", "", ""),
    ]
    item_rows = "".join(
        f"<tr><td>{n}</td><td>{name}</td><td>{size}</td><td>{unit}</td>"
        f"<td></td><td></td><td></td><td></td><td></td><td></td></tr>"
        for n, name, size, unit in rows
    )

    return f"""<div class="paper mr-doc">
<h1>परिशिष्ट-02</h1>
<h2>ठिबक सिंचन/ मिनी व मायक्रो स्प्रिंकलर संच- मोका तपासणी</h2>
<table style="border:none;"><tr><td style="border:none;">शेतक-याचे नाव : {_blank(farmer.name if farmer else None, "wide")}</td></tr></table>
<table style="border:none;"><tr>
<td style="border:none;">पिकाचे नाव : {_blank(crop.name_mr if crop else None)}</td>
<td style="border:none;">तपासणी दि. <span class="blank"></span></td>
<td style="border:none;">क्षेत्र(हे.) : {area_str or _blank(None)}</td>
</tr></table>
<table>
<thead><tr>
<th rowspan="2">अ क्र</th><th rowspan="2">साहित्याचे नाव</th><th rowspan="2">साईज/क्षमता</th><th rowspan="2">परिमाण</th>
<th colspan="3">बिलाप्रमाणे</th><th colspan="3">प्रत्यक्षात</th>
</tr><tr>
<th>सि.एम.एल. नं.</th><th>बॅच नं.</th><th>मी/संख्या</th>
<th>सि.एम.एल. नं.</th><th>बॅच नं.</th><th>मी/संख्या</th>
</tr></thead>
<tbody>{item_rows}</tbody>
</table>
<p style="font-size:10.5px; margin-top:8px;">शेरा : मापदंडानुसार खर्च मर्यादा-</p>
<table style="border:none;"><tr>
<td style="border:none;">मी <span class="blank wide"></span> कृषी पर्यवेक्षक, सजा <span class="blank"></span> ता.</td>
</tr></table>
<p style="font-size:10.5px;">
प्रमाणित करतो की, वरीलप्रमाणे मोका तपासणी केलेली असून क्षेत्र परीस्थिती प्रमाणे बरोबर आहे, तसेच मी मोका तपासणी
बरोबरच दि. <span class="blank"></span> जिओ टॅगिंग केले आहे सादर प्रकरण <span class="blank"></span> हे. क्षेत्रासाठीच्या
अनुदानासाठी शिफारस करण्यात येत आहे.
</p>
<div class="sig-row">
  <div class="sig"><div class="sig-line">लाभार्थी स्वाक्षरी / अंगठा</div></div>
  <div class="sig"><div class="sig-line">कृषी पर्यवेक्षक</div></div>
</div>
</div>"""


def render_pmksy_undertaking(scheme_file: SchemeFile, db: Session) -> str:
    ctx = _context(scheme_file, db)
    farmer, parcel, crop = ctx["farmer"], ctx["parcel"], ctx["crop"]
    gat_no = parcel.survey_gat_no if parcel else "-"
    area_ha = scheme_file.irrigation_area_ha
    area_str = f"{area_ha:g}" if area_ha else ""
    pump_capacity_str = f"{scheme_file.pump_capacity_hp:g}" if scheme_file.pump_capacity_hp else None
    power_mr = "विद्युत मोटर्स" if (scheme_file.power_source or "").lower().startswith("electric") else _blank(scheme_file.power_source)

    return f"""<div class="paper mr-doc">
<h1>परिशिष्ट – 7</h1>
<h2>(शेतकऱ्याने द्यावयाचे हमीपत्र)</h2>
<p class="clause">
मी {_blank(farmer.name if farmer else None, "wide")} रा. {_blank(ctx['village_name'])} ता. {_blank(ctx['taluka_name'])}
जि. {_blank(ctx['district_name'])} दि. {_blank(scheme_file.application_date)} रोजी स.न. {_blank(gat_no)} मधील
{area_str or _blank(None)} हेक्टर क्षेत्रावर. {_blank(crop.name_mr if crop else None)} पिकासाठी ठिबक/तुषार सिंचन
संचाच्या अनुदानासाठी अर्ज केला आहे. योजनेचा लाभ घेणेकरीता माझी निवड झाली असून मी खालील प्रमाणे हमीपत्र देत आहे.
</p>
<p style="font-weight:bold;">मी सत्य प्रतिज्ञावर प्रमाणित करतो की,</p>
<p class="clause">1) माझा शेतकरी ओळख क्रमांक {_blank(farmer.farmer_identity_number if farmer else None, "wide")} असून
शेतकरी ओळखक्रमांकाकरिता जोडलेले सर्व कागदपत्रे बरोबर आहेत, याची सर्व जबाबदारी माझी राहील. मी पूर्वसंमती मिळाले नंतर
ठिबक/तुषार सिंचन संच उभारणी करून खालील कागदपत्रे ऑनलाईन पद्धतीने सादर करेन. अ) कंपनीत प्रतिनिधीने तयार केलेला सूक्ष्म
सिंचन आराखडा व प्रमाणपत्र. ब) बिलाची प्रत (देयक). क) कार्य पूर्णत्वाचा दाखला.</p>
<p class="clause">2) सदर ठिबक/तुषार सिंचनाच्या साठी आवश्यक असलेली सिंचनाची सोय: विहीर/कॅनाल/शेततळे/सामुदायिक सिंचन
सुविधा माझ्याकडे उपलब्ध आहे.</p>
<p class="clause">3) ठिबक/तुषार सिंचनाच्या साठी आवश्यक असलेली ऊर्जा साधने पुढीलपैकी {_blank(pump_capacity_str)}
पंप ({power_mr}) माझ्याकडे उपलब्ध असून अधिकृत विद्युत जोडणीची सुविधा उपलब्ध आहे.</p>
<p class="clause">4) ज्या क्षेत्रासाठी ठिबक/तुषार सिंचन संच बसविणे आहे त्या क्षेत्रावर यापूर्वी 7 वर्षांमध्ये मी
शासनाच्या कोणत्याही योजनेतून ठिबक/तुषार संचाच्या अनुदानाचा लाभ घेतला नाही.</p>
<p class="clause">5) ज्या क्षेत्रासाठी ठिबक/तुषार सिंचन संचाच्या अनुदानाची मागणी केली आहे त्यासह एकूण 5 हे.
क्षेत्रापेक्षा जास्त क्षेत्रासाठी तसेच माझ्या एकूण जमीन धारणेपैकी (8-अ नुसार) जास्त क्षेत्रासाठी ठिबक/तुषार सिंचन
अनुदानाचा लाभ घेत नाही.</p>
<p class="clause">6) संयुक्त 7/12 मध्ये इतर खातेदारांकडून काही वाद निर्माण झाल्यास त्याची सर्व जबाबदारी माझी
राहील.</p>
<p class="clause">7) मी कृषी आयुक्तालय पुणे येथे माझ्या जिल्ह्याकरिता नोंदणीकृत असलेल्या सूक्ष्म सिंचन उत्पादक
कंपनीच्या अधिकृत वितरकाचे कोटेशन मला वितरक/उत्पादक प्रतिनिधी यांनी समजावून सांगितले असून त्यामध्ये नमूद सर्व
साहित्याचे दर मला मान्य आहेत व सदर साहित्य योग्य दर्जाचे असल्याची मी खात्री करून ते स्विकारेल.</p>
<p class="clause">8) उत्पादक/ वितरक यांच्याकडून संच उभारणी झाल्यानंतर त्यांच्याकडून मिळणाऱ्या प्रस्तावित मराठी
भाषेतील संच देखभाल मार्गदर्शन पुस्तिका (Operational &amp; Maintenance Manual) मला उपलब्ध करून देण्यात आल्यानंतर या
मार्गदर्शक सूचनांमध्ये नमूद केलेल्या सूचनांनी मी पालन करेल.</p>
<p class="clause">9) अनुदान ठिबक/तुषार सिंचनासाठी प्राप्त झाल्या नंतर पुढील 5 वर्षापर्यंत सदर सुस्थितीत ठेवण्याची व
वापरात ठेवण्याची माझी जबाबदारी असून मी त्यांची अथवा त्यातील कोणीही भागवणार/विक्री करणार नाही.</p>
<p class="clause">10) ठिबक/तुषार संचाच्या उत्पादक कंपनीचा इंजिनियरने करून द्यावयाच्या आराखड्यासाठी आवश्यक
कागदपत्रे/माहिती, उदा. माती, पाणी परीक्षण अहवाल, विद्युत मोटार/डिझेल इंजिन क्षमता, सिंचन सुविधेपासून ठिबक/तुषार
सिंचन संचाचे अंतर, हेड, घ्यावयाचे पीक, पाणी उपलब्ध इ. सर्व तांत्रिक बाबींची माहिती त्यांना उपलब्ध करून द्यायची
जबाबदारी माझी असून त्यांनी तयार केलेल्या आराखड्यामध्ये मी बदल करणार नाही.</p>
<p class="clause">11) उत्पादक कंपनी किंवा त्यांचे प्रतिनिधी सोबत विहित नमुन्यातील साध्या कागदावर करारनामा मी करून
घेतला असून तो माझ्याकडे ठेवलेला आहे.</p>
<p class="clause">12) अंमलबजावणी यंत्रणेच्या अधिकाऱ्यांना सदरचा संच तपासणी करण्यासाठी माझी मुभा आहे. मी संच
तपासणीसाठी कोणत्याही प्रकारचा अडथळा अथवा हरकत करणार नाही. तपासणीसाठी अडथळा निर्माण केल्यास मी अनुदान मिळण्यास
अपात्र राहीन/चुकीचा प्रस्ताव करून अनुदान काढले असल्यास मिळालेले अनुदान वसूल करण्यास व पुढील कायदेशीर प्रक्रियेस मी
पात्र राहील याची मला जाणीव आहे.</p>
<p class="clause">13) प्रधानमंत्री राष्ट्रीय कृषी विकास योजना व इतर पूरक योजनेत सूक्ष्म सिंचन घटकाचा लाभ मिळणेसाठी
सादर केलेली कागदपत्रे खरी आहेत. वरील सर्व माहिती सत्य प्रतिज्ञेवर प्रमाणित करून देत आहे. सदर माहिती खोटी आढळून
आल्यास, भारतीय दंड संहिता अन्वये आणि किंवा संबंधित कायद्यानुसार माझ्यावर खटला भरला जाईल व त्यानुसार मी शिक्षेस पात्र
राहील याची मला पूर्ण जाणीव आहे. तरी माझ्या अर्जाच्या अनुदानासाठी विचार करावी ही विनंती.</p>
<table style="border:none; margin-top:20px;"><tr>
<td style="border:none;">दिनांक : <span class="blank"></span></td>
<td style="border:none; text-align:right;">स्थळ : {_blank(ctx['village_name'])}</td>
</tr></table>
<div class="sig-row">
  <div class="sig"><div class="sig-line">शेतकऱ्याचे नाव<br/><b>{farmer.name if farmer else ''}</b></div></div>
</div>
<p style="font-weight:bold; margin-top:16px;">साक्षीदार :</p>
<div class="witness-row"><span>नाव {_blank(None, "wide")}</span><span>सही <span class="blank"></span></span></div>
<div class="witness-row"><span>नाव {_blank(None, "wide")}</span><span>सही <span class="blank"></span></span></div>
</div>"""


def render_pmksy_completion_certificate(scheme_file: SchemeFile, db: Session) -> str:
    ctx = _context(scheme_file, db)
    farmer, parcel, crop, company = ctx["farmer"], ctx["parcel"], ctx["crop"], ctx["company"]
    gat_no = parcel.survey_gat_no if parcel else "-"
    area_ha = scheme_file.irrigation_area_ha
    area_str = f"{area_ha:g}" if area_ha else ""
    rep_name = _blank(company.technical_representative_name if company else None, "wide")

    return f"""<div class="paper mr-doc">
<h2>पूर्णत्वाचा दाखला</h2>
<p style="text-align:center; font-weight:bold; font-size:12px;">
वितरक/कंपनीचे तांत्रिक प्रतिनिधी व शेतकरी यांनी संयुक्तपणे द्यावयाचा सूक्ष्म सिंचन संचाचा पूर्णत्वाचा दाखला.</p>
<p class="clause">
आम्ही मार्गदर्शक सुचनेतील मापदंडानुसार व संमतीनुसार खालील सही करणार लिहून देतो की, प्रधानमंत्री राष्ट्रीय कृषी
विकास योजना - प्रति थेंब अधिक पीक (सुक्ष्म सिंचन) सन {_blank(scheme_file.financial_year)} अंतर्गत लाभार्थी
श्री/श्रीमती {_blank(farmer.name if farmer else None, "wide")} मौजे {_blank(ctx['village_name'])}
ता {_blank(ctx['taluka_name'])} जि. {_blank(ctx['district_name'])} यांचे शेतावर सर्वे नं./ गट नं. {_blank(gat_no)}
मध्ये एकूण क्षेत्र {area_str or _blank(None)} (हे.) वर पिकाचे नाव {_blank(crop.name_mr if crop else None)} आज
दिनांक {_blank(scheme_file.completion_date)} ठिबक/तुषार सिंचन संच उभारणी पुर्वसंमती, योजनेच्या मार्गदर्शक सुचना व
आराखड्यानुसार कार्यान्वित करुन दिला आहे.
</p>
<table style="border:none;"><tr>
<td style="border:none;">दिनांक : <span class="blank"></span></td>
<td style="border:none;">ठिकाण : {_blank(ctx['village_name'])}</td>
</tr></table>
<div class="sig-row">
  <div class="sig"><div class="sig-line">कंपनी तांत्रिक प्रतिनिधी/अभियंता नाव<br/>{rep_name}</div></div>
  <div class="sig"><div class="sig-line">वितरकाचे नाव</div></div>
</div>
<p class="clause" style="margin-top:30px;">
मी श्री/श्रीमती {_blank(farmer.name if farmer else None, "wide")} मौजे {_blank(ctx['village_name'])} ठिबक सिंचन/
तुषार सिंचन संच माझ्या शेतावरील वितरक यांनी उभारणी केली असून मी स्वतः कार्यान्वित करून खात्री केली आहे. तरी माझा
प्रस्ताव अनुदानासाठी तात्काळ सादर करण्यात यावा.
</p>
<div class="sig-row" style="justify-content:center;">
  <div class="sig" style="width:60%;"><div class="sig-line">शेतकऱ्याचे नाव<br/><b>{farmer.name if farmer else ''}</b></div></div>
</div>
</div>"""


def render_pmksy_joint_holder_consent(scheme_file: SchemeFile, db: Session) -> str:
    ctx = _context(scheme_file, db)
    farmer, parcel = ctx["farmer"], ctx["parcel"]
    gat_no = parcel.survey_gat_no if parcel else "-"
    area_ha = scheme_file.irrigation_area_ha
    area_str = f"{area_ha:g}" if area_ha else ""

    co_holder_rows = "".join(
        f'<div class="witness-row" style="margin-top:14px;">'
        f'<span>{i}) श्री {_blank(None, "wide")}</span><span>स्वाक्षरी <span class="blank"></span></span></div>'
        f'<div class="witness-row"><span>गाव {_blank(None)}</span><span>ता {_blank(None)}</span><span>जि {_blank(None)}</span></div>'
        for i in (1, 2, 3)
    )

    return f"""<div class="paper mr-doc">
<h1>परिशिष्ट-19</h1>
<h2>सामायिक क्षेत्र असलेल्या शेतकऱ्यांनी इतर खातेदारांची घ्यावयाचे सहमती पत्र</h2>
<table style="border:none;"><tr><td style="border:none; text-align:right;">दि. <span class="blank"></span></td></tr></table>
<p style="font-weight:bold;">संमती पत्र घेऊन घेणार:-</p>
<p class="clause">
मी/ श्रीमती {_blank(farmer.name if farmer else None, "wide")} रा. {_blank(ctx['village_name'])}
ता. {_blank(ctx['taluka_name'])} जि. {_blank(ctx['district_name'])} गट नंबर {_blank(gat_no)} मध्ये
{area_str or _blank(None)} हेक्टर क्षेत्रावर ठिबक / तुषार सिंचन संच अनुदानाचा लाभ घेऊ इच्छितो. गट नंबर {_blank(gat_no)}
मधील {_blank(None)} क्षेत्र सामायिक क्षेत्र असून त्यावर प्रधानमंत्री कृषी सिंचन योजना सन {_blank(scheme_file.financial_year)}
अंतर्गत मिळणारे अनुदान माझ्या नावाने माझ्या आधार संलग्न खात्यावर जमा करण्यासाठी गट नंबर मधील इतर सामायिक खातेदारांचे
सहमती पत्र खालील प्रमाणे देत आहे.
</p>
<p style="font-weight:bold;">संमती पत्र लिहून देणार :-</p>
<p class="clause">
मी / आम्ही स्वखुशीने संमती पत्र लिहून घेतो की गट नंबर {_blank(gat_no)} मधील एकूण {_blank(None)} हेक्टर क्षेत्र सामायिक
क्षेत्र असून आम्ही मी/ श्रीमती {_blank(None, "wide")} रा. {_blank(None)} ता. {_blank(None)} जि. {_blank(None)}
गट नंबर {_blank(gat_no)} मध्ये {_blank(None)} हे. क्षेत्रावर ठिबक / तुषार सिंचन संच उभारणी साठी व सदर क्षेत्रावर
प्रधानमंत्री कृषी सिंचन योजना सन {_blank(scheme_file.financial_year)} अंतर्गत नियमाप्रमाणे मिळणारे शासकीय अनुदान
त्यांच्या नावाने जमा करणे आमची कुठलीही हरकत नाही करिता सदर संमती पत्र देत आहोत.
</p>
<p style="font-weight:bold;">संमती पत्र लिहून देणार</p>
{co_holder_rows}
<div class="sig-row" style="margin-top:40px;">
  <div class="sig"><div class="sig-line">संमती पत्र घेऊन घेणार</div></div>
  <div class="sig"><div class="sig-line">लाभार्थी शेतकऱ्याची स्वाक्षरी<br/>नाव {farmer.name if farmer else ''}<br/>
गाव {ctx['village_name'] or ''} ता {ctx['taluka_name'] or ''} जि {ctx['district_name'] or ''}</div></div>
</div>
</div>"""


def _boq_qty(db: Session, scheme_file_id: int, name: str) -> str:
    item = (
        db.query(BoqItem)
        .filter(BoqItem.scheme_file_id == scheme_file_id, BoqItem.name == name)
        .first()
    )
    if not item:
        return "-"
    return f"{item.quantity:g}"


def render_tax_invoice(scheme_file: SchemeFile, db: Session, lang: str = "mr") -> str:
    L = TAX_INVOICE_LABELS["en" if lang == "en" else "mr"]
    ctx = _context(scheme_file, db)
    farmer, parcel, crop, company = ctx["farmer"], ctx["parcel"], ctx["crop"], ctx["company"]
    invoice = (
        db.query(Invoice)
        .filter(Invoice.scheme_file_id == scheme_file.id)
        .order_by(Invoice.id.desc())
        .first()
    )
    quotation = None
    if not invoice:
        quotation = (
            db.query(Quotation)
            .filter(Quotation.scheme_file_id == scheme_file.id)
            .order_by(Quotation.id.desc())
            .first()
        )

    fixed_items = db.query(BoqItem).filter(BoqItem.scheme_file_id == scheme_file.id, BoqItem.section == "fixed_cost").order_by(BoqItem.sort_order).all()
    fitting_items = db.query(BoqItem).filter(BoqItem.scheme_file_id == scheme_file.id, BoqItem.section == "pvc_fittings").order_by(BoqItem.sort_order).all()

    def rows(items, start):
        html = ""
        total = 0
        for i, item in enumerate(items, start):
            total += item.amount_paise
            html += (
                f"<tr><td>{i}</td><td>{item.name}</td><td>{item.batch_no or ''}</td><td>{item.cml_no or ''}</td>"
                f"<td>{item.size_spec or ''}</td>"
                f"<td>{item.quantity:g}</td><td>{item.unit}</td>"
                f"<td>{rupees(item.govt_rate_paise or 0)}</td><td>{rupees(item.rate_paise)}</td>"
                f"<td>{rupees(item.amount_paise)}</td></tr>"
            )
        return html, total

    fixed_html, fixed_total = rows(fixed_items, 1)
    fitting_html, fitting_total = rows(fitting_items, len(fixed_items) + 1)

    subtotal = fixed_total + fitting_total
    scheme_settings = (
        db.query(SchemeSettings)
        .filter(SchemeSettings.scheme_id == scheme_file.scheme_id, SchemeSettings.business_id == scheme_file.business_id)
        .first()
    )
    default_cgst_pct = scheme_settings.cgst_pct if scheme_settings else 2.5
    default_sgst_pct = scheme_settings.sgst_pct if scheme_settings else 2.5

    if invoice:
        cgst, sgst, grand_total = invoice.cgst_paise, invoice.sgst_paise, invoice.total_paise
        cgst_pct = round(cgst * 100 / subtotal, 2) if subtotal else default_cgst_pct
        sgst_pct = round(sgst * 100 / subtotal, 2) if subtotal else default_sgst_pct
    elif quotation:
        cgst, sgst, grand_total = quotation.cgst_paise, quotation.sgst_paise, quotation.grand_total_paise
        cgst_pct, sgst_pct = quotation.cgst_pct, quotation.sgst_pct
    else:
        # No quotation/invoice created for this file yet -- this printed
        # figure still needs to be the right number, not a placeholder
        # zero, so it's computed here from the scheme's own configured GST
        # rate against the real BOQ subtotal.
        cgst_pct, sgst_pct = default_cgst_pct, default_sgst_pct
        cgst = round(subtotal * cgst_pct / 100)
        sgst = round(subtotal * sgst_pct / 100)
        grand_total = subtotal + cgst + sgst

    invoice_no = invoice.invoice_number if invoice else (quotation.quotation_number if quotation else "-")
    gat_no = parcel.survey_gat_no if parcel else "-"
    area_ha = scheme_file.irrigation_area_ha
    area_str = f"{area_ha:g}" if area_ha else ""
    settings = db.query(Settings).filter(Settings.business_id == scheme_file.business_id).first()

    invoice_date = invoice.date if invoice else (quotation.date if quotation else scheme_file.bill_date)
    crop_name = (crop.name_en if lang == "en" else crop.name_mr) if crop else ""

    return f"""<div class="paper mr-doc">
<div style="text-align:center; margin-bottom:6px;">
  <span style="border:1px solid #333; padding:3px 10px; font-size:10px; letter-spacing:1px;">{L['authorized_dealer']}</span>
  {f'<div style="font-size:11px; font-weight:bold; margin-top:3px;">{company.name}</div>' if company else ''}
</div>
<h1 style="letter-spacing:3px;">{L['title']}</h1>
<div style="text-align:center; font-size:13px; font-weight:bold; margin-bottom:2px;">{settings.shop_name if settings else ''}</div>
<div style="text-align:center; font-size:11px; color:#555;">{settings.address if settings and settings.address else ''}</div>
<div style="text-align:center; font-size:11px; color:#555; margin-bottom:8px;">
{f"{L['mobile']}: {settings.mobile}" if settings and settings.mobile else ''}{' · ' if settings and settings.mobile and settings.gstin else ''}{f"GSTIN: {settings.gstin}" if settings and settings.gstin else ''}
</div>
<div style="text-align:center; font-size:11px; color:#555; margin-bottom:8px;">{invoice_no}{f" · {L['date']} {invoice_date}" if invoice_date else ""}</div>
<table>
<tr><td colspan="4" style="font-weight:bold;">{L['customer_details']}</td></tr>
<tr><td>{L['bill_no']}</td><td>1</td><td>{L['name']}</td><td>{farmer.name if farmer else ''}</td></tr>
<tr><td>{L['mobile']}</td><td colspan="3">{farmer.mobile if farmer else ''}</td></tr>
<tr><td>{L['address']}</td><td colspan="3">{L['village_prefix']} {ctx['village_name'] or ''}, {L['taluka_prefix']} {ctx['taluka_name'] or ''}, {L['district_prefix']} {ctx['district_name'] or ''}</td></tr>
<tr><td>{L['gat_no']}</td><td>{gat_no}</td><td>{L['area']}</td><td>{area_str} {L['ha']}</td></tr>
<tr><td>{L['crop']}</td><td>{crop_name}</td><td>{L['spacing']}</td><td>{scheme_file.row_spacing_m or ''} x {scheme_file.plant_spacing_m or ''} m</td></tr>
<tr><td>{L['system']}</td><td colspan="3">{scheme_file.irrigation_set_type or ''}</td></tr>
</table>
<table>
<thead><tr><th>{L['sr_no']}</th><th>{L['item_name']}</th><th>{L['batch_no']}</th><th>{L['cml_no']}</th><th>{L['size']}</th>
<th>{L['quantity']}</th><th>{L['unit']}</th><th>{L['govt_rate']}</th><th>{L['rate']}</th><th>{L['amount']}</th></tr></thead>
<tbody>
<tr><td colspan="10" class="section-title">{L['fixed_cost']}</td></tr>
{fixed_html}
<tr><td colspan="9" style="text-align:right; font-weight:bold;">{L['fixed_cost_total']}</td><td style="font-weight:bold;">{rupees(fixed_total)}</td></tr>
<tr><td colspan="10" class="section-title">{L['fittings']}</td></tr>
{fitting_html}
<tr><td colspan="9" style="text-align:right; font-weight:bold;">{L['fittings_total']}</td><td style="font-weight:bold;">{rupees(fitting_total)}</td></tr>
</tbody>
</table>
<table class="totals">
<tr><td colspan="4"></td><td>{L['subtotal']}</td><td class="right">{rupees(subtotal)}</td></tr>
<tr><td colspan="4"></td><td>{L['cgst']} ({cgst_pct:g}%)</td><td class="right">{rupees(cgst)}</td></tr>
<tr><td colspan="4"></td><td>{L['sgst']} ({sgst_pct:g}%)</td><td class="right">{rupees(sgst)}</td></tr>
<tr><td colspan="4"></td><td><b>{L['payable']}</b></td><td class="right"><b>{rupees(grand_total)}</b></td></tr>
</table>
<div class="amount-in-words"><b>{L['amount_in_words']}:</b> {amount_in_words(grand_total, lang)}</div>
<div class="sig-row">
  <div class="sig"><div class="sig-line">{L['sig_farmer']}</div></div>
  <div class="sig"><div class="sig-line">{L['sig_owner']}</div></div>
  <div class="sig"><div class="sig-line">{L['sig_engineer']}</div></div>
</div>
</div>"""


# Which legal papers exist for which scheme -- POCRA's own Annexure
# 5/6/7 and PMKSY's own, genuinely different Parishishta set (see the
# comment above the PMKSY render functions). Tax Invoice is the shop's
# own commercial document, shared by every scheme, so it's handled
# separately below rather than listed per scheme here. Any scheme code
# not listed (e.g. RKVY, not yet is_built) falls back to POCRA's own
# papers, the only ones that existed before PMKSY's were added.
POCRA_PAPERS = [
    ("annexure-6", "परिशिष्ट ६ — आराखडा रचना", render_annexure_6),
    ("annexure-5", "परिशिष्ट ५ — काम पूर्णत्वाचा दाखला", render_annexure_5),
    ("annexure-7", "परिशिष्ट ७ — हमीपत्र", render_annexure_7),
]
PMKSY_PAPERS = [
    ("layout-certificate", "संकल्प आराखडा व प्रमाणपत्र", render_pmksy_layout_certificate),
    ("moka-inspection", "परिशिष्ट-02 — मोका तपासणी", render_pmksy_moka_inspection),
    ("undertaking", "परिशिष्ट-7 — हमीपत्र", render_pmksy_undertaking),
    ("completion-certificate", "पूर्णत्वाचा दाखला", render_pmksy_completion_certificate),
    ("joint-holder-consent", "परिशिष्ट-19 — सहमती पत्र", render_pmksy_joint_holder_consent),
]
PAPERS_BY_SCHEME_CODE = {"POCRA": POCRA_PAPERS, "PMKSY": PMKSY_PAPERS}


def _papers_for_scheme(scheme_file: SchemeFile, db: Session) -> list[tuple[str, str, object]]:
    scheme = db.get(Scheme, scheme_file.scheme_id)
    return PAPERS_BY_SCHEME_CODE.get(scheme.code if scheme else None, POCRA_PAPERS)


def available_papers(scheme_file: SchemeFile, db: Session) -> list[dict]:
    """Lets a caller (GET /api/scheme-files/{id}/papers/available) learn
    which paper types apply to this scheme file's actual scheme, instead
    of a frontend hardcoding one fixed list across every scheme."""
    papers = _papers_for_scheme(scheme_file, db)
    return [{"type": slug, "label": label} for slug, label, _ in papers] + [
        {"type": "tax-invoice", "label": "कर पावती / Tax Invoice"}
    ]


def render_all_papers(scheme_file: SchemeFile, db: Session, tax_invoice_lang: str = "mr") -> str:
    # Every paper here is fixed government legal text -- Marathi only,
    # regardless of tax_invoice_lang (see this module's own docstring).
    papers = _papers_for_scheme(scheme_file, db)
    body = "".join(render_fn(scheme_file, db) for _, _, render_fn in papers)
    body += render_tax_invoice(scheme_file, db, tax_invoice_lang)
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>Papers — {scheme_file.file_number}</title>
<style>{PAPERS_CSS}</style></head><body>
<div class="no-print"><button class="btn" onclick="window.print()">Print</button></div>
{body}
</body></html>"""


def render_single(paper_type: str, scheme_file: SchemeFile, db: Session, lang: str = "mr") -> str | None:
    """Returns None when paper_type isn't one of this scheme file's own
    papers (the router turns that into a 404) -- never silently renders
    the wrong scheme's document under a mismatched type slug."""
    if paper_type == "tax-invoice":
        body = render_tax_invoice(scheme_file, db, lang)
    else:
        renderers = {slug: fn for slug, _, fn in _papers_for_scheme(scheme_file, db)}
        if paper_type not in renderers:
            return None
        body = renderers[paper_type](scheme_file, db)
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>{paper_type} — {scheme_file.file_number}</title>
<style>{PAPERS_CSS}</style></head><body>
<div class="no-print"><button class="btn" onclick="window.print()">Print</button></div>
{body}
</body></html>"""
