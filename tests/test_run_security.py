"""
/run executes user code with exec() inside the server process.

These tests document the CURRENT (unsafe) behaviour. They are xfail(strict=True):
they describe what an isolated runner must guarantee, and will start passing
(XPASS -> suite failure, prompting marker removal) once /run is isolated.
The site is not public yet, but these must pass before it is.
"""
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.security


def test_run_basic_output(client):
    assert client.post("/run", json={"code": "print(1 + 1)"}).json() == {"output": "2\n"}


def test_run_reports_errors(client):
    assert client.post("/run", json={"code": "1/0"}).json() == {"error": "division by zero"}


@pytest.mark.xfail(strict=True, reason="SECURITY: /run can read arbitrary server files")
def test_run_cannot_read_server_files(client, tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP-SECRET-VALUE", encoding="utf-8")
    code = f"print(open({str(secret)!r}).read())"
    body = client.post("/run", json={"code": code}).json()
    assert "TOP-SECRET-VALUE" not in body.get("output", "")


@pytest.mark.xfail(strict=True, reason="SECURITY: /run allows `import os` (env vars, shell, filesystem)")
def test_run_blocks_os_module(client):
    body = client.post("/run", json={"code": "import os\nprint(os.getcwd())"}).json()
    assert "error" in body and "output" not in body


@pytest.mark.xfail(strict=True, reason="SECURITY: /run can read OPENAI_API_KEY from the process environment")
def test_run_cannot_see_api_key(client):
    body = client.post("/run", json={"code": "import os\nprint(os.environ.get('OPENAI_API_KEY'))"}).json()
    assert "test-key-not-real" not in body.get("output", "")


@pytest.mark.xfail(strict=True, reason="SECURITY: /run has no timeout; an infinite loop hangs the server")
def test_run_infinite_loop_is_killed():
    # Run in a child process so the test itself is bounded by `timeout`
    # regardless of what the server does.
    script = textwrap.dedent("""
        from fastapi.testclient import TestClient
        from main import app
        r = TestClient(app).post("/run", json={"code": "while True: pass"})
        print(r.status_code)
    """)
    env = {**os.environ, "OPENAI_API_KEY": "test-key-not-real"}
    try:
        subprocess.run([sys.executable, "-c", script], cwd=ROOT, env=env, timeout=8, capture_output=True)
    except subprocess.TimeoutExpired:
        pytest.fail("server did not stop the infinite loop within 8s")
