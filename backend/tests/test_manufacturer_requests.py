"""Closing the old free-form "Add Manufacturing Company" bypass (brief:
"Do not allow shop users to create and directly authorize manufacturers
through the old free-form screen... Add a Request New Manufacturer
option... must go through Super Admin approval... Enforce a strict
maximum of 2 manufacturers per GSTIN... no bypass through the old
screen, direct API calls, imports, purchase entries or stock entries").

The shared `client` fixture (conftest.py) is logged in as the seeded
"admin" account, which seed.py now also marks is_superadmin=True -- so
it doubles as the super-admin reviewer here. A fresh, separate business
account (never superadmin) is used wherever the test needs to prove the
regular-shop-user side of this.
"""
from fastapi.testclient import TestClient

from app.main import app


def _fresh_client() -> TestClient:
    return TestClient(app)


def _register_business_owner(username: str, business_name: str) -> tuple[TestClient, int]:
    session = _fresh_client()
    signup = session.post("/api/auth/register", json={"username": username, "name": username, "password": "mfrreqpass1"})
    assert signup.status_code == 200, signup.text
    created = session.post("/api/businesses", json={"name": business_name})
    assert created.status_code == 200, created.text
    business_id = created.json()["id"]
    session.headers["X-Business-Id"] = str(business_id)
    return session, business_id


def test_regular_business_user_cannot_create_a_manufacturing_company_directly(client):
    resp = client.post("/api/manufacturing-companies", json={"name": "Bypass Attempt Co"})
    assert resp.status_code in (404, 405)


def test_regular_business_owner_can_submit_a_request_but_not_review_the_queue(client):
    owner, bid = _register_business_owner("mreq-submit-owner", "Mreq Submit Biz")
    owner.put("/api/settings", json={"gstin": "27MREQ00001Z5"})

    resp = owner.post("/api/manufacturer-requests", json={"name": "Totally New Drip Co", "mobile": "9876543210"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "pending"

    mine = owner.get("/api/manufacturer-requests/mine").json()
    assert any(r["name"] == "Totally New Drip Co" and r["status"] == "pending" for r in mine)

    # A regular business account, even its own owner, is never a reviewer.
    assert owner.get("/api/manufacturer-requests").status_code == 403
    assert owner.post("/api/manufacturer-requests/1/approve").status_code == 403
    assert owner.post("/api/manufacturer-requests/1/reject", json={"reason": "no"}).status_code == 403


def test_superadmin_can_approve_a_request_and_it_becomes_searchable_but_not_auto_authorized(client):
    owner, bid = _register_business_owner("mreq-approve-owner", "Mreq Approve Biz")
    owner.put("/api/settings", json={"gstin": "27MREQ00002Z5"})
    submitted = owner.post("/api/manufacturer-requests", json={"name": "Approved New Drip Systems"}).json()

    pending = client.get("/api/manufacturer-requests", params={"status": "pending"}).json()
    row = next(r for r in pending if r["id"] == submitted["id"])
    assert row["requesting_business_name"] == "Mreq Approve Biz"

    approved = client.post(f"/api/manufacturer-requests/{submitted['id']}/approve").json()
    assert approved["status"] == "approved"
    assert approved["master_entry_id"] is not None

    # Now searchable in the shared master...
    search = client.get("/api/manufacturer-master", params={"search": "Approved New Drip Systems"}).json()
    assert any(m["id"] == approved["master_entry_id"] for m in search)

    # ...but the requesting business still has NOT been granted it --
    # approval only makes it selectable, authorisation is still separate.
    authorized = owner.get(f"/api/businesses/{bid}/authorized-manufacturers").json()
    assert authorized == []

    # It still has to go through the real authorisation step, same as
    # any other master entry, with the same cap.
    grant = owner.post(f"/api/businesses/{bid}/authorized-manufacturers", json={"manufacturer_master_id": approved["master_entry_id"]})
    assert grant.status_code == 200, grant.text


def test_superadmin_can_reject_a_request_with_a_reason(client):
    owner, bid = _register_business_owner("mreq-reject-owner", "Mreq Reject Biz")
    owner.put("/api/settings", json={"gstin": "27MREQ00003Z5"})
    submitted = owner.post("/api/manufacturer-requests", json={"name": "Rejected Drip Co"}).json()

    rejected = client.post(f"/api/manufacturer-requests/{submitted['id']}/reject", json={"reason": "Duplicate of an existing entry"}).json()
    assert rejected["status"] == "rejected"
    assert rejected["rejection_reason"] == "Duplicate of an existing entry"

    mine = owner.get("/api/manufacturer-requests/mine").json()
    mine_row = next(r for r in mine if r["id"] == submitted["id"])
    assert mine_row["status"] == "rejected"

    # Never ends up in the master just because someone asked.
    search = client.get("/api/manufacturer-master", params={"search": "Rejected Drip Co"}).json()
    assert search == []


def test_cannot_request_a_manufacturer_already_in_the_master(client):
    existing = client.get("/api/manufacturer-master", params={"search": "AARAV"}).json()[0]
    owner, bid = _register_business_owner("mreq-dup-master-owner", "Mreq Dup Master Biz")
    owner.put("/api/settings", json={"gstin": "27MREQ00004Z5"})
    resp = owner.post("/api/manufacturer-requests", json={"name": existing["name"]})
    assert resp.status_code == 400


def test_duplicate_pending_request_is_rejected(client):
    owner, bid = _register_business_owner("mreq-dup-pending-owner", "Mreq Dup Pending Biz")
    owner.put("/api/settings", json={"gstin": "27MREQ00005Z5"})
    first = owner.post("/api/manufacturer-requests", json={"name": "Dup Pending Drip Co"})
    assert first.status_code == 200
    second = owner.post("/api/manufacturer-requests", json={"name": "Dup Pending Drip Co"})
    assert second.status_code == 400


def test_approving_the_same_manufacturer_name_twice_reuses_one_master_entry(client):
    """Two businesses independently requesting the same real manufacturer
    must never create two master rows for it."""
    a, bid_a = _register_business_owner("mreq-reuse-a", "Mreq Reuse Biz A")
    a.put("/api/settings", json={"gstin": "27MREQ00006Z5"})
    b, bid_b = _register_business_owner("mreq-reuse-b", "Mreq Reuse Biz B")
    b.put("/api/settings", json={"gstin": "27MREQ00007Z5"})

    req_a = a.post("/api/manufacturer-requests", json={"name": "Shared Name Drip Co"}).json()
    req_b = b.post("/api/manufacturer-requests", json={"name": "Shared Name Drip Co"}).json()

    approved_a = client.post(f"/api/manufacturer-requests/{req_a['id']}/approve").json()
    approved_b = client.post(f"/api/manufacturer-requests/{req_b['id']}/approve").json()
    assert approved_a["master_entry_id"] == approved_b["master_entry_id"]


def test_third_manufacturer_cannot_be_authorized_through_any_route(client):
    """The full no-bypass proof: not the removed free-form POST, not a
    direct PUT rename of an already-authorised slot, and not a third
    authorize call even once a brand-new, superadmin-approved
    manufacturer exists in the master."""
    owner, bid = _register_business_owner("mreq-cap-owner", "Mreq Cap Biz")
    owner.put("/api/settings", json={"gstin": "27MREQ00008Z5"})

    # Get this business a brand-new, approved master entry via the real
    # request workflow, so the master list is NOT just the original 174.
    submitted = owner.post("/api/manufacturer-requests", json={"name": "Cap Test New Co"}).json()
    approved = client.post(f"/api/manufacturer-requests/{submitted['id']}/approve").json()

    existing = client.get("/api/manufacturer-master").json()
    m1, m2 = existing[0]["id"], existing[1]["id"]
    assert owner.post(f"/api/businesses/{bid}/authorized-manufacturers", json={"manufacturer_master_id": m1}).status_code == 200
    assert owner.post(f"/api/businesses/{bid}/authorized-manufacturers", json={"manufacturer_master_id": m2}).status_code == 200

    # Route 1: the (now-removed) free-form create.
    assert owner.post("/api/manufacturing-companies", json={"name": "Bypass Co"}).status_code in (404, 405)

    # Route 2: authorize a third master entry, including the brand-new
    # one that only exists because of the request/approve flow above.
    third = owner.post(f"/api/businesses/{bid}/authorized-manufacturers", json={"manufacturer_master_id": approved["master_entry_id"]})
    assert third.status_code == 400
    assert "already has 2 authorised manufacturers" in third.json()["detail"]

    # Route 3: renaming an already-authorised slot to a different,
    # unauthorised manufacturer's identity via PUT.
    companies = owner.get("/api/manufacturing-companies").json()
    linked = next(c for c in companies if c["manufacturer_master_id"] == m1)
    rename = owner.put(
        f"/api/manufacturing-companies/{linked['id']}",
        json={"name": "Sneaky Renamed Co", "technical_representative_name": "X"},
    )
    assert rename.status_code == 400

    # Confirm the cap really did hold: still exactly 2 authorised.
    final = owner.get(f"/api/businesses/{bid}/authorized-manufacturers").json()
    assert len(final) == 2
