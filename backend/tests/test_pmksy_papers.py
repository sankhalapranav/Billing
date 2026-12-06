"""PMKSY's own paper set -- Parishishta-02 (MOKA inspection), Parishishta-7
(undertaking), the completion certificate, and Parishishta-19 (joint-
holder consent) -- transcribed verbatim from a real filled MahaDBT set
the shop owner supplied (Dbt_File.pdf). Genuinely different documents
from PoCRA's own Annexure 5/6/7, not a reuse of them.
"""
import re

from tests.test_papers import _build_test_file


def _normalize(html: str) -> str:
    return re.sub(r"\s+", " ", html)


def test_layout_certificate_renders_with_farmer_data(client):
    sf = _build_test_file(client, scheme_code="PMKSY")
    html = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/layout-certificate").text)
    assert "संकल्प आराखडा व प्रमाणपत्र" in html
    assert "pranav" in html
    assert "Sales Engineer" in html


def test_moka_inspection_lists_all_component_rows_with_blank_values(client):
    sf = _build_test_file(client, scheme_code="PMKSY")
    html = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/moka-inspection").text)
    assert "परिशिष्ट-02" in html
    assert "मोका तपासणी" in html
    assert "स्क्रिन फिल्टर" in html
    assert "कंट्रोल व्हाल्व" in html
    # The source document's own bill figures (e.g. 12785) belong to one
    # specific sample farmer's purchase, not a universal table -- they
    # must never appear as if they were fixed reference data.
    assert "12785" not in html
    assert "14483" not in html


def test_undertaking_has_pmksy_specific_clauses_and_farmer_id(client):
    sf = _build_test_file(client, scheme_code="PMKSY")
    html = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/undertaking").text)
    assert "परिशिष्ट" in html
    assert "12345678901" in html  # farmer identity number in clause 1
    # PMKSY's own clause 9 gives a 5-year upkeep period -- a real,
    # substantive difference from PoCRA's Annexure-7 (7 years) -- must
    # not be accidentally copied from the other scheme's wording.
    assert "5 वर्षापर्यंत" in html
    for clause_marker in ["1)", "5)", "10)", "13)"]:
        assert clause_marker in html


def test_completion_certificate_renders_and_drops_third_party_contact(client):
    sf = _build_test_file(client, scheme_code="PMKSY")
    html = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/completion-certificate").text)
    assert "पूर्णत्वाचा दाखला" in html
    assert "pranav" in html
    # A phone number/name belonging to whoever filled the one sample PDF
    # the shop owner supplied must never appear on this shop's own papers.
    assert "9665674569" not in html
    assert "बादल परदेशी" not in html


def test_joint_holder_consent_has_three_co_holder_slots(client):
    sf = _build_test_file(client, scheme_code="PMKSY")
    html = _normalize(client.get(f"/api/scheme-files/{sf['id']}/papers/joint-holder-consent").text)
    assert "परिशिष्ट-19" in html
    assert "सहमती पत्र" in html
    assert html.count("स्वाक्षरी") >= 3


def test_all_papers_for_pmksy_renders_every_type_without_error(client):
    sf = _build_test_file(client, scheme_code="PMKSY")
    resp = client.get(f"/api/scheme-files/{sf['id']}/papers/all")
    assert resp.status_code == 200
    html = resp.text
    assert "संकल्प आराखडा" in html
    assert "मोका तपासणी" in html
    assert "पूर्णत्वाचा दाखला" in html
    assert "सहमती पत्र" in html
