import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "static" / "css" / "style.css").read_text(encoding="utf-8")
SOURCES = list((ROOT / "templates").glob("*.html")) + list((ROOT / "static" / "js").glob("*.js"))


def _top_level_rules(css):
    """(selector, body) pairs outside @media blocks, comments removed."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out, depth, start, sel = [], 0, 0, None
    for i, c in enumerate(css):
        if c == "{":
            if depth == 0:
                sel = css[start:i].strip()
            depth += 1
            if depth == 1:
                body_start = i + 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                out.append((sel, css[body_start:i]))
                start = i + 1
    return [(s, b) for s, b in out if not s.startswith("@")]


def test_no_duplicate_top_level_selectors():
    counts = Counter(re.sub(r"\s+", " ", rule) for rule, _ in _top_level_rules(CSS))
    dupes = {s: n for s, n in counts.items() if n > 1}
    assert not dupes, dupes


def _used_tp_classes():
    used = set()
    for path in SOURCES:
        text = path.read_text(encoding="utf-8")
        for attr in re.findall(r'class(?:Name)?\s*=\s*["\'`]([^"\'`]*)["\'`]', text):
            used |= {c for c in attr.split() if c.startswith("tp-") and "${" not in c}
        # classes added from JS: classList.add('tp-x') / span.className = 'tp-x' / ternaries returning 'tp-x'
        used |= set(re.findall(r"['\"](tp-[a-z0-9_-]+)['\"]", text))
    return used


def test_every_used_tp_class_is_defined():
    defined = set(re.findall(r"\.(tp-[a-z0-9_-]+)", CSS))
    missing = sorted(_used_tp_classes() - defined)
    assert not missing, missing


def test_previously_missing_classes_are_defined():
    for cls in ("tp-input", "tp-modules-grid", "tp-example", "tp-exercise", "tp-textarea"):
        assert re.search(rf"\.{cls}\s*[{{,]", CSS), cls
