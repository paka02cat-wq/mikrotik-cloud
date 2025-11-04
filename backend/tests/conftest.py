import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

# Ensure backend/ is importable
ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.main import app as fastapi_app  # noqa: E402
import app.main as app_main  # noqa: E402

@pytest.fixture()
def client(monkeypatch):
    # Disable real DB init on startup
    monkeypatch.setattr(app_main, "init_db", lambda: None, raising=True)
    with TestClient(fastapi_app) as c:
        yield c
