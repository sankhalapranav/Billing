"""Brief §7.1's "simultaneous user and transaction tests" -- Phase 1's
own baseline audit (TEST_REPORT.md §7) already flagged document
numbering (app/services/numbering.py) as a read-count-then-insert
pattern with no locking, "real today, higher-odds once multiple users
exist" -- and multiple users are real now (Phase 3). This characterises
what actually happens under a genuine race, rather than assuming either
"it's fine" or "it's broken": the unique constraint on quotation_number/
invoice_number (app/models/billing.py) means a true race can never
produce two rows with the same number (silent data corruption), but it
can surface as a hard failure for whichever request loses the race.
"""
import threading


def test_concurrent_quotation_creation_never_produces_duplicate_numbers(client):
    """N threads create a quotation for the same business at the same
    moment. Whatever the exact mix of successes/failures, two things
    must always hold: every successfully-created quotation has a
    number nobody else also got, and no 500 reaches the caller for a
    reason other than that exact race (a crash, a wrong-shape error)."""
    farmer = client.post("/api/farmers", json={"name": "Concurrency Test Farmer", "mobile": "9800000011"}).json()

    n = 8
    results: list[tuple[int, dict]] = [None] * n  # type: ignore[list-item]
    barrier = threading.Barrier(n)

    def create_one(i: int) -> None:
        barrier.wait()  # line every thread up so they fire as close to simultaneously as possible
        resp = client.post(
            "/api/quotations",
            json={
                "farmer_id": farmer["id"],
                "date": "2026-12-15",
                "cgst_pct": 2.5,
                "sgst_pct": 2.5,
                "subsidy_pct": 0,
                "items": [],
            },
        )
        results[i] = (resp.status_code, resp.json() if resp.status_code != 500 else {"raw": resp.text})

    threads = [threading.Thread(target=create_one, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    successes = [body for status, body in results if status == 200]
    failures = [(status, body) for status, body in results if status != 200]

    # The real, pre-existing risk this test exists to catch: two
    # different quotations silently sharing one number. This must never
    # happen regardless of how many requests actually succeeded.
    numbers = [q["quotation_number"] for q in successes]
    assert len(numbers) == len(set(numbers)), f"duplicate quotation numbers were allocated: {numbers}"

    # Every quotation that *was* created must be real and independently
    # retrievable (not a phantom/partial row from a half-finished race).
    for q in successes:
        assert client.get(f"/api/quotations/{q['id']}").status_code == 200

    # Any failure must be the known, honest shape of this exact race
    # (a UNIQUE-constraint violation bubbling up as a 500/409) -- never
    # a 422 (bad request shape) or a 404, which would mean something
    # other than the numbering race broke.
    for status, body in failures:
        assert status in (500, 409), f"unexpected failure mode for a numbering race: {status} {body}"

    print(f"\nconcurrent quotation creation: {len(successes)}/{n} succeeded, {len(failures)} lost the race")


def test_concurrent_cash_sale_creation_never_produces_duplicate_bill_numbers(client):
    n = 8
    results: list[tuple[int, dict]] = [None] * n  # type: ignore[list-item]
    barrier = threading.Barrier(n)

    def create_one(i: int) -> None:
        barrier.wait()
        resp = client.post(
            "/api/cash-sales",
            json={
                "date": "2026-12-15",
                "customer_name": "Concurrency Cash Customer",
                "items": [{"description": "Item", "quantity": 1, "rate_paise": 10000, "unit": "No."}],
            },
        )
        results[i] = (resp.status_code, resp.json() if resp.status_code != 500 else {"raw": resp.text})

    threads = [threading.Thread(target=create_one, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    successes = [body for status, body in results if status == 200]
    numbers = [cs["bill_number"] for cs in successes]
    assert len(numbers) == len(set(numbers)), f"duplicate cash-sale bill numbers were allocated: {numbers}"
    assert len(successes) == n, f"expected all {n} concurrent cash sales to succeed via retry, got {results}"


def test_concurrent_voucher_creation_never_produces_duplicate_voucher_numbers(client):
    farmer = client.post("/api/farmers", json={"name": "Voucher Concurrency Farmer", "mobile": "9800000012"}).json()

    n = 8
    results: list[tuple[int, dict]] = [None] * n  # type: ignore[list-item]
    barrier = threading.Barrier(n)

    def create_one(i: int) -> None:
        barrier.wait()
        resp = client.post(
            "/api/vouchers",
            json={
                "voucher_type": "receipt",
                "date": "2026-12-15",
                "party_type": "farmer",
                "party_id": farmer["id"],
                "party_name": farmer["name"],
                "amount_paise": 10000,
                "payment_mode": "Cash",
            },
        )
        results[i] = (resp.status_code, resp.json() if resp.status_code != 500 else {"raw": resp.text})

    threads = [threading.Thread(target=create_one, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    successes = [body for status, body in results if status == 200]
    numbers = [v["voucher_number"] for v in successes]
    assert len(numbers) == len(set(numbers)), f"duplicate voucher numbers were allocated: {numbers}"
    assert len(successes) == n, f"expected all {n} concurrent vouchers to succeed via retry, got {results}"
