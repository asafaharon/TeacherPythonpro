"""The landing page (/): hero, the two tracks with progress, "continue where you stopped",
the read-only sample automaton, keyboard access, and the about page."""
import json
from pathlib import Path

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e

def tab_to(page, browser_name, target):
    """Move keyboard focus to the next link with Tab. Safari (WebKit) skips links on Tab by
    default (only buttons and fields are reached; on a Mac Option+Tab reaches links, which
    the Windows WebKit build has no equivalent of), so there the link is focused directly."""
    if browser_name == "webkit":
        target.focus()
    else:
        page.keyboard.press("Tab")


ROOT = Path(__file__).resolve().parents[2]
PY_INDEX = json.loads((ROOT / "static" / "content" / "index.json").read_text(encoding="utf-8"))
AUTOMATA_INDEX = json.loads((ROOT / "static" / "content" / "automata" / "index.json").read_text(encoding="utf-8"))


def test_landing_for_a_new_visitor(page, server, console_errors):
    page.goto(server + "/")
    expect(page.locator("h1")).to_have_text("לומדים מדעי המחשב בעברית, צעד אחר צעד")
    expect(page.get_by_role("link", name="▶ התחל ללמוד")).to_have_attribute("href", "/module/1")
    expect(page.locator(".tp-hero__actions a").nth(1)).to_have_attribute("href", "/automata")
    # no saved progress: no "continue" link, no progress bars
    expect(page.locator("#continue")).to_be_hidden()
    expect(page.locator(".tp-track-progress")).to_have_count(2)
    for bar in page.locator(".tp-track-progress").all():
        expect(bar).to_be_hidden()
    expect(page.locator("#track-python .tp-track-count")).to_have_text(f"{len(PY_INDEX)} מודולים")
    expect(page.locator("#track-automata .tp-track-count")).to_have_text(f"{len(AUTOMATA_INDEX)} יחידות לימוד · 3 מעבדות")
    for href in ("/modules", "/automata", "/automata/exercises", "/automaton", "/pda", "/tm"):
        expect(page.locator(f'.tp-tracks a[href="{href}"]').first).to_be_visible()
    expect(page.get_by_role("heading", name="איך זה עובד")).to_be_visible()
    expect(page.locator(".tp-step")).to_have_count(3)
    # a real automaton from the graph component, read-only
    graph = page.locator("#home-graph")
    expect(graph.locator("canvas").first).to_be_attached()
    page.wait_for_function("() => document.getElementById('home-graph').tpGraph")
    info = graph.evaluate("""el => ({counts: el.tpGraph.counts(), interactive: el.tpGraph.interactive,
        grab: el.tpGraph.cy.nodes().some(n => n.grabbable()), start: el.tpGraph.cy.$('node.start').map(n => n.id())})""")
    assert info == {"counts": {"states": 2, "transitions": 4}, "interactive": False, "grab": False, "start": ["q0"]}
    # the brand is the current page; "start learning" opens module 1
    expect(page.locator(".tp-brand")).to_have_attribute("aria-current", "page")
    page.get_by_role("link", name="▶ התחל ללמוד").click()
    expect(page).to_have_url(server + "/module/1")
    assert console_errors == []


def test_landing_with_saved_progress(page, server, console_errors):
    # open a Python module, then an automata unit and solve one exercise there
    page.goto(server + "/module/3")
    expect(page.locator("#module-title")).not_to_have_text("טוען מודול…")
    page.goto(server + "/automata/module/1")
    page.locator('.tp-tab[data-tab="exercises"]').click()
    editor = page.locator("#dfa-editor-a1-01")
    editor.locator(".dfa-states").fill("s, yes")
    editor.locator(".dfa-apply").click()
    editor.get_by_label("מצב מקבל: yes").check()
    editor.locator('select.dfa-target[data-from="s"][data-symbol="1"]').select_option("yes")
    editor.locator('select.dfa-target[data-from="yes"][data-symbol="0"]').select_option("yes")
    editor.locator('select.dfa-target[data-from="yes"][data-symbol="1"]').select_option("yes")
    editor.locator(".dfa-check").click()
    expect(editor.locator(".tp-dfa-result")).to_contain_text("✅")
    unit_bar = page.locator("#module-progress").get_by_role("progressbar").get_attribute("aria-valuenow")

    page.goto(server + "/")
    cont = page.locator("#continue-link")
    expect(cont).to_be_visible()
    expect(cont).to_have_attribute("href", "/automata/module/1")  # the last opened module
    expect(cont.locator(".tp-continue__title")).to_have_text(AUTOMATA_INDEX[0]["title"])
    py = page.locator("#track-python .tp-track-progress")
    expect(py).to_be_visible()
    expect(py).to_contain_text(f"נפתחו 1 מתוך {len(PY_INDEX)} מודולים")
    # module 3: theory opened = 25%, averaged over all Python modules
    expect(py.get_by_role("progressbar")).to_have_attribute("aria-valuenow", str(round(25 / len(PY_INDEX))))
    au = page.locator("#track-automata .tp-track-progress")
    expect(au).to_contain_text(f"נפתחו 1 מתוך {len(AUTOMATA_INDEX)} יחידות")
    # the same per-unit percent as the bar inside the unit, averaged over the units
    expect(au.get_by_role("progressbar")).to_have_attribute(
        "aria-valuenow", str(round(int(unit_bar) / len(AUTOMATA_INDEX))))
    cont.click()
    expect(page).to_have_url(server + "/automata/module/1")
    assert console_errors == []


def test_landing_keyboard_and_about(page, server, console_errors, browser_name):
    page.goto(server + "/")
    tab_to(page, browser_name, page.locator(".tp-skip"))
    expect(page.locator(".tp-skip")).to_be_focused()
    tab_to(page, browser_name, page.locator(".tp-brand"))
    expect(page.locator(".tp-brand")).to_be_focused()
    # the footer and the site nav lead to the about page
    page.get_by_role("navigation", name="ניווט באתר").get_by_role("link", name="אודות").click()
    expect(page).to_have_url(server + "/about")
    expect(page.locator("h1")).to_have_text("אודות TeacherPython")
    expect(page.get_by_role("navigation", name="פירורי לחם").locator('[aria-current="page"]')).to_have_text("אודות")
    expect(page.get_by_role("navigation", name="ניווט באתר").locator('[aria-current="page"]')).to_have_text("אודות")
    assert console_errors == []
