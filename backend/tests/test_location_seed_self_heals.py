"""The location-master seed guard used to skip re-importing once the DB
had >= 40,000 villages -- a hardcoded guess that happened to sit below
the real total (44,595). A database from an older install that only
ever got a partial import (fewer villages existed in the dataset, or an
earlier bug under-seeded it) could land anywhere, including between
40,000 and the real total, and would then be stuck there forever: the
guard treated it as "already fully seeded" and never topped it up on a
later app start. The guard now compares against the CSV's own row count
instead of a hardcoded number, so a stale/partial database always
catches up to the real, current total on its next app start.
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Base, Village
from app.seed import seed, _seed_locations


def test_a_stale_partial_database_self_heals_on_the_next_seed_run(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'stale.db'}")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    seed(db)
    db.commit()
    full_count = db.query(Village).count()
    assert full_count > 44000  # the real Maharashtra total, not a demo subset

    # Simulate an old install stuck with only a partial import -- well
    # under the real total, the scenario the old ">= 40000" guard could
    # never recover from if the partial count ever landed above it.
    stale = db.query(Village).order_by(Village.id).offset(1000).all()
    for v in stale:
        db.delete(v)
    db.commit()
    assert db.query(Village).count() < 1500

    # This is exactly what runs on every app start (app/main.py's
    # lifespan -> seed() -> _seed_locations()) -- not a one-off repair
    # script.
    _seed_locations(db)
    db.commit()
    assert db.query(Village).count() == full_count

    # Re-running again (a second app restart) is a no-op, not a source
    # of duplicates.
    _seed_locations(db)
    db.commit()
    assert db.query(Village).count() == full_count

    db.close()
