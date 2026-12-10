import asyncio
import sys
from pathlib import Path
from unittest.mock import MagicMock
import httpx
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

# Avoid loading PyTorch/TimesFM in HTTP contract test process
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

    async def _run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            r_high = await client.get("/api/findings?limit=500")
            assert r_high.status_code == 422

            r_zero = await client.get("/api/findings?limit=0")
            assert r_zero.status_code == 422

            r_ok = await client.get("/api/findings?limit=5")
            assert r_ok.status_code == 200
            assert r_ok.json()["items"] == []

            desc = await client.get("/api/trends/descriptive")
            assert desc.status_code == 200
            assert desc.json() == {"dates": [], "total_findings": [], "rolling_3_mean": [], "growth_rate": []}

            fc = await client.get("/api/trends/forecast")
            assert fc.status_code == 404

    try:
        asyncio.run(_run())
    finally:
        app.dependency_overrides.clear()
