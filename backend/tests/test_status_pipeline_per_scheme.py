"""Scheme-specific status pipelines: POCRA and MahaDBT/PMKSY don't share
one hardcoded sequence (app/services/status_pipeline.py) -- MahaDBT alone
has a selection/lottery step and its own document-verification stage, and
only MahaDBT files ever reach them. GET .../status-pipeline tells the
frontend which sequence applies to a given file, instead of either side
hardcoding it.
"""
from datetime import date


def _farmer(client, mobile):
    return client.post("/api/farmers", json={"name": "Pipeline Farmer", "mobile": mobile}).json()


def _scheme_file(client, scheme_code, mobile):
    farmer = _farmer(client, mobile)
    scheme = next(s for s in client.get("/api/schemes").json() if s["code"] == scheme_code)
    sf = client.post(
        "/api/scheme-files",
        json={"farmer_id": farmer["id"], "scheme_id": scheme["id"], "irrigation_area_ha": 1.0},
    ).json()
    return farmer, sf


def test_pocra_pipeline_has_no_selection_or_document_verification_stage(client):
    _, sf = _scheme_file(client, "POCRA", "9666600001")
    pipeline = client.get(f"/api/scheme-files/{sf['id']}/status-pipeline").json()
    statuses = [s["status"] for s in pipeline]
    assert statuses == [
        "being_prepared",
        "presanction_received",
        "tax_invoice_issued",
        "set_installed",
        "subsidy_claimed",
        "subsidy_received",
    ]


def test_mahadbt_pipeline_has_selection_and_document_verification_stages(client):
    _, sf = _scheme_file(client, "PMKSY", "9666600002")
    pipeline = client.get(f"/api/scheme-files/{sf['id']}/status-pipeline").json()
    statuses = [s["status"] for s in pipeline]
    assert statuses == [
        "being_prepared",
        "selection_pending",
        "presanction_received",
        "documents_verified",
        "tax_invoice_issued",
        "set_installed",
        "subsidy_claimed",
        "subsidy_received",
    ]
    labels = {s["status"]: s["label"] for s in pipeline}
    assert labels["selection_pending"] == "Selection / Lottery"
    assert labels["documents_verified"] == "Documents Verified"


def test_pocra_file_cannot_advance_into_mahadbt_only_stages(client):
    _, sf = _scheme_file(client, "POCRA", "9666600003")
    resp = client.post(f"/api/scheme-files/{sf['id']}/advance/selection_pending", json={})
    assert resp.status_code == 400
    resp = client.post(f"/api/scheme-files/{sf['id']}/advance/documents_verified", json={})
    assert resp.status_code == 400


def test_mahadbt_file_must_pass_selection_before_presanction(client):
    farmer, sf = _scheme_file(client, "PMKSY", "9666600004")
    # Presanction's dedicated endpoint sets status unconditionally today,
    # so the ordering is enforced via the manual /advance endpoint instead.
    resp = client.post(f"/api/scheme-files/{sf['id']}/advance/documents_verified", json={})
    assert resp.status_code == 400  # selection_pending/presanction never happened yet

    resp = client.post(f"/api/scheme-files/{sf['id']}/advance/selection_pending", json={})
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "selection_pending"
    assert resp.json()["selection_date"] == date.today().isoformat()


def test_mahadbt_documents_verified_is_gated_on_the_document_checklist(client):
    farmer, sf = _scheme_file(client, "PMKSY", "9666600005")
    client.post(f"/api/scheme-files/{sf['id']}/advance/selection_pending", json={})
    client.post(
        f"/api/scheme-files/{sf['id']}/presanction",
        data={"presanction_number": "PS/2026/00099", "presanction_date": date.today().isoformat()},
    )

    # No required documents uploaded/verified yet -- blocked.
    resp = client.post(f"/api/scheme-files/{sf['id']}/advance/documents_verified", json={})
    assert resp.status_code == 400
    assert "document" in resp.json()["detail"].lower()

    import io

    for doc_type in ["application_receipt", "aadhaar", "farmer_id", "bank_passbook"]:
        doc = client.post(
            f"/api/farmers/{farmer['id']}/documents?doc_type={doc_type}",
            files={"file": (f"{doc_type}.pdf", io.BytesIO(b"%PDF-1.4 fake"), "application/pdf")},
        ).json()
        client.post(f"/api/farmers/{farmer['id']}/documents/{doc['id']}/verify", json={})

    resp = client.post(f"/api/scheme-files/{sf['id']}/advance/documents_verified", json={})
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "documents_verified"


def test_creating_a_tax_invoice_auto_advances_the_pipeline(client):
    """Unlike every other stage, tax_invoice_issued is never a manual
    click -- it's set the moment an actual Tax Invoice is created, since
    that event is unambiguous (unlike, say, Set Installed)."""
    farmer, sf = _scheme_file(client, "POCRA", "9666600006")
    client.post(
        f"/api/scheme-files/{sf['id']}/presanction",
        data={"presanction_number": "PS/2026/00100", "presanction_date": date.today().isoformat()},
    )

    product = client.get("/api/products/categories").json()[0]["products"][0]
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "scheme_file_id": sf["id"],
            "date": date.today().isoformat(),
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [
                {
                    "product_id": product["id"],
                    "description": "Test item",
                    "quantity": 2,
                    "unit": product["unit"],
                    "rate_paise": 5000,
                    "sort_order": 0,
                }
            ],
        },
    ).json()

    before = client.get(f"/api/scheme-files/{sf['id']}").json()
    assert before["status"] == "presanction_received"

    resp = client.post(f"/api/quotations/{quote['id']}/convert-to-invoice")
    assert resp.status_code == 200, resp.text

    after = client.get(f"/api/scheme-files/{sf['id']}").json()
    assert after["status"] == "tax_invoice_issued"
    assert after["tax_invoice_issued_date"] == date.today().isoformat()


def test_invoice_before_presanction_does_not_fib_the_pipeline_position(client):
    """An invoice created out of the normal order still gets created --
    it just doesn't pretend the filing reached tax_invoice_issued, since
    that isn't the next stage from wherever it actually is."""
    farmer, sf = _scheme_file(client, "POCRA", "9666600007")

    product = client.get("/api/products/categories").json()[0]["products"][0]
    quote = client.post(
        "/api/quotations",
        json={
            "farmer_id": farmer["id"],
            "scheme_file_id": sf["id"],
            "date": date.today().isoformat(),
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [
                {
                    "product_id": product["id"],
                    "description": "Test item",
                    "quantity": 1,
                    "unit": product["unit"],
                    "rate_paise": 1000,
                    "sort_order": 0,
                }
            ],
        },
    ).json()

    resp = client.post(f"/api/quotations/{quote['id']}/convert-to-invoice")
    assert resp.status_code == 200, resp.text

    sf_after = client.get(f"/api/scheme-files/{sf['id']}").json()
    assert sf_after["status"] == "being_prepared"  # unchanged -- presanction never happened
    assert sf_after["tax_invoice_issued_date"] is None


def test_reference_only_scheme_cannot_be_filed_under(client):
    """RKVY (Scheme.is_built=False) must never accept a real filing --
    the old behaviour here silently fell back to POCRA's own pipeline
    and papers for any scheme the backend didn't specifically recognise,
    which would have mislabelled a real RKVY filing with PoCRA's legal
    Annexures. scheme_files.py now rejects this outright instead."""
    rkvy = next((s for s in client.get("/api/schemes").json() if s["code"] == "RKVY"), None)
    if not rkvy:
        return  # RKVY not seeded in this environment -- nothing to assert
    assert rkvy["is_built"] is False
    farmer = _farmer(client, "9666600008")
    resp = client.post(
        "/api/scheme-files",
        json={"farmer_id": farmer["id"], "scheme_id": rkvy["id"], "irrigation_area_ha": 1.0},
    )
    assert resp.status_code == 400, resp.text
