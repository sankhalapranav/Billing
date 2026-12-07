"""Document checklist: a required document type can be uploaded without
being verified, and Delivery Challan creation is gated on verification,
not just upload -- the system distinguishes "the farmer handed this in"
from "the shop actually checked it".
"""
import io
from datetime import date


def _build_scheme_file(client, mobile):
    farmer = client.post("/api/farmers", json={"name": "Checklist Farmer", "mobile": mobile}).json()
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    sf = client.post(
        "/api/scheme-files", json={"farmer_id": farmer["id"], "scheme_id": pocra["id"], "irrigation_area_ha": 1.0}
    ).json()
    return farmer, sf


def _upload(client, farmer_id, doc_type):
    return client.post(
        f"/api/farmers/{farmer_id}/documents?doc_type={doc_type}",
        files={"file": (f"{doc_type}.pdf", io.BytesIO(b"%PDF-1.4 fake"), "application/pdf")},
    ).json()


def test_required_document_types_are_seeded(client):
    required = client.get("/api/required-documents").json()
    doc_types = {r["doc_type"] for r in required}
    assert {"application_receipt", "aadhaar", "farmer_id", "bank_passbook"} <= doc_types
    assert all(r["gates_delivery"] for r in required)


def test_checklist_shows_pending_before_anything_is_uploaded(client):
    farmer, sf = _build_scheme_file(client, "9822200001")
    checklist = client.get(f"/api/scheme-files/{sf['id']}/document-checklist").json()
    assert len(checklist) == 4
    assert all(not c["uploaded"] for c in checklist)
    assert all(c["verification_status"] is None for c in checklist)


def test_uploading_is_not_the_same_as_verifying(client):
    farmer, sf = _build_scheme_file(client, "9822200002")
    _upload(client, farmer["id"], "aadhaar")

    checklist = client.get(f"/api/scheme-files/{sf['id']}/document-checklist").json()
    aadhaar = next(c for c in checklist if c["doc_type"] == "aadhaar")
    assert aadhaar["uploaded"] is True
    assert aadhaar["verification_status"] == "pending"

    # Still blocked -- uploaded, not verified, and the other 3 types are
    # entirely missing.
    resp = client.post(
        "/api/delivery-challans", json={"scheme_file_id": sf["id"], "date": date.today().isoformat(), "items": []}
    )
    assert resp.status_code == 400
    assert "aadhaar" not in resp.json()["detail"].lower() or "Aadhaar" in resp.json()["detail"]


def test_rejecting_a_document_records_the_reason(client):
    farmer, sf = _build_scheme_file(client, "9822200003")
    doc = _upload(client, farmer["id"], "aadhaar")
    client.post(f"/api/farmers/{farmer['id']}/documents/{doc['id']}/reject", json={"reason": "Photo is blurry"})

    checklist = client.get(f"/api/scheme-files/{sf['id']}/document-checklist").json()
    aadhaar = next(c for c in checklist if c["doc_type"] == "aadhaar")
    assert aadhaar["verification_status"] == "rejected"
    assert aadhaar["rejection_reason"] == "Photo is blurry"


def test_reuploading_after_rejection_clears_the_checklist_entry(client):
    farmer, sf = _build_scheme_file(client, "9822200004")
    doc = _upload(client, farmer["id"], "aadhaar")
    client.post(f"/api/farmers/{farmer['id']}/documents/{doc['id']}/reject", json={"reason": "blurry"})
    _upload(client, farmer["id"], "aadhaar")  # re-upload, a fresh row

    checklist = client.get(f"/api/scheme-files/{sf['id']}/document-checklist").json()
    aadhaar = next(c for c in checklist if c["doc_type"] == "aadhaar")
    assert aadhaar["verification_status"] == "pending"  # not stuck on the old rejection
    assert aadhaar["rejection_reason"] is None


def test_delivery_challan_allowed_once_all_required_docs_are_verified(client):
    farmer, sf = _build_scheme_file(client, "9822200005")
    for doc_type in ["application_receipt", "aadhaar", "farmer_id", "bank_passbook"]:
        doc = _upload(client, farmer["id"], doc_type)
        client.post(f"/api/farmers/{farmer['id']}/documents/{doc['id']}/verify", json={})

    resp = client.post(
        "/api/delivery-challans", json={"scheme_file_id": sf["id"], "date": date.today().isoformat(), "items": []}
    )
    assert resp.status_code == 200, resp.text
