"""Brief §3.2's "test cross-business data access and privilege
escalation" -- a dedicated pass at trying to reach one business's data
or staff controls from an account that has nothing to do with it,
rather than trusting that each router's own scoping is correct just
because it compiles. Two independent businesses, two independent
owners, neither aware of the other.
"""
from fastapi.testclient import TestClient

from app.main import app


def _fresh_client() -> TestClient:
    return TestClient(app)


def _register_business_owner(username: str, business_name: str) -> tuple[TestClient, int]:
    session = _fresh_client()
    signup = session.post(
        "/api/auth/register", json={"username": username, "name": username, "password": "crossbizpass1"}
    )
    assert signup.status_code == 200, signup.text
    created = session.post("/api/businesses", json={"name": business_name})
    assert created.status_code == 200, created.text
    business_id = created.json()["id"]
    session.headers["X-Business-Id"] = str(business_id)
    return session, business_id


def test_owner_cannot_read_another_businesss_farmers_or_members(client):
    a, bid_a = _register_business_owner("cross-a-owner", "Cross Test Business A")
    b, bid_b = _register_business_owner("cross-b-owner", "Cross Test Business B")

    farmer_a = a.post("/api/farmers", json={"name": "A's Farmer", "mobile": "9811100001"})
    assert farmer_a.status_code == 200
    farmer_a_id = farmer_a.json()["id"]

    # B's own farmer list never includes A's farmer...
    assert all(f["id"] != farmer_a_id for f in b.get("/api/farmers").json())
    # ...and asking for it directly by id is a 404, not a 403 -- B's
    # owner can't even confirm the id refers to a real farmer somewhere.
    assert b.get(f"/api/farmers/{farmer_a_id}").status_code == 404

    # B's owner can't list or touch A's staff either, even knowing A's
    # business id.
    assert b.get(f"/api/businesses/{bid_a}/members").status_code == 403
    assert b.post(f"/api/businesses/{bid_a}/staff/new", json={"username": "x", "name": "x", "password": "whatever12", "role": "operator"}).status_code == 403
    assert b.get(f"/api/businesses/{bid_a}/audit-log").status_code == 403


def test_sending_a_foreign_business_id_header_is_always_reverified(client):
    a, bid_a = _register_business_owner("cross-c-owner", "Cross Test Business C")
    b, bid_b = _register_business_owner("cross-d-owner", "Cross Test Business D")

    # B's own session tries to claim A's business id via the header --
    # get_active_business must reject this outright (B has no
    # membership in A at all), not silently fall back to B's own
    # business or, worse, actually act as A.
    spoofed = _fresh_client()
    spoofed.cookies = b.cookies
    spoofed.headers["X-Business-Id"] = str(bid_a)
    resp = spoofed.get("/api/farmers")
    assert resp.status_code == 403


def test_url_path_business_id_must_match_the_resolved_active_business(client):
    a, bid_a = _register_business_owner("cross-e-owner", "Cross Test Business E")
    b, bid_b = _register_business_owner("cross-f-owner", "Cross Test Business F")

    # A sends ITS OWN valid X-Business-Id (so get_active_business
    # resolves fine) but asks about business F's members via the URL --
    # the two must be cross-checked, not just the header trusted alone.
    resp = a.get(f"/api/businesses/{bid_b}/members")
    assert resp.status_code == 403


def test_membership_in_one_business_grants_nothing_in_another(client):
    """The same person can genuinely belong to two businesses (brief
    §2.3) -- confirms that still means two independent roles, not one
    set of permissions that follows them everywhere."""
    a, bid_a = _register_business_owner("cross-g-owner", "Cross Test Business G")
    b, bid_b = _register_business_owner("cross-h-owner", "Cross Test Business H")

    # B's owner invites A's owner into business H as a plain operator.
    invite = b.post(f"/api/businesses/{bid_b}/invitations", json={"role": "operator"}).json()
    joined = a.post("/api/businesses/join", json={"business_id": bid_b, "code": invite["code"]})
    assert joined.status_code == 200
    assert joined.json()["role"] == "operator"

    # Now switch A's own client over to business H and confirm it's
    # really just an operator there -- owning business G doesn't carry
    # any weight in H.
    a.headers["X-Business-Id"] = str(bid_b)
    assert a.put("/api/settings", json={"shop_name": "Hijacked From G"}).status_code == 403
    assert a.post(f"/api/businesses/{bid_b}/staff/new", json={"username": "y", "name": "y", "password": "whatever12", "role": "operator"}).status_code == 403

    # And business G, which A still really owns, is completely
    # unaffected -- switching back, A is still the owner there.
    a.headers["X-Business-Id"] = str(bid_a)
    assert a.put("/api/settings", json={"shop_name": "Still Owner Here"}).status_code == 200
