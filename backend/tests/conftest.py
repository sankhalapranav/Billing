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


@pytest.fixture(scope="session")
def client():
    Base.metadata.create_all(engine)
    db = SessionLocal()
    seed(db)
    db.close()

    from app.main import app

    test_client = TestClient(app)
    # Every /api/* route now requires a session (app/main.py's auth
    # middleware) -- log in once as the seeded admin account so every test
    # in the suite reuses the same authenticated client, matching how a
    # real browser session behaves after logging in once.
    login = test_client.post("/api/auth/login", json={"username": "admin", "password": "changeme123"})
    assert login.status_code == 200, login.text
    return test_client
