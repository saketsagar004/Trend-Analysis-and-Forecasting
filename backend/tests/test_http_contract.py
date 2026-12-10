import sys
from pathlib import Path
from unittest.mock import MagicMock
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

# Avoid loading PyTorch/TimesFM in TestClient process (Windows anyio thread-pool deadlock)
sys.modules.setdefault("timesfm", MagicMock())

from main import app, get_db
from db.database import Base


def test_http_validation_and_empty_data_contracts(tmp_path):
    empty_db_path = tmp_path / "empty.db"
    empty_engine = create_engine(f"sqlite:///{empty_db_path.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=empty_engine)
    EmptySession = sessionmaker(autocommit=False, autoflush=False, bind=empty_engine)

    def override_get_db():
        db = EmptySession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            assert client.get("/api/findings?limit=500").status_code == 422
            assert client.get("/api/findings?limit=0").status_code == 422
            assert client.get("/api/findings?limit=5").status_code == 200

            desc = client.get("/api/trends/descriptive")
            assert desc.status_code == 200
            assert desc.json() == {"dates": [], "total_findings": [], "rolling_3_mean": [], "growth_rate": []}

            fc = client.get("/api/trends/forecast")
            assert fc.status_code == 404
    finally:
        app.dependency_overrides.clear()
