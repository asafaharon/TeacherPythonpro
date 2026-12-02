"""
Syntax-check inline <script> blocks of every template and every static JS file with
`node --check`. The automaton pages keep all their JS inline, so a typo there would
otherwise only show up in the browser. Skipped when node is not installed.
"""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")

TEMPLATES = sorted((ROOT / "templates").glob("*.html"))
STATIC_JS = sorted((ROOT / "static" / "js").glob("*.js"))
INLINE = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.S)


def _check(code, tmp_path, name):
    f = tmp_path / f"{name}.js"
    f.write_text(code, encoding="utf-8")
    res = subprocess.run([NODE, "--check", str(f)], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr


@pytest.mark.parametrize("path", TEMPLATES, ids=lambda p: p.name)
def test_inline_scripts_parse(path, tmp_path):
    blocks = INLINE.findall(path.read_text(encoding="utf-8"))
    for i, code in enumerate(blocks):
        _check(code, tmp_path, f"{path.stem}_{i}")


@pytest.mark.parametrize("path", STATIC_JS, ids=lambda p: p.name)
def test_static_js_parses(path, tmp_path):
    _check(path.read_text(encoding="utf-8"), tmp_path, path.stem)
