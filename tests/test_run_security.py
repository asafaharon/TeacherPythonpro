"""
/run no longer executes code on the server: student code runs in the browser with
Pyodide (static/js/py-worker.js). These tests used to be xfail(strict) documenting
exec() inside the server process; they now guard that it stays that way.
"""
import ast
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.security


def test_run_is_gone(client):
    r = client.post("/run", json={"code": "print(1 + 1)"})
    assert r.status_code == 410
    assert "output" not in r.json() and "בדפדפן" in r.json()["error"]


def test_run_cannot_read_server_files(client, tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP-SECRET-VALUE", encoding="utf-8")
    r = client.post("/run", json={"code": f"print(open({str(secret)!r}).read())"})
    assert r.status_code == 410 and "TOP-SECRET-VALUE" not in r.text


def test_run_blocks_os_module(client, tmp_path):
    marker = tmp_path / "created-by-run"
    code = f"import os\nos.makedirs({str(marker)!r})\nprint(os.getcwd())"
    r = client.post("/run", json={"code": code})
    assert r.status_code == 410 and str(ROOT) not in r.text
    assert not marker.exists()


def test_run_cannot_see_api_key(client):
    r = client.post("/run", json={"code": "import os\nprint(os.environ.get('OPENAI_API_KEY'))"})
    assert "test-key-not-real" not in r.text


def test_run_infinite_loop_is_killed():
    # Child process so the test is bounded even if the server misbehaves. Importing the app
    # alone takes several seconds (more under load), so the outer timeout is generous and the
    # real check is the request itself, timed inside the child: it must answer quickly.
    script = textwrap.dedent("""
        import time
        from fastapi.testclient import TestClient
        from main import app
        client = TestClient(app)
        t = time.perf_counter()
        r = client.post("/run", json={"code": "while True: pass"})
        print(r.status_code, round(time.perf_counter() - t, 3))
    """)
    env = {**os.environ, "OPENAI_API_KEY": "test-key-not-real"}
    res = subprocess.run([sys.executable, "-c", script], cwd=ROOT, env=env, timeout=60, capture_output=True, text=True)
    status, seconds = res.stdout.split()
    assert status == "410"
    assert float(seconds) < 5, f"/run took {seconds}s: the request must not run the code"


@pytest.mark.parametrize("path", sorted((ROOT / "routers").glob("*.py")) + sorted((ROOT / "services").glob("*.py")),
                         ids=lambda p: p.name)
def test_no_exec_or_eval_on_server(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    calls = [n.func.id for n in ast.walk(tree)
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in {"exec", "eval", "compile"}]
    assert not calls, f"{path.name} calls {calls}"


def test_module_page_uses_browser_runner():
    js = (ROOT / "static" / "js" / "module.js").read_text(encoding="utf-8")
    assert 'fetch("/run"' not in js and "new PyRunner(" in js
    worker = (ROOT / "static" / "js" / "py-worker.js").read_text(encoding="utf-8")
    assert "const PYODIDE_VERSION = '0.26.4';" in worker  # pinned
