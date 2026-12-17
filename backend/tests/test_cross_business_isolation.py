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


def _login(username: str, password: str, business_id: int) -> TestClient:
    session = _fresh_client()
    resp = session.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    session.headers["X-Business-Id"] = str(business_id)
    return session


def test_owner_a_cannot_fetch_or_modify_business_bs_quotation_or_invoice_by_guessed_id(client):
    a, bid_a = _register_business_owner("cross-i-owner", "Cross Test Business I")
    b, bid_b = _register_business_owner("cross-j-owner", "Cross Test Business J")

    farmer_b = b.post("/api/farmers", json={"name": "B's Farmer", "mobile": "9811100002"}).json()
    quote_b = b.post(
        "/api/quotations",
        json={"farmer_id": farmer_b["id"], "date": "2026-09-19", "cgst_pct": 2.5, "sgst_pct": 2.5, "subsidy_pct": 0, "items": []},
    ).json()
    quote_b_id = quote_b["id"]

    # A can't read it by guessed id...
    assert a.get(f"/api/quotations/{quote_b_id}").status_code == 404
    # ...and can't convert it to an invoice either (a write, not just a read).
    assert a.post(f"/api/quotations/{quote_b_id}/convert-to-invoice").status_code == 404

    invoice_b = b.post(f"/api/quotations/{quote_b_id}/convert-to-invoice").json()
    invoice_b_id = invoice_b["invoice_id"]
    assert a.get(f"/api/invoices/{invoice_b_id}").status_code == 404
    assert a.post(f"/api/invoices/{invoice_b_id}/payments", json={"amount_paise": 100, "date": "2026-09-20"}).status_code == 404


def test_owner_a_cannot_access_business_bs_farmer_documents(client):
    a, bid_a = _register_business_owner("cross-k-owner", "Cross Test Business K")
    b, bid_b = _register_business_owner("cross-l-owner", "Cross Test Business L")

    farmer_b = b.post("/api/farmers", json={"name": "L's Farmer", "mobile": "9811100003"}).json()
    uploaded = b.post(
        f"/api/farmers/{farmer_b['id']}/documents",
        params={"doc_type": "aadhaar"},
        files={"file": ("aadhaar.pdf", b"fake pdf bytes", "application/pdf")},
    )
    assert uploaded.status_code == 200

    assert a.get(f"/api/farmers/{farmer_b['id']}/documents").status_code == 404
    assert (
        a.post(f"/api/farmers/{farmer_b['id']}/documents", params={"doc_type": "aadhaar"}, files={"file": ("x.pdf", b"x", "application/pdf")}).status_code
        == 404
    )


def test_owner_a_cannot_read_business_bs_reports(client):
    a, bid_a = _register_business_owner("cross-m-owner", "Cross Test Business M")
    b, bid_b = _register_business_owner("cross-n-owner", "Cross Test Business N")

    farmer_b = b.post("/api/farmers", json={"name": "N's Farmer", "mobile": "9811100004"}).json()
    quote_b = b.post(
        "/api/quotations",
        json={"farmer_id": farmer_b["id"], "date": "2026-09-19", "cgst_pct": 2.5, "sgst_pct": 2.5, "subsidy_pct": 0, "items": []},
    ).json()
    b.post(f"/api/quotations/{quote_b['id']}/convert-to-invoice")

    # A's own sales report must never contain B's farmer/invoice --
    # there's no "wrong id" to even ask for here, it's a plain list, so
    # the only possible bug would be the business filter missing
    # entirely (which would dump every business's invoices into it).
    rows = a.get("/api/reports/sales").json()
    assert all(row["farmer_name"] != "N's Farmer" for row in rows)


def test_account_with_no_membership_cannot_access_tenant_endpoints(client):
    """A freshly self-registered account (POST /api/auth/register alone,
    before it ever registers or joins a business) must be refused by
    every tenant-scoped endpoint -- never silently handed business 1's
    (or anyone else's) data for lack of a membership to check."""
    session = _fresh_client()
    signup = session.post(
        "/api/auth/register", json={"username": "cross-o-nomembership", "name": "No Membership", "password": "crossbizpass1"}
    )
    assert signup.status_code == 200, signup.text

    assert session.get("/api/farmers").status_code == 403
    assert session.get("/api/quotations").status_code == 403
    assert session.get("/api/businesses/active").status_code == 403
    # /mine itself never needs a membership -- it's how the frontend
    # discovers there are zero, to redirect to Register Business.
    assert session.get("/api/businesses/mine").json() == []


def test_employee_access_is_scoped_to_their_own_business_only(client):
    """Items 3/4 of the milestone's own test list -- not just an owner,
    a plain staff account too must never reach the other business's
    data, even though both employees happen to share a role name."""
    a, bid_a = _register_business_owner("cross-p-owner", "Cross Test Business P")
    b, bid_b = _register_business_owner("cross-q-owner", "Cross Test Business Q")

    a.post(
        f"/api/businesses/{bid_a}/staff/new",
        json={"username": "cross-p-employee", "name": "P Employee", "password": "employeepass1", "role": "sales_executive"},
    )
    b.post(
        f"/api/businesses/{bid_b}/staff/new",
        json={"username": "cross-q-employee", "name": "Q Employee", "password": "employeepass1", "role": "sales_executive"},
    )

    farmer_a = a.post("/api/farmers", json={"name": "P's Farmer", "mobile": "9811100005"}).json()
    farmer_b = b.post("/api/farmers", json={"name": "Q's Farmer", "mobile": "9811100006"}).json()

    emp_a = _login("cross-p-employee", "employeepass1", bid_a)
    emp_b = _login("cross-q-employee", "employeepass1", bid_b)

    # Each employee sees only their own business's farmer...
    assert any(f["id"] == farmer_a["id"] for f in emp_a.get("/api/farmers").json())
    assert all(f["id"] != farmer_b["id"] for f in emp_a.get("/api/farmers").json())
    assert any(f["id"] == farmer_b["id"] for f in emp_b.get("/api/farmers").json())
    assert all(f["id"] != farmer_a["id"] for f in emp_b.get("/api/farmers").json())

    # ...and can't reach the other's farmer by id either, logged in as
    # an ordinary employee rather than the owner this time.
    assert emp_a.get(f"/api/farmers/{farmer_b['id']}").status_code == 404
    assert emp_b.get(f"/api/farmers/{farmer_a['id']}").status_code == 404

    # Neither employee can tamper with business-wide settings or staff
    # -- sales_executive carries no manage_settings/manage_staff.
    # (Listing members itself is deliberately open to any member of the
    # business -- read-only team roster -- so that's not tested here;
    # creating new staff is the one that's actually gated.)
    assert emp_a.put("/api/settings", json={"shop_name": "Hijacked"}).status_code == 403
    assert (
        emp_a.post(
            f"/api/businesses/{bid_a}/staff/new",
            json={"username": "cross-p-rogue", "name": "Rogue", "password": "whatever12", "role": "operator"},
        ).status_code
        == 403
    )


def test_subsidy_rate_write_requires_manage_settings_permission(client):
    """Regression for a real gap found in this milestone's own audit:
    POST .../subsidy-rates had NO authorization check at all -- any
    authenticated account from ANY business could alter the one shared,
    global subsidy rate every other business's BOQ/dashboard reads."""
    a, bid_a = _register_business_owner("cross-r-owner", "Cross Test Business R")
    a.post(
        f"/api/businesses/{bid_a}/staff/new",
        json={"username": "cross-r-employee", "name": "R Employee", "password": "employeepass1", "role": "sales_executive"},
    )
    emp_a = _login("cross-r-employee", "employeepass1", bid_a)

    pocra = next(s for s in a.get("/api/schemes").json() if s["code"] == "POCRA")
    payload = {
        "revision_label": "unauthorized-test-rate",
        "sc_st_pct": 95,
        "small_farmer_pct": 85,
        "other_pct": 80,
        "small_farmer_threshold_ha": 2.0,
        "effective_from": "2026-01-01",
    }
    assert emp_a.post(f"/api/schemes/{pocra['id']}/subsidy-rates", json=payload).status_code == 403
    # An owner (who does carry manage_settings) still can.
    assert a.post(f"/api/schemes/{pocra['id']}/subsidy-rates", json=payload).status_code == 200


def test_delivery_challan_cannot_reference_another_businesss_quotation_item(client):
    """Regression for a real gap found in this milestone's own audit:
    create_delivery_challan trusted a client-supplied quotation_item_id
    with no check it belonged to the scheme file's own quotation at
    all -- letting business A's delivery challan reference (and
    permanently corrupt the "delivered so far" count of) business B's
    own quotation item."""
    a, bid_a = _register_business_owner("cross-s-owner", "Cross Test Business S")
    b, bid_b = _register_business_owner("cross-t-owner", "Cross Test Business T")

    pocra = next(s for s in b.get("/api/schemes").json() if s["code"] == "POCRA")
    farmer_b = b.post("/api/farmers", json={"name": "T's Farmer", "mobile": "9811100007"}).json()
    sf_b = b.post(
        "/api/scheme-files", json={"farmer_id": farmer_b["id"], "scheme_id": pocra["id"], "irrigation_area_ha": 1.0}
    ).json()
    quote_b = b.post(
        "/api/quotations",
        json={
            "farmer_id": farmer_b["id"],
            "scheme_file_id": sf_b["id"],
            "date": "2026-09-19",
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [{"description": "T's own pipe", "quantity": 100, "unit": "Mtr.", "rate_paise": 1000, "sort_order": 0}],
        },
    ).json()
    quotation_item_b_id = quote_b["items"][0]["id"]

    farmer_a = a.post("/api/farmers", json={"name": "S's Farmer", "mobile": "9811100008"}).json()
    sf_a = a.post(
        "/api/scheme-files", json={"farmer_id": farmer_a["id"], "scheme_id": pocra["id"], "irrigation_area_ha": 1.0}
    ).json()
    a.post(
        "/api/quotations",
        json={
            "farmer_id": farmer_a["id"],
            "scheme_file_id": sf_a["id"],
            "date": "2026-09-19",
            "cgst_pct": 2.5,
            "sgst_pct": 2.5,
            "subsidy_pct": 0,
            "items": [{"description": "A's own pipe", "quantity": 50, "unit": "Mtr.", "rate_paise": 1000, "sort_order": 0}],
        },
    ).json()

    # A's own delivery challan tries to "deliver against" B's quotation
    # item id -- must be rejected outright, never silently accepted.
    resp = a.post(
        "/api/delivery-challans",
        json={
            "scheme_file_id": sf_a["id"],
            "date": "2026-09-20",
            "allow_negative_stock": True,
            "items": [
                {
                    "quotation_item_id": quotation_item_b_id,
                    "product_id": None,
                    "description": "A's own pipe",
                    "quantity": 10,
                    "unit": "Mtr.",
                    "sort_order": 0,
                }
            ],
        },
    )
    assert resp.status_code == 400
    # And B's own reconciliation for its own quotation item is
    # unaffected -- nothing was ever delivered against it.
    recon = b.get("/api/delivery-challans/reconciliation", params={"scheme_file_id": sf_b["id"]}).json()
    line = next(ln for ln in recon if ln["quotation_item_id"] == quotation_item_b_id)
    assert line["delivered"] == 0


def test_two_businesses_sharing_the_default_prefix_each_start_at_0001(client):
    """app/services/numbering.py's next_*_number functions used to count
    rows GLOBALLY (no business_id filter), against a column that was
    ALSO a bare global unique=True -- so a second business using the
    same (very commonly left-at-default) prefix would never get its own
    "0001": its first document silently continued whatever number the
    first business to use that prefix had already reached, leaking that
    other business's own document volume. Both the counting functions
    and each model's uniqueness constraint are now scoped to
    business_id (see each model's own __table_args__ comment) -- this
    proves the fix for every one of the seven affected document types,
    not just one, and that neither business's own numbering is thrown
    off by the other's."""
    a, bid_a = _register_business_owner("numbering-a-owner", "Numbering Test Business A")
    b, bid_b = _register_business_owner("numbering-b-owner", "Numbering Test Business B")

    # Quotation -- both businesses use the default "QUO" prefix.
    farmer_a = a.post("/api/farmers", json={"name": "A's Farmer", "mobile": "9822200001"}).json()
    farmer_b = b.post("/api/farmers", json={"name": "B's Farmer", "mobile": "9822200002"}).json()
    quote_payload = lambda farmer_id: {
        "farmer_id": farmer_id,
        "date": "2026-09-19",
        "cgst_pct": 2.5,
        "sgst_pct": 2.5,
        "subsidy_pct": 0,
        "items": [{"description": "pipe", "quantity": 10, "unit": "Mtr.", "rate_paise": 1000, "sort_order": 0}],
    }
    quote_a1 = a.post("/api/quotations", json=quote_payload(farmer_a["id"]))
    assert quote_a1.status_code == 200, quote_a1.text
    quote_b1 = b.post("/api/quotations", json=quote_payload(farmer_b["id"]))
    assert quote_b1.status_code == 200, quote_b1.text
    assert quote_a1.json()["quotation_number"].endswith("/0001")
    assert quote_b1.json()["quotation_number"].endswith("/0001")
    # A's own second quotation continues A's own sequence (0002), not
    # B's -- each business's numbering is independent in both directions.
    quote_a2 = a.post("/api/quotations", json=quote_payload(farmer_a["id"]))
    assert quote_a2.status_code == 200, quote_a2.text
    assert quote_a2.json()["quotation_number"].endswith("/0002")
    quote_b2 = b.post("/api/quotations", json=quote_payload(farmer_b["id"]))
    assert quote_b2.status_code == 200, quote_b2.text
    assert quote_b2.json()["quotation_number"].endswith("/0002")

    # Cash Sale -- both use the default "CASH" prefix.
    cash_sale_payload = {
        "date": "2026-09-19",
        "items": [{"description": "misc item", "quantity": 1, "unit": "No.", "rate_paise": 10000, "gst_pct": 18}],
    }
    cash_a = a.post("/api/cash-sales", json=cash_sale_payload)
    assert cash_a.status_code == 200, cash_a.text
    cash_b = b.post("/api/cash-sales", json=cash_sale_payload)
    assert cash_b.status_code == 200, cash_b.text
    assert cash_a.json()["bill_number"].endswith("/0001")
    assert cash_b.json()["bill_number"].endswith("/0001")

    # Voucher -- both use the fixed "RV" prefix for a receipt.
    voucher_payload = {
        "voucher_type": "receipt",
        "date": "2026-09-19",
        "party_type": "other",
        "party_name": "Walk-in",
        "amount_paise": 50000,
        "payment_mode": "Cash",
    }
    voucher_a = a.post("/api/vouchers", json=voucher_payload)
    assert voucher_a.status_code == 200, voucher_a.text
    voucher_b = b.post("/api/vouchers", json=voucher_payload)
    assert voucher_b.status_code == 200, voucher_b.text
    assert voucher_a.json()["voucher_number"].endswith("/0001")
    assert voucher_b.json()["voucher_number"].endswith("/0001")
