import ast
import re
from importlib.metadata import version
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
APP_FILES = [ROOT / "main.py", *sorted((ROOT / "routers").glob("*.py")), *sorted((ROOT / "services").glob("*.py"))]
REMOVED_DEPS = {"motor", "python-jose", "passlib", "graphviz", "requests", "aiofiles"}


def _requirements():
    reqs = {}
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            name, _, ver = line.partition("==")
            reqs[re.sub(r"\[.*\]", "", name).lower()] = ver
    return reqs


def test_requirements_are_pinned():
    assert all(_requirements().values()), "every requirement must be pinned with =="


def test_removed_dependencies_stay_removed():
    assert not REMOVED_DEPS & set(_requirements())


@pytest.mark.parametrize("name, pinned", sorted(_requirements().items()))
def test_installed_matches_pin(name, pinned):
    assert version(name) == pinned


@pytest.mark.parametrize("path", APP_FILES, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_no_debug_print(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    prints = [n.lineno for n in ast.walk(tree)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"]
    assert not prints, f"use logging instead of print (lines {prints})"


def test_tm_templates_path_is_absolute():
    from routers import tm_router
    assert all(Path(p).is_absolute() for p in tm_router.templates.env.loader.searchpath)


def test_env_example_lists_required_key():
    assert "OPENAI_API_KEY=" in (ROOT / ".env.example").read_text(encoding="utf-8")


def test_legacy_static_data_removed():
    assert not (ROOT / "static" / "data").exists()
