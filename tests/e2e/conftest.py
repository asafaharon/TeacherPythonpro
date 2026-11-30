"""
End-to-end fixtures: a real uvicorn server on a free port with OpenAI replaced by the
deterministic fake (E2E_FAKE_OPENAI=1), and Playwright pages that record console errors.

Run with:  pytest -m e2e tests/e2e
"""
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PYODIDE_URL = "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/pyodide.js"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_server(extra_env=None):
    port = _free_port()
    env = {
        **os.environ,
        "E2E_FAKE_OPENAI": "1",
        "OPENAI_API_KEY": "e2e-not-a-real-key",
        "PYTHONUNBUFFERED": "1",
        **(extra_env or {}),
    }
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port),
         "--log-level", "warning"],
        cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 30
    while time.time() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"server exited:\n{proc.stdout.read().decode(errors='replace')}")
        try:
            urllib.request.urlopen(url + "/static/content/index.json", timeout=1)
            return proc, url
        except OSError:
            time.sleep(0.2)
    proc.kill()
    raise RuntimeError("server did not start in 30s")


def stop_server(proc):
    proc.terminate()
    try:
        proc.wait(10)
    except subprocess.TimeoutExpired:
        proc.kill()


@pytest.fixture(scope="module")
def server():
    """One server per test module, so in-memory rate limits do not leak between modules."""
    proc, url = start_server()
    yield url
    stop_server(proc)


@pytest.fixture(scope="session")
def pyodide_online():
    try:
        urllib.request.urlopen(urllib.request.Request(PYODIDE_URL, method="HEAD"), timeout=10)
    except OSError as exc:
        pytest.skip(f"Pyodide CDN not reachable, browser Python tests skipped ({exc})")


@pytest.fixture
def console_errors(page):
    """Console errors and uncaught page errors; assert it is empty at the end of a test."""
    errors = []
    page.on("console", lambda msg: errors.append(f"console: {msg.text}") if msg.type == "error" else None)
    page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))
    return errors


@pytest.fixture(autouse=True)
def _timeouts(request):
    if "page" in request.fixturenames:
        page = request.getfixturevalue("page")
        page.set_default_timeout(15_000)
