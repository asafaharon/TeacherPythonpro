"""
Cross-page checks: no console errors, RTL, a way back home, and an axe accessibility scan.
The axe scan writes a report to reports/a11y-report.md and fails only on rules that were
already fixed (regression guard); everything else is listed in PROJECT_OVERVIEW.md.
"""
from pathlib import Path

import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "reports" / "a11y-report.md"

# page -> (path, where its "back" link leads)
PAGES = {
    "home": ("/", None),
    "modules": ("/modules", "/"),
    "about": ("/about", "/"),
    "module": ("/module/1", "/"),
    "dfa": ("/automaton", "/"),
    "pda": ("/pda", "/"),
    "tm": ("/tm", "/"),
    "nfa": ("/nfa", "/"),
    "automata-home": ("/automata", "/"),
    "automata-exercises-page": ("/automata/exercises", "/automata"),
    "automata": ("/automata/module/1", "/automata"),
}

# rules fixed in this project; a new violation of these fails the suite
FIXED_RULES = {"label", "aria-allowed-attr", "color-contrast", "heading-order", "scrollable-region-focusable"}

_results = {}


@pytest.mark.parametrize("name", PAGES)
def test_page_basics(page, server, console_errors, name):
    path, back = PAGES[name]
    page.goto(server + path)
    page.wait_for_load_state("networkidle")
    assert page.locator("html").get_attribute("dir") == "rtl"
    assert page.locator("html").get_attribute("lang") == "he"
    if back:
        link = page.locator(f'a[href="{back}"]').first
        expect(link).to_be_visible()
        link.click()
        expect(page).to_have_url(server + back)
    assert console_errors == []


def wait_for_tailwind(page):
    """
    The lab pages use the Tailwind play CDN, which injects its CSS from a script after
    load. Scanning before that sees unstyled text (seen as flaky color-contrast on /pda).
    """
    if page.locator('script[src*="cdn.tailwindcss.com"]').count():
        page.wait_for_function(
            "() => [...document.querySelectorAll('style')].some(s => s.textContent.includes('--tw-'))")


def wait_for_animations(page):
    """Entrance animations (the labs fade in from opacity 0) must end before contrast is measured."""
    page.wait_for_function("() => document.getAnimations().every(a => a.playState !== 'running' || a.effect?.getTiming().iterations === Infinity)")


def _prepare(page, server, state):
    """Bring the page into a state where most of its UI is visible."""
    if state == "automata-exercises":
        page.locator('.tp-tab[data-tab="exercises"]').click()
        page.locator("#dfa-editor-a1-01 tbody tr").first.wait_for()
    elif state == "unit2-exercises":
        page.locator('.tp-tab[data-tab="exercises"]').click()
        page.locator("#dfa-editor-a2-10 tbody tr").first.wait_for()
        page.locator("#ex-a2-01 .show-hint").click()
    elif state in ("automata-examples", "unit2-examples"):
        page.locator('.tp-tab[data-tab="examples"]').click()
        page.locator(".tp-graph canvas").first.wait_for()
        page.locator(".tp-sim-word").first.fill("01")
        page.locator(".tp-sim-step").first.click()
    elif state == "unit2-quiz":
        page.locator('.tp-tab[data-tab="quiz"]').click()
        page.locator("#finish-quiz").click()
        page.locator("#explanation-0").wait_for()
    elif state == "automata-lab":
        page.locator('.tp-tab[data-tab="lab"]').click()
        page.locator(".tp-lab-link").first.wait_for()
    elif state == "home-progress":
        # with saved progress: the "continue" link and both track bars are shown
        page.goto(server + "/module/2")
        page.locator("#tab-content > *").first.wait_for()
        page.goto(server + "/automata/module/1")
        page.locator("#tab-content > *").first.wait_for()
        page.goto(server + "/")
        page.locator("#continue").wait_for()
        page.locator("#track-automata .tp-track-progress").wait_for()
    elif state == "track-home":
        page.locator(".tp-unit").first.wait_for()
    elif state == "track-exercises":
        page.locator(".tp-exercise").first.wait_for()
        page.locator(".open-editor").first.click()
        page.locator(".tp-dfa-editor table").first.wait_for()
        if page.locator(".show-hint").count():
            page.locator(".show-hint").first.click()
        page.locator(".show-solution").first.click()
    elif state.startswith("module-"):
        page.locator(f'.tp-tab[data-tab="{state.split("-", 1)[1]}"]').click()
        page.locator("#tab-content > *").first.wait_for()
    elif state == "dfa-result":
        page.locator("#description").fill("מסתיימות ב-1")
        page.locator("#aiButton").click()
        page.locator("#aiCheck").wait_for()
        page.locator("#dfa-word").fill("01")
        page.locator("#runner .lk-check").click()
        page.locator("#runner tbody tr").first.wait_for()
    elif state == "pda-result":
        page.locator("#description").fill("aⁿbⁿ")
        page.locator("#aiButton").click()
        page.locator("#aiCheck").wait_for()
        page.locator("#pda-word").fill("ab")
        page.locator("#runner .lk-check").click()
        page.locator("#stackView .stack-badge").first.wait_for()
        page.locator("#runTreeBtn").click()
        page.locator("#treeGraph canvas").first.wait_for(state="attached")
    elif state == "tm-example":
        page.locator("#tab-presets").click()
        page.locator('#presetSelect option[value="anbn"]').wait_for(state="attached")
        page.locator("#presetSelect").select_option("anbn")
        page.locator("#loadPreset").click()
        page.wait_for_function("() => document.getElementById('diagram')?.tpGraph", timeout=30_000)
        page.locator("#tm-word").fill("ab")
        page.locator("#runner .lk-next").click()
        page.locator("#runner .lk-next").click()
        page.locator("#tapeRow .is-head").wait_for()
        page.locator("#tab-manual").click()
    elif state == "nfa":
        page.wait_for_function("() => document.getElementById('diagram')?.tpGraph", timeout=30_000)
    elif state == "nfa-run":
        page.wait_for_function("() => document.getElementById('diagram')?.tpGraph", timeout=30_000)
        page.locator("#runner .lk-next").click()
        page.locator("#runner .lk-next").click()
        page.locator("#runner tbody tr[aria-current=step]").wait_for()
        page.locator("#description").fill("מסתיימות ב-01")
        page.locator("#aiButton").click()
        page.locator("#aiCheck").wait_for()
    elif state == "nfa-subset":
        page.wait_for_function("() => document.getElementById('diagram')?.tpGraph", timeout=30_000)
        page.locator("#subsetAll").click()
        page.wait_for_function("() => document.getElementById('dfaGraph')?.tpGraph", timeout=30_000)
        page.locator("#description").fill("e2e-invalid-nfa")
        page.locator("#aiButton").click()
        page.locator("#aiStatus.is-error").wait_for()
        page.locator("#tab-manual").click()
    elif state == "unit2-quiz2":
        page.locator('.tp-tab[data-tab="quiz"]').click()
        page.locator('.quiz-selector[data-quiz-index="1"]').click()
        page.locator("#finish-quiz").click()
        page.locator("#explanation-0").wait_for()
    elif state == "unit2-lab":
        page.locator('.tp-tab[data-tab="lab"]').click()
        page.locator('.tp-lab-link[href^="/nfa"]').first.wait_for()


SCANS = {
    "home": "/", "home-progress": "/", "catalog": "/modules", "about": "/about", "module": "/module/1", "module-examples": "/module/1", "module-exercises": "/module/1",
    "module-quiz": "/module/1", "module-ai": "/module/1", "dfa": "/automaton", "dfa-result": "/automaton",
    "pda": "/pda", "pda-result": "/pda", "tm": "/tm", "tm-example": "/tm",
    "automata": "/automata/module/1", "automata-exercises": "/automata/module/1", "automata-lab": "/automata/module/1",
    "track-home": "/automata", "track-exercises": "/automata/exercises",
    "unit2-exercises": "/automata/module/2", "unit2-quiz": "/automata/module/2",
    "automata-examples": "/automata/module/1", "unit2-examples": "/automata/module/2",
    "nfa": "/nfa", "nfa-run": "/nfa", "nfa-subset": "/nfa", "unit2-quiz2": "/automata/module/2",
    "unit2-lab": "/automata/module/2",
}


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("name", SCANS)
def test_accessibility_scan(page, server, name, scheme):
    # the site follows the system color scheme (static/css/style.css); both must pass
    page.emulate_media(color_scheme=scheme)
    page.goto(server + SCANS[name])
    page.wait_for_load_state("networkidle")
    if name.startswith(("module", "automata", "unit")):
        page.locator("#tab-content > *").first.wait_for()
    _prepare(page, server, name)
    wait_for_tailwind(page)
    wait_for_animations(page)
    violations = Axe().run(page).response["violations"]
    _results[(name, scheme)] = violations
    _write_report()
    regressions = [v["id"] for v in violations if v["id"] in FIXED_RULES]
    assert not regressions, regressions


def _write_report():
    lines = ["# Accessibility report (axe-core)", "",
             "Generated by tests/e2e/test_all_pages.py. One section per page.", ""]
    for (name, scheme), violations in _results.items():
        lines.append(f"## {name}, {scheme} (`{SCANS[name]}`): {len(violations)} rule(s) violated")
        lines.append("")
        for v in violations:
            lines.append(f"- **{v['id']}** ({v['impact']}): {v['help']} — {len(v['nodes'])} element(s)")
            for node in v["nodes"][:5]:
                lines.append(f"  - `{', '.join(node['target'])}`")
        lines.append("")
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(lines), encoding="utf-8")


@pytest.mark.parametrize("width", [375, 768])
@pytest.mark.parametrize("name", PAGES)
def test_no_horizontal_overflow_on_phone_and_tablet(page, server, name, width):
    # nothing wider than the screen (the site nav scrolls inside itself)
    page.set_viewport_size({"width": width, "height": 800})
    page.goto(server + PAGES[name][0])
    page.wait_for_load_state("networkidle")
    wait_for_tailwind(page)
    assert page.evaluate("document.documentElement.scrollWidth") <= width
