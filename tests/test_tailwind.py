"""No page uses the Tailwind play CDN. The four labs are built from the shared lab kit in
static/css/style.css (templates/_lab_kit.html), so they no longer load Tailwind at all."""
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


@pytest.mark.parametrize("name", LABS + ["nfa.html"])
def test_labs_use_the_shared_lab_kit_not_tailwind(name):
    html = (ROOT / "templates" / name).read_text(encoding="utf-8")
    assert "/static/css/tailwind.css" not in html and "cdn.tailwindcss.com" not in html
    assert '{% import "_lab_kit.html" as kit %}' in html and "/static/js/lab-kit.js" in html
