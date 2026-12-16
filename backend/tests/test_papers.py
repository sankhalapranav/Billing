"""Annexure 5/6/7 and the Marathi Tax Invoice are transcribed verbatim
from a real reference document the shop owner supplied (POCRA-pranav.pdf).
This test doesn't re-verify the legal wording (that was done by direct
transcription) -- it locks in that every document renders without error
and that the farmer/parcel/design data actually lands in the right
placeholders, so a future refactor can't silently break the substitution.
"""
import re

from conftest import create_manufacturing_company


def _normalize(html: str) -> str:
    """Source text is wrapped across lines for readability; a browser
    collapses that whitespace when rendering, so assertions should too."""
    return re.sub(r"\s+", " ", html)


def _build_test_file(client, scheme_code="POCRA"):
    districts = client.get("/api/locations/districts").json()
    jalgaon = next(d for d in districts if d["name_en"] == "Jalgaon")
    talukas = client.get(f"/api/locations/talukas?district_id={jalgaon['id']}").json()
    jamner = next(t for t in talukas if t["name_en"] == "Jamner")
    villages = client.get(f"/api/locations/villages?taluka_id={jamner['id']}").json()
    village = next(v for v in villages if v["name_en"] == "Kekat Nimbore")
    scheme = next(s for s in client.get("/api/schemes").json() if s["code"] == scheme_code)
    cotton = next(c for c in client.get("/api/crops").json() if c["name_en"] == "Cotton")

    company = create_manufacturing_company("Jain Irrigation", technical_representative_name="Rahul Patil")
    farmer = client.post(
        "/api/farmers",
        json={
            "name": "pranav",
            "mobile": "9999999999",
            "category": "General",
            "village_id": village["id"],
            "taluka_id": jamner["id"],
            "district_id": jalgaon["id"],
            "farmer_identity_number": "12345678901",
        },
    ).json()
    parcel = client.post(
        "/api/land-parcels",
        json={
            "farmer_id": farmer["id"],
            "district_id": jalgaon["id"],
            "taluka_id": jamner["id"],
            "village_id": village["id"],
            "survey_gat_no": "152/2",
            "area_712_ha": 1.21,
        },
    ).json()
    corners = [
        {"corner": "NW", "latitude": 20.81021, "longitude": 75.70950, "sequence": 0},
        {"corner": "NE", "latitude": 20.81020434953863, "longitude": 75.71086458339855, "sequence": 1},
        {"corner": "SE", "latitude": 20.809434500497847, "longitude": 75.71086097433886, "sequence": 2},
        {"corner": "SW", "latitude": 20.809440150731284, "longitude": 75.70949639786689, "sequence": 3},
    ]
    client.put(f"/api/land-parcels/{parcel['id']}/corners", json={"corners": corners})

    sf = client.post(
        "/api/scheme-files",
        json={
            "farmer_id": farmer["id"],
            "land_parcel_id": parcel["id"],
            "scheme_id": scheme["id"],
            "irrigation_area_ha": 1.21,
            "row_spacing_m": 1.2,
            "plant_spacing_m": 0.6,
            "crop_id": cotton["id"],
            "manufacturing_company_id": company["id"],
            "irrigation_source": "Well",
            "power_source": "Electric motor",
            "pump_capacity_hp": 5,
        },
    ).json()
    design = client.post(
        f"/api/scheme-files/{sf['id']}/design", json={"orientation_mode": "horizontal", "submain_count": 2}
    ).json()
    client.post(f"/api/designs/{design['id']}/generate")
    client.post(f"/api/scheme-files/{sf['id']}/boq/from-area-lookup?lateral_spacing=1.20x0.60")
    return sf


def test_annexure_6_has_farmer_and_design_data(client):
    sf = _build_test_file(client)
    resp = client.get(f"/api/scheme-files/{sf['id']}/papers/annexure-6")
    assert resp.status_code == 200
    html = resp.text
    assert "परिशिष्ट - ६" in html
    assert "pranav" in html
    assert "Kekat Nimbore" in html
    assert "152/2" in html
    assert "Rahul Patil" in html  # technical representative
    assert "Jain Irrigation" in html
    assert "16806" in html  # estimated plants
    assert "16805" in html  # estimated drippers


def test_annexure_5_has_scheme_name_and_crop(client):
    sf = _build_test_file(client)
    html = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/annexure-5").text)
    assert "परिशिष्ट ५" in html
    assert "नानाजी देशमुख कृषि संजीवनी प्रकल्प" in html
    assert "pranav" in html
    assert "कापूस" in html  # crop name in Marathi


def test_pmksy_has_its_own_real_papers_not_pocras(client):
    """Regression guard: an earlier version reused PoCRA's own Annexure
    5/6/7 template text for a PMKSY scheme file regardless of the real
    MahaDBT paper set (Parishishta-02/7/19 + completion certificate)
    being genuinely different documents. A PMKSY file must get its own
    papers, and PoCRA's slugs must not resolve under a PMKSY file at all."""
    sf = _build_test_file(client, scheme_code="PMKSY")

    completion = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/completion-certificate").text)
    assert "पूर्णत्वाचा दाखला" in completion
    assert "प्रधानमंत्री राष्ट्रीय कृषी विकास योजना" in completion
    assert "pranav" in completion

    undertaking = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/undertaking").text)
    assert "परिशिष्ट" in undertaking
    assert "12345678901" in undertaking  # farmer identity number substituted into clause 1

    mismatched = client.get(f"/api/scheme-files/{sf['id']}/papers/annexure-5")
    assert mismatched.status_code == 404

    available = client.get(f"/api/scheme-files/{sf['id']}/papers/available").json()
    types = {p["type"] for p in available}
    assert types == {"layout-certificate", "moka-inspection", "undertaking", "completion-certificate", "joint-holder-consent", "tax-invoice"}


def test_pocra_available_papers_unchanged(client):
    sf = _build_test_file(client, scheme_code="POCRA")
    available = client.get(f"/api/scheme-files/{sf['id']}/papers/available").json()
    types = {p["type"] for p in available}
    assert types == {"annexure-5", "annexure-6", "annexure-7", "tax-invoice"}


def test_annexure_7_has_all_13_clauses_and_farmer_id(client):
    sf = _build_test_file(client)
    html = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/annexure-7").text)
    assert "परिशिष्ट -७" in html
    assert "12345678901" in html  # farmer identity number substituted into clause 1
    assert "विहीर" in html  # irrigation source translated
    assert "5" in html  # pump capacity
    for clause_marker in ["१)", "५)", "१०)", "१३)"]:
        assert clause_marker in html


def test_tax_invoice_marathi_has_boq_rows(client):
    sf = _build_test_file(client)
    html = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/tax-invoice").text)
    assert "कर पावती" in html  # Marathi is the default language, not English
    assert "Main / Sub Main Line" in html
    assert "63mm X 4 KG" in html
    assert "10083" in html  # lateral quantity


def test_tax_invoice_can_be_printed_in_english_on_request(client):
    sf = _build_test_file(client)
    html = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/tax-invoice?lang=en").text)
    assert "TAX INVOICE" in html
    assert "AUTHORIZED DEALER" in html
    assert "Customer Details" in html
    assert "Fixed Cost" in html
    assert "कर पावती" not in html
    assert "अधिकृत वितरक" not in html
    # An unrecognised lang value falls back to Marathi rather than 500ing.
    fallback = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/tax-invoice?lang=fr").text)
    assert "कर पावती" in fallback


def test_tax_invoice_shows_shop_header_and_computes_gst_without_a_quotation(client):
    """No Quotation/Invoice exists for this file (only BOQ items) -- GST
    must still be computed from the scheme's own rate against the real
    subtotal, never printed as a placeholder 0.00 on a nonzero bill."""
    from app.db import SessionLocal
    from app.models import BoqItem

    sf = _build_test_file(client)
    # from-area-lookup fills quantities but leaves rate_paise at 0 (BOQ
    # rows don't auto-link to a catalog rate yet -- see README); give one
    # row a real rate directly, same as an operator typing it in, so this
    # test actually exercises GST on a nonzero subtotal.
    db = SessionLocal()
    try:
        item = db.query(BoqItem).filter(BoqItem.scheme_file_id == sf["id"], BoqItem.section == "fixed_cost").first()
        item.rate_paise = 13000
        item.amount_paise = round(item.quantity * item.rate_paise)
        db.commit()
    finally:
        db.close()

    # Settings' shop identity is seeded blank on purpose (this app ships to
    # other dealers, not just one business -- see seed.py's own docstring),
    # so set it explicitly here to prove the paper reads live Settings
    # rather than some hardcoded placeholder.
    client.put("/api/settings", json={"shop_name": "Test Traders", "mobile": "9999900000"})

    html = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/tax-invoice").text)
    assert "Test Traders" in html  # shop name
    assert "9999900000" in html  # shop mobile
    assert "सी.जी.एस.टी. (2.5%)" in html
    assert "एस.जी.एस.टी. (2.5%)" in html

    cgst_match = re.search(r"सी\.जी\.एस\.टी\. \(2\.5%\)</td><td class=\"right\">([\d,]+\.\d\d)", html)
    assert cgst_match and cgst_match.group(1) != "0.00"


def test_tax_invoice_shows_amount_in_words_matching_the_payable_total(client):
    from app.db import SessionLocal
    from app.models import BoqItem

    sf = _build_test_file(client)
    db = SessionLocal()
    try:
        item = db.query(BoqItem).filter(BoqItem.scheme_file_id == sf["id"], BoqItem.section == "fixed_cost").first()
        item.rate_paise = 13000
        item.amount_paise = round(item.quantity * item.rate_paise)
        db.commit()
    finally:
        db.close()

    html = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/tax-invoice").text)
    payable_match = re.search(r"देय रक्कम</b></td><td class=\"right\"><b>([\d,]+\.\d\d)</b>", html)
    assert payable_match
    payable_paise = round(float(payable_match.group(1).replace(",", "")) * 100)

    from app.services.print_templates import amount_in_words

    assert "रक्कम अक्षरी" in html
    assert amount_in_words(payable_paise, "mr") in html

    html_en = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/tax-invoice?lang=en").text)
    assert "Amount in Words" in html_en
    assert amount_in_words(payable_paise, "en") in html_en


def test_tax_invoice_shows_batch_and_cml_numbers_when_set(client):
    """Batch No. and CML No. columns already existed in the Tax Invoice
    template but were always rendered blank -- BoqItem has had batch_no/
    cml_no columns all along, they just weren't read here. Regression
    guard now that both are wired: operator sets them (Batch No. via the
    real-batches picker, CML No. typed) on a BOQ row and they must show up
    on the printed line, not just in the editable BOQ table."""
    from app.db import SessionLocal
    from app.models import BoqItem

    sf = _build_test_file(client)
    db = SessionLocal()
    try:
        item = db.query(BoqItem).filter(BoqItem.scheme_file_id == sf["id"], BoqItem.section == "fixed_cost").first()
        item.batch_no = "B-2026-014"
        item.cml_no = "CML/MH/1234"
        db.commit()
    finally:
        db.close()

    html = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/tax-invoice").text)
    assert "B-2026-014" in html
    assert "CML/MH/1234" in html


def test_tax_invoice_shows_authorized_dealer_with_company_name(client):
    sf = _build_test_file(client)
    html = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/tax-invoice").text)
    # The badge itself now translates too -- it used to always say the
    # English "AUTHORIZED DEALER" even on an otherwise-Marathi invoice.
    assert "अधिकृत वितरक" in html
    assert "Jain Irrigation" in html
    assert "AUTHORIZED DEALER" not in html


def test_witness_and_date_fields_substitute_when_set(client):
    """witness1/2 name+village and application_date/completion_date already
    have wizard inputs (Step 3, Numbers & Dates) and are already read by
    the templates -- this locks in that the round trip actually works,
    since an unfilled test file (blank witnesses/dates) is easy to mistake
    for a rendering bug."""
    sf = _build_test_file(client)
    full = client.get(f"/api/scheme-files/{sf['id']}").json()
    full.update(
        {
            "application_date": "2026-08-01",
            "completion_date": "2026-08-20",
            "witness1_name": "Ramesh Patil",
            "witness1_village": "kekatnibhora",
            "witness2_name": "Suresh More",
            "witness2_village": "Jamner",
        }
    )
    client.put(f"/api/scheme-files/{sf['id']}", json=full)

    annexure5 = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/annexure-5").text)
    assert "2026-08-20" in annexure5  # completion_date

    annexure7 = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/annexure-7").text)
    assert "2026-08-01" in annexure7  # application_date
    assert "Ramesh Patil" in annexure7
    assert "kekatnibhora" in annexure7
    assert "Suresh More" in annexure7
    assert "Jamner" in annexure7


def test_all_papers_combined_has_all_four_documents(client):
    sf = _build_test_file(client)
    html = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/all").text)
    assert "परिशिष्ट - ६" in html
    assert "परिशिष्ट ५" in html
    assert "परिशिष्ट -७" in html
    assert "कर पावती" in html

    english_invoice = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/all?tax_invoice_lang=en").text)
    # The Annexures stay Marathi-only even when the Tax Invoice is English.
    assert "परिशिष्ट - ६" in english_invoice
    assert "TAX INVOICE" in english_invoice


def test_unset_technical_rep_prints_blank_not_a_guess(client):
    """If the manufacturing company has no technical representative
    configured, the paper must print an open line -- never invent a name."""
    districts = client.get("/api/locations/districts").json()
    jalgaon = next(d for d in districts if d["name_en"] == "Jalgaon")
    farmer = client.post("/api/farmers", json={"name": "test farmer 2", "mobile": "8888888888"}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    sf = client.post(
        "/api/scheme-files",
        json={"farmer_id": farmer["id"], "scheme_id": pocra["id"], "irrigation_area_ha": 0.5},
    ).json()
    html = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/annexure-6").text)
    assert 'class="blank wide"' in html  # open signature/name line present
