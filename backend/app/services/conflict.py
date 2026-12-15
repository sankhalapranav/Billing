"""Optimistic concurrency for the offline outbox (frontend/src/lib/
offlineOutbox.ts): a PUT queued while offline was built against whatever
the client last loaded, possibly minutes or hours before it actually
syncs, during which another device could have saved its own edit to the
same record. Silently applying the older, offline-queued edit over that
newer save would lose it with no trace it ever happened -- raising 409
instead lets the frontend flag the record for the shop owner to look at
and decide, rather than one device's edit winning just because it
happened to sync last.

Wired up for Farmer, Quotation, LandParcel and SchemeFile (the records
most likely to be edited concurrently from two devices or two staff
members, now that Phase 3 lets more than one person work the same
business) -- every other PUT endpoint still behaves exactly as before,
since this only runs at all when the caller actually passes
expected_updated_at.
"""
from __future__ import annotations

from datetime import datetime

from fastapi import HTTPException


def check_not_modified_since(current_updated_at: datetime, expected_updated_at: str | None, current: dict) -> None:
    """Raises 409 (never a quiet overwrite) when `current_updated_at`
    doesn't match what the client last saw. `current` is the record as it
    stands right now (typically its own *Out schema, already
    `model_dump`'d by the caller) -- carried in the 409 body so the
    frontend can show the shop owner what actually changed, not just
    report a bare conflict."""
    if expected_updated_at is None:
        return  # caller didn't send one (an older client, or a plain online save) -- unchanged behaviour
    try:
        expected = datetime.fromisoformat(expected_updated_at)
    except ValueError:
        return  # malformed rather than absent -- fail open, never block a real save over a formatting slip
    # A tiny tolerance for serialization round-tripping (JSON has no
    # native datetime type, so this always passes through at least one
    # ISO-8601 string<->datetime conversion each way) -- not for two
    # genuinely separate saves, which are always milliseconds apart at
    # the very least.
    if abs((current_updated_at - expected).total_seconds()) > 0.001:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "This record was changed elsewhere since you last loaded it.",
                "current": current,
            },
        )
