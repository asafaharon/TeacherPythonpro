"""The lab pages use a locally built Tailwind file (tools/tailwind), not the play CDN."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "static" / "css" / "tailwind.css").read_text(encoding="utf-8")
LABS = ["automaton.html", "pda.html", "tm.html"]
# our own classes and Tailwind-free helpers defined in the labs' inline <style>
NOT_TAILWIND = re.compile(r"^(tp-|fade-in$|highlight$|mono$|cell$|cell-head$|stack-|edge|tape|hidden-|is-"
                          r"|active$|tab-btn$|tab-content$|transition-row)")


def css_escape(cls):
    """Class name as Tailwind writes it in a selector: "md:p-10" -> "md\\:p-10", "," -> "\\2c "."""
    return re.sub(r"([:/.\[\]%#()!,])", lambda m: "\\2c " if m.group(1) == "," else "\\" + m.group(1), cls)


def test_no_template_uses_the_play_cdn():
    for path in (ROOT / "templates").glob("*.html"):
        assert "cdn.tailwindcss.com" not in path.read_text(encoding="utf-8"), path.name


@pytest.mark.parametrize("name", LABS)
def test_lab_links_the_built_file_last_in_head(name):
    html = (ROOT / "templates" / name).read_text(encoding="utf-8")
    head = html[:html.index("</head>")]
    link = '<link rel="stylesheet" href="/static/css/tailwind.css" />'
    assert link in head
    # after style.css and the inline styles, as the play CDN injected it
    assert head.rindex(link) > head.index("/static/css/style.css") and head.rindex(link) > head.rindex("</style>")


@pytest.mark.parametrize("name", LABS + ["_lab_nav.html"])
def test_every_tailwind_class_in_the_labs_is_built(name):
    html = (ROOT / "templates" / name).read_text(encoding="utf-8")
    classes = set()
    for attr in re.findall(r'class(?:Name)?\s*=\s*["\']([^"\'{}$]+)["\']', html):
        classes |= set(attr.split())
    for attr in re.findall(r"classList\.(?:add|remove|toggle)\(([^)]*)\)", html):
        classes |= set(re.findall(r"['\"]([^'\"]+)['\"]", attr))
    # a class is "built" when its selector is in the file (".md\:p-10", ".hover\:bg-x:hover", ...)
    selector = re.compile(r"\.(%s)(?=[^a-zA-Z0-9_\\-])")
    missing = sorted(c for c in classes
                     if not NOT_TAILWIND.match(c) and not re.search(selector.pattern % re.escape(css_escape(c)), CSS))
    assert classes and not missing, missing
