import os
import sys
import tempfile
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))

_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
os.environ["PUSHKAR_DB_PATH"] = _tmp_db.name

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import SessionLocal, engine  # noqa: E402
from app.models import Base  # noqa: E402
from app.seed import seed  # noqa: E402
from app.services.tenancy import backfill_default_business  # noqa: E402


@pytest.fixture(scope="session")
def client():
    Base.metadata.create_all(engine)
    db = SessionLocal()
    seed(db)
    # app/main.py's lifespan calls both of these too, but TestClient
    # below is never used as a context manager (`with TestClient(...)`),
    # so that lifespan event never actually fires here -- same reason
    # seed() above is called by hand instead of relying on it.
    backfill_default_business(db)
    db.close()

    from app.main import app

    test_client = TestClient(app)
    # Every /api/* route now requires a session (app/main.py's auth
    # middleware) -- log in once as the seeded admin account so every test
    # in the suite reuses the same authenticated client, matching how a
    # real browser session behaves after logging in once.
    login = test_client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert login.status_code == 200, login.text

    # Multi-business: app startup's backfill (app/services/tenancy.py)
    # already created the one "Pushkar Irrigation" business for this
    # fresh database and made admin its owner. Every existing test in
    # this suite was written before businesses existed at all, so
    # setting X-Business-Id once, here, on the shared client -- rather
    # than touching all 316 of them -- is what keeps them passing
    # unchanged while still exercising the real tenant-scoping code path
    # (not bypassing it). A test that needs a SECOND business creates
    # its own separate client instead (see test_cross_business_isolation.py).
    mine = test_client.get("/api/businesses/mine")
    assert mine.status_code == 200, mine.text
    business_id = mine.json()[0]["id"]
    test_client.headers["X-Business-Id"] = str(business_id)
    return test_client
