"""Auto-filling a filing's application number/date from an uploaded
MahaDBT/PMKSY Application Receipt PDF, instead of making the shop retype
what's already sitting in the document. POCRA's own Application Receipt
is a different, unrelated format this was never checked against, so
extraction only ever runs for a PMKSY scheme file.

The parser's own regexes are exercised directly against the exact
garbled text pypdf's extraction produces for a real sample receipt
(several Devanagari conjuncts come out as literal \\x00, confirmed
against an actual government-issued PDF -- the data values this cares
about extract cleanly regardless, which is the whole point of anchoring
on those rather than the full correct label spelling).
"""
import io

from app.services.application_receipt_parser import parse_mahadbt_application_receipt


# Pulled verbatim from pypdf's own extract_text() output against a real
# MahaDBT Application Receipt PDF.
_REAL_GARBLED_RECEIPT_TEXT = (
    "महारा\x00\x00 शासन\nकृषी िवभाग\nअजा\x00ची पोहोच पावती\n"
    "अज\x00दाराचे नाव : Sushila Bhagavat Patil अज\x00 क्रमांक : 252620002451292\n"
    "िलंग : \x00ी\nप्रवग\x00 : Other\nअज\x00दार अपंग आहे का : नाही\n"
    "अज\x00 केले\x00ा बाबींचा तपशील\n"
    "अ.क्र. बाबीचा तपशील िज\x00ा तालुका गाव फाम\x00 आयडी स\x00\x00 क्रमांक / गट नं. अजा\x00ची तारीख\n"
    "1 िठबक िसंचन- इनलाईन प्रणाली जळगाव जामनेर नागण खुद\x00 11 2026-02-05 13:06:04.093\n"
    "टीप:\nअजा\x00ची पोहोच पावती संगणकीय प्रणाली\x00ारे तयार झालेली असून \x00ावर \x00ाक्षरीची आवश्यकता नाही."
)


def test_parses_application_number_and_date_from_real_garbled_text():
    parsed = parse_mahadbt_application_receipt(_REAL_GARBLED_RECEIPT_TEXT)
    assert parsed.application_number == "252620002451292"
    assert parsed.application_date == "2026-02-05"
    assert parsed.found_anything is True


def test_falls_back_to_a_long_digit_run_when_the_label_itself_is_garbled():
    text = "Some receipt header\nReference 252620002451292\nDate 2026-02-05"
    parsed = parse_mahadbt_application_receipt(text)
    assert parsed.application_number == "252620002451292"
    assert parsed.application_date == "2026-02-05"


def test_never_mistakes_a_short_survey_number_for_the_application_number():
    text = "गट नं. 11 अर्जाची तारीख 2026-02-05"
    parsed = parse_mahadbt_application_receipt(text)
    assert parsed.application_number is None
    assert parsed.application_date == "2026-02-05"


def test_empty_text_finds_nothing():
    parsed = parse_mahadbt_application_receipt("")
    assert parsed.application_number is None
    assert parsed.application_date is None
    assert parsed.found_anything is False


def _pmksy_scheme_file(client, mobile):
    farmer = client.post("/api/farmers", json={"name": "Receipt Parser Farmer", "mobile": mobile}).json()
    pmksy = next(s for s in client.get("/api/schemes").json() if s["code"] == "PMKSY")
    sf = client.post(
        "/api/scheme-files", json={"farmer_id": farmer["id"], "scheme_id": pmksy["id"], "irrigation_area_ha": 1.0}
    ).json()
    return farmer, sf


def _pocra_scheme_file(client, mobile):
    farmer = client.post("/api/farmers", json={"name": "Receipt Parser POCRA Farmer", "mobile": mobile}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    sf = client.post(
        "/api/scheme-files", json={"farmer_id": farmer["id"], "scheme_id": pocra["id"], "irrigation_area_ha": 1.0}
    ).json()
    return farmer, sf


def _upload_receipt(client, farmer_id, scheme_file_id, filename="receipt.pdf"):
    return client.post(
        f"/api/farmers/{farmer_id}/documents?doc_type=application_receipt&scheme_file_id={scheme_file_id}",
        files={"file": (filename, io.BytesIO(b"%PDF-1.4 fake bytes"), "application/pdf")},
    )


def test_uploading_a_receipt_auto_fills_a_blank_pmksy_filing(client, monkeypatch):
    monkeypatch.setattr(
        "app.routers.farmers.extract_pdf_text", lambda _b: _REAL_GARBLED_RECEIPT_TEXT
    )
    farmer, sf = _pmksy_scheme_file(client, "9666655001")
    resp = _upload_receipt(client, farmer["id"], sf["id"])
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["extracted"] == {"application_number": "252620002451292", "application_date": "2026-02-05"}

    fetched = client.get(f"/api/scheme-files/{sf['id']}").json()
    assert fetched["application_number"] == "252620002451292"
    assert fetched["application_date"] == "2026-02-05"


def test_does_not_overwrite_an_already_set_application_number(client, monkeypatch):
    monkeypatch.setattr(
        "app.routers.farmers.extract_pdf_text", lambda _b: _REAL_GARBLED_RECEIPT_TEXT
    )
    farmer, sf = _pmksy_scheme_file(client, "9666655002")
    client.put(
        f"/api/scheme-files/{sf['id']}",
        json={"farmer_id": farmer["id"], "scheme_id": sf["scheme_id"], "application_number": "ALREADY-SET-BY-HAND"},
    )
    _upload_receipt(client, farmer["id"], sf["id"])
    fetched = client.get(f"/api/scheme-files/{sf['id']}").json()
    assert fetched["application_number"] == "ALREADY-SET-BY-HAND"


def test_pocra_receipts_are_never_parsed(client, monkeypatch):
    """POCRA's own Application Receipt is a different format -- this
    parser was only ever checked against MahaDBT/PMKSY's, so it must
    never run for a POCRA file even if the text happens to be present."""
    called = {"count": 0}

    def _spy(_b):
        called["count"] += 1
        return _REAL_GARBLED_RECEIPT_TEXT

    monkeypatch.setattr("app.routers.farmers.extract_pdf_text", _spy)
    farmer, sf = _pocra_scheme_file(client, "9666655003")
    resp = _upload_receipt(client, farmer["id"], sf["id"])
    assert resp.json()["extracted"] is None
    assert called["count"] == 0

    fetched = client.get(f"/api/scheme-files/{sf['id']}").json()
    assert fetched["application_number"] is None


def test_non_pdf_upload_is_never_parsed(client, monkeypatch):
    called = {"count": 0}

    def _spy(_b):
        called["count"] += 1
        return _REAL_GARBLED_RECEIPT_TEXT

    monkeypatch.setattr("app.routers.farmers.extract_pdf_text", _spy)
    farmer, sf = _pmksy_scheme_file(client, "9666655004")
    resp = _upload_receipt(client, farmer["id"], sf["id"], filename="receipt.jpg")
    assert resp.json()["extracted"] is None
    assert called["count"] == 0


def test_uploading_without_a_scheme_file_id_is_never_parsed(client, monkeypatch):
    called = {"count": 0}
    monkeypatch.setattr("app.routers.farmers.extract_pdf_text", lambda _b: (called.__setitem__("count", called["count"] + 1), _REAL_GARBLED_RECEIPT_TEXT)[1])
    farmer = client.post("/api/farmers", json={"name": "No Scheme File Farmer", "mobile": "9666655005"}).json()
    resp = client.post(
        f"/api/farmers/{farmer['id']}/documents?doc_type=application_receipt",
        files={"file": ("receipt.pdf", io.BytesIO(b"%PDF-1.4 fake"), "application/pdf")},
    )
    assert resp.json()["extracted"] is None
    assert called["count"] == 0


def test_extract_pdf_text_never_raises_on_garbage_bytes():
    """A corrupt/non-PDF upload must never break the actual document
    upload just because this best-effort extraction couldn't make sense
    of it."""
    from app.services.application_receipt_parser import extract_pdf_text

    assert extract_pdf_text(b"not a pdf at all") == ""
    assert extract_pdf_text(b"") == ""
