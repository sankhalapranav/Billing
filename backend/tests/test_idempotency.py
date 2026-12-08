"""The offline outbox (frontend/src/lib/offlineOutbox.ts) resends a
queued write if it isn't sure the first attempt's response actually made
it back -- this guards against that retry applying the same side effect
(creating a farmer, decrementing stock) a second time, by replaying the
first response verbatim whenever the same Idempotency-Key is seen again.
"""
import uuid

from app.db import SessionLocal
from app.models import Farmer


def test_same_idempotency_key_creates_only_once(client):
    key = str(uuid.uuid4())
    payload = {"name": "Idempotency Test Farmer", "mobile": "9800011122"}

    r1 = client.post("/api/farmers", json=payload, headers={"Idempotency-Key": key})
    assert r1.status_code == 200, r1.text
    r2 = client.post("/api/farmers", json=payload, headers={"Idempotency-Key": key})
    assert r2.status_code == 200, r2.text

    # The exact same response, down to the id -- a replay, not a second create.
    assert r1.json() == r2.json()

    db = SessionLocal()
    try:
        count = db.query(Farmer).filter_by(mobile="9800011122").count()
    finally:
        db.close()
    assert count == 1


def test_different_idempotency_keys_create_separately(client):
    payload = {"name": "Idempotency Test Farmer 2", "mobile": "9800011133"}
    r1 = client.post("/api/farmers", json=payload, headers={"Idempotency-Key": str(uuid.uuid4())})
    r2 = client.post("/api/farmers", json=payload, headers={"Idempotency-Key": str(uuid.uuid4())})
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["id"] != r2.json()["id"]


def test_no_idempotency_key_behaves_as_before(client):
    payload = {"name": "Idempotency Test Farmer 3", "mobile": "9800011144"}
    r1 = client.post("/api/farmers", json=payload)
    r2 = client.post("/api/farmers", json=payload)
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["id"] != r2.json()["id"]  # no key given -- every call is its own create


def test_a_failed_request_is_not_cached_and_can_be_retried(client):
    key = str(uuid.uuid4())
    bad_payload = {"mobile": "9800011155"}  # missing required "name"

    r1 = client.post("/api/farmers", json=bad_payload, headers={"Idempotency-Key": key})
    assert r1.status_code == 422

    good_payload = {"name": "Idempotency Test Farmer 4", "mobile": "9800011155"}
    r2 = client.post("/api/farmers", json=good_payload, headers={"Idempotency-Key": key})
    assert r2.status_code == 200, r2.text  # same key, but the first attempt never succeeded
