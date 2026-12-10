import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _wait_for_server(url: str, timeout: float = 25.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError(f"Server did not start at {url} within {timeout}s")


def test_http_pagination_and_trends_over_real_http():
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "18001",
        ],
        cwd=str(BACKEND_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        _wait_for_server("http://127.0.0.1:18001/api/reports/summary", timeout=30.0)

        # Invalid pagination: limit=500 -> 422
        try:
            urllib.request.urlopen("http://127.0.0.1:18001/api/findings?limit=500", timeout=5)
            assert False, "Expected HTTP 422 for limit=500"
        except urllib.error.HTTPError as e:
            assert e.code == 422

        # Invalid pagination: limit=0 -> 422
        try:
            urllib.request.urlopen("http://127.0.0.1:18001/api/findings?limit=0", timeout=5)
            assert False, "Expected HTTP 422 for limit=0"
        except urllib.error.HTTPError as e:
            assert e.code == 422

        # Valid pagination: limit=5 -> 200
        with urllib.request.urlopen("http://127.0.0.1:18001/api/findings?limit=5", timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert len(data["items"]) <= 5

        # Descriptive trends -> 200
        with urllib.request.urlopen("http://127.0.0.1:18001/api/trends/descriptive", timeout=5) as resp:
            assert resp.status == 200
            desc = json.loads(resp.read().decode("utf-8"))
            assert isinstance(desc["dates"], list)
            assert len(desc["dates"]) > 0
    finally:
        proc.terminate()
        proc.wait(timeout=5)
