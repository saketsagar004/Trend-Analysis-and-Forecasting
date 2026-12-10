import json
import math
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from sqlalchemy import create_engine

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from db.database import Base


def _wait_for_server(url: str, proc: subprocess.Popen, timeout: float = 25.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            out, err = proc.communicate()
            raise RuntimeError(f"Uvicorn exited early ({proc.returncode}): {err.decode(errors='ignore')}")
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError(f"Server did not start at {url} within {timeout}s")


def _stop_server(proc: subprocess.Popen):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)


def test_http_pagination_and_descriptive_trends_real_db():
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "18001"],
        cwd=str(BACKEND_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        _wait_for_server("http://127.0.0.1:18001/api/reports/summary", proc, timeout=30.0)

        for bad_limit in (500, 0):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:18001/api/findings?limit={bad_limit}", timeout=5)
                assert False, f"Expected HTTP 422 for limit={bad_limit}"
            except urllib.error.HTTPError as e:
                assert e.code == 422

        with urllib.request.urlopen("http://127.0.0.1:18001/api/findings?limit=5", timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert len(data["items"]) <= 5

        with urllib.request.urlopen("http://127.0.0.1:18001/api/trends/descriptive", timeout=5) as resp:
            assert resp.status == 200
            desc = json.loads(resp.read().decode("utf-8"))
            assert isinstance(desc["dates"], list) and len(desc["dates"]) > 0
            for key in ("total_findings", "rolling_3_mean", "growth_rate"):
                assert all(math.isfinite(float(v)) for v in desc[key])
    except Exception:
        _stop_server(proc)
        out, err = proc.communicate()
        raise RuntimeError(f"HTTP test failed. Server stderr:\n{err.decode(errors='ignore')}")
    finally:
        _stop_server(proc)


def test_http_empty_db_contracts(tmp_path):
    empty_db = tmp_path / "empty_contract.db"
    eng = create_engine(f"sqlite:///{empty_db.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=eng)
    eng.dispose()

    env = os.environ.copy()
    env["CYBER_AUDIT_DB_PATH"] = str(empty_db)

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "18002"],
        cwd=str(BACKEND_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        _wait_for_server("http://127.0.0.1:18002/api/reports/summary", proc, timeout=30.0)

        with urllib.request.urlopen("http://127.0.0.1:18002/api/trends/descriptive", timeout=5) as resp:
            assert resp.status == 200
            assert json.loads(resp.read().decode("utf-8")) == {
                "dates": [],
                "total_findings": [],
                "rolling_3_mean": [],
                "growth_rate": [],
            }

        try:
            urllib.request.urlopen("http://127.0.0.1:18002/api/trends/forecast", timeout=5)
            assert False, "Expected HTTP 404 for empty forecast"
        except urllib.error.HTTPError as e:
            assert e.code == 404
    except Exception:
        _stop_server(proc)
        out, err = proc.communicate()
        raise RuntimeError(f"Empty-DB HTTP test failed. Server stderr:\n{err.decode(errors='ignore')}")
    finally:
        _stop_server(proc)
