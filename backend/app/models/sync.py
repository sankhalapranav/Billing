from sqlalchemy import Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import TimestampedBase


class IdempotencyRecord(TimestampedBase):
    """Lets a write survive being sent twice -- the real case being the
    offline outbox (frontend/src/lib/offlineOutbox.ts) replaying a queued
    mutation whose first attempt actually succeeded but whose response
    never made it back (the connection dropped between the server
    committing and the client reading the reply), not just a double
    click. The client generates `key` once per mutation (a uuid) and
    resends the same key on every retry of that same mutation; the first
    request to arrive with a given key runs normally and its response is
    stored here, every later request with that same key gets the stored
    response played back untouched rather than running the route (and
    its side effects, like a stock decrement or a numbered document)
    again. Keyed on `key` alone, not (key, method, path): a key is a
    client-generated uuid, unique enough on its own, and a client that
    reuses a key for a different request is a client bug this guards
    against too, not something to let through under a looser key."""

    __tablename__ = "idempotency_records"

    key: Mapped[str] = mapped_column(String, unique=True, index=True)
    method: Mapped[str] = mapped_column(String)
    path: Mapped[str] = mapped_column(String)
    response_status: Mapped[int] = mapped_column(Integer)
    # The exact bytes of the first response, replayed verbatim -- never
    # re-derived, since the whole point is that a second run must not
    # happen.
    response_body: Mapped[str] = mapped_column(Text)
    response_content_type: Mapped[str] = mapped_column(String, default="application/json")
