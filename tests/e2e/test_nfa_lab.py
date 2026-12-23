"""
NFA lab (/nfa) in the browser, the NFA-specific parts: the opening example, the table editor
and alphabet, active state SETS with ε-closure, the subset construction and its DFA graph,
AI failures, the server without an API key, and the links and quiz 2 of unit A2.
The contract shared with the other labs (structure, empty word, invalid symbol, stale results,
manual stepping, export) is tested in tests/e2e/test_labs.py. No test reaches OpenAI.
"""
import pytest
from playwright.sync_api import expect

from services.ai_errors import MODEL_UNAVAILABLE, SERVICE_UNAVAILABLE
from tests.e2e.conftest import start_server, stop_server

pytestmark = pytest.mark.e2e


@pytest.fixture(scope="module")
def server(browser_name):
    """A server per browser: the AI route's rate limit (10 per 5 minutes) is not shared by the three engines."""
    proc, url = start_server()
    yield url
    stop_server(proc)


def wait_for_graph(page, box="diagram"):
    """Cytoscape comes from unpkg (like on the other graph pages); under a full three-browser run it
    can be slow in WebKit, so the wait is longer than the default and a failure says what was missing."""
    try:
        page.wait_for_function(f"() => document.getElementById('{box}')?.tpGraph", timeout=30_000)
    except Exception:
        state = page.evaluate("() => ({cytoscape: typeof cytoscape, lab: typeof NfaLab, ready: document.readyState})")
        raise AssertionError(f"graph #{box} was not drawn: {state}")


def open_lab(page, server, query=""):
    page.goto(server + "/nfa" + query)
    wait_for_graph(page)


def graph(page, box="diagram"):
    return page.evaluate(f"() => document.getElementById('{box}').tpGraph.counts()")


def highlighted(page):
    return page.evaluate("() => document.getElementById('diagram').tpGraph.highlighted()")


def editor_states(page):
    return page.locator("#nfaEditor .dfa-states").input_value()


def current(page):
    return page.locator("#runner .lk-current")


# ---------------- page, presets, editor ----------------

def test_page_loads_the_first_preset_rtl_and_light(page, server, console_errors):
    page.emulate_media(color_scheme="dark")  # the labs stay light even on a dark system
    open_lab(page, server)
    html = page.locator("html")
    assert html.get_attribute("dir") == "rtl" and html.get_attribute("lang") == "he"
    assert html.get_attribute("data-theme") == "light"
    assert page.evaluate("getComputedStyle(document.querySelector('.tp-lab-card')).backgroundColor") == "rgb(255, 255, 255)"
    expect(page.locator("#presetSelect option")).to_have_count(5)
    assert editor_states(page) == "p, q, r"
    assert graph(page) == {"states": 3, "transitions": 4}
    expect(page.locator("#diagramCaption")).to_contain_text("NFA עם 3 מצבים ו-4 מעברים")
    expect(page.locator("#nfaEditor thead th")).to_have_text(["מצב", "התחלה", "מקבל", "עם 0", "עם 1", "עם ε"])
    # tables read left-to-right inside the RTL page, their Hebrew captions right-to-left
    assert page.evaluate("getComputedStyle(document.querySelector('.lk-trace')).direction") == "ltr"
    assert page.evaluate("getComputedStyle(document.querySelector('.lk-trace caption')).direction") == "rtl"
    expect(page.locator(".tp-lab-switch a[aria-current=page]")).to_have_attribute("href", "/nfa")
    expect(page.locator("#nfa-word")).to_have_value("1101")  # the opening example comes with a word to try
    assert console_errors == []


def test_loading_a_preset_and_editing_the_table_redraws(page, server, console_errors):
    open_lab(page, server)
    page.locator("#tab-presets").click()
    page.locator("#presetSelect").select_option("eps-union")
    page.locator("#loadPreset").click()
    assert editor_states(page) == "s, a0, a1, b0, b1"
    expect(page.locator('#nfaEditor input[data-from="s"][data-symbol="ε"]')).to_have_value("a0 b0")
    assert graph(page)["states"] == 5
    page.locator("#tab-manual").click()
    page.locator('#nfaEditor input[data-from="a1"][data-symbol="1"]').fill("b0")
    page.wait_for_function("() => document.getElementById('diagram').tpGraph.counts().transitions === 9")
    assert console_errors == []


def test_changing_the_alphabet(page, server, console_errors):
    open_lab(page, server)
    page.locator("#tab-manual").click()
    page.locator("#alphabetInput").fill("a, b, c")
    page.locator("#applyAlphabet").click()
    expect(page.locator("#nfaEditor thead th")).to_have_text(["מצב", "התחלה", "מקבל", "עם a", "עם b", "עם c", "עם ε"])
    assert editor_states(page) == "p, q, r"  # the states are kept
    page.locator("#alphabetInput").fill("ε")
    page.locator("#applyAlphabet").click()
    expect(page.locator("#automatonError")).to_have_text("ε היא המילה הריקה ולא תו באלפבית.")
    assert console_errors == []


# ---------------- active state sets ----------------

def test_active_state_sets_are_highlighted_and_written(page, server, console_errors):
    open_lab(page, server)  # ends with 01, word 1101
    nxt = page.locator("#runner .lk-next")
    nxt.click()
    expect(current(page)).to_have_text("צעד 0 מתוך 4. מצבים פעילים: {p}")
    assert highlighted(page) == {"states": ["p"], "edges": []}
    for _ in range(3):
        nxt.click()
    expect(current(page)).to_contain_text("{p, q}")
    assert highlighted(page) == {"states": ["p", "q"], "edges": ["p_p_0", "p_q_0"]}
    nxt.click()
    expect(current(page)).to_contain_text("{p, r}")
    expect(page.locator("#runner .lk-verdict")).to_have_text("✔ המילה 1101 מתקבלת.")
    assert highlighted(page)["states"] == ["p", "r"]
    row = page.locator("#runner tbody tr").last
    expect(row.locator("td")).to_have_text(["4 ◀", "1", "{p, q}", "1: {p, r}", "{p, r}"])
    assert console_errors == []


def test_epsilon_closure_and_a_run_that_dies(page, server, console_errors):
    open_lab(page, server, "?preset=a-star-b-star")
    expect(page.locator("#presetInfo")).to_contain_text("נטענה הדוגמה")
    page.locator("#nfa-word").fill("ab")
    page.locator("#runner .lk-next").click()
    expect(current(page)).to_contain_text("{x, y}")  # E(x) before reading
    page.locator("#runner .lk-next").click()
    expect(page.locator("#runner .lk-status")).to_contain_text("ואחרי סגור ε: {x, y}")
    page.locator("#nfa-word").fill("ba")
    page.locator("#runner .lk-end").click()
    expect(current(page)).to_contain_text("∅")
    expect(page.locator("#runner .lk-verdict")).to_contain_text("כל הריצות נתקעו")
    assert highlighted(page)["states"] == []
    assert console_errors == []


def test_an_invalid_table_shows_a_hebrew_error(page, server):
    open_lab(page, server)
    page.locator("#tab-manual").click()
    page.locator('#nfaEditor input[data-from="q"][data-symbol="1"]').fill("zz")
    page.locator("#runner .lk-check").click()
    expect(page.locator("#runner .lk-verdict")).to_have_text("⚠️ מעבר למצב שלא הוגדר: zz")
    page.locator("#subsetAll").click()
    expect(page.locator("#subsetStatus")).to_have_text("⚠️ מעבר למצב שלא הוגדר: zz")


# ---------------- the subset construction ----------------

def test_subset_construction_row_by_row_then_the_dfa_graph(page, server, console_errors):
    open_lab(page, server)
    page.locator("#subsetNext").click()
    rows = page.locator("#subsetTable tbody tr")
    expect(rows).to_have_count(1)
    expect(rows.first.locator("th, td")).to_have_text(["→ {p}", "{p, q}", "{p}"])
    expect(page.locator("#subsetStatus")).to_contain_text("שורה 1 מתוך 3")
    expect(page.locator("#dfaFigure")).to_be_hidden()
    page.locator("#subsetNext").click()
    page.locator("#subsetNext").click()
    expect(rows).to_have_count(3)
    expect(rows.nth(2).locator("th")).to_have_text("* {p, r}")
    expect(page.locator("#subsetStatus")).to_contain_text("2³ = 8")
    expect(page.locator("#dfaFigure")).to_be_visible()
    wait_for_graph(page, "dfaGraph")
    assert graph(page, "dfaGraph") == {"states": 3, "transitions": 6}
    # editing the NFA makes the old table stale
    page.locator("#tab-manual").click()
    page.locator('#nfaEditor input[data-from="q"][data-symbol="0"]').fill("r")
    expect(rows).to_have_count(0)
    expect(page.locator("#dfaFigure")).to_be_hidden()
    assert console_errors == []


def test_subset_construction_with_epsilon_has_the_empty_set(page, server, console_errors):
    open_lab(page, server, "?preset=a-star-b-star")
    page.locator("#subsetAll").click()
    expect(page.locator("#subsetTable tbody th")).to_have_text(["→ * {x, y}", "* {y}", "∅"])
    assert console_errors == []


# ---------------- AI (fake model) ----------------

def test_ai_generates_an_nfa_into_the_editor(page, server, console_errors):
    open_lab(page, server)
    page.locator("#description").fill("מילים מעל {0,1} שמסתיימות ב-01")
    page.locator("#aiButton").click()
    expect(page.locator("#aiStatus")).to_have_text("✔ נוצר NFA ונטען לעורך.")
    expect(page.locator("#machineInfoText")).to_contain_text("מנחשים")  # the explanation, under the diagram like the DFA lab
    assert editor_states(page) == "s, p, q, r"
    expect(page.locator('#nfaEditor input[data-from="s"][data-symbol="ε"]')).to_have_value("p")
    assert graph(page) == {"states": 4, "transitions": 5}
    expect(page.locator("#nfa-word")).to_have_value("")  # a new machine never inherits the old word
    page.locator("#nfa-word").fill("1101")
    page.locator("#runner .lk-check").click()
    expect(page.locator("#runner .lk-verdict")).to_have_text("✔ המילה 1101 מתקבלת.")
    assert console_errors == []


@pytest.mark.parametrize("description, message", [
    ("e2e-invalid-nfa", "⚠️ ה-AI החזיר אוטומט לא תקין: מעבר למצב שלא הוגדר: nowhere."),
    ("e2e-not-json", "⚠️ ה-AI החזיר תשובה שאינה בפורמט הנכון."),
    ("a^n b^n", "⚠️ לפי ה-AI השפה אינה רגולרית"),
    ("e2e-model-missing", "⚠️ " + MODEL_UNAVAILABLE),
])
def test_ai_failures_are_hebrew_and_the_lab_keeps_working(page, server, description, message):
    open_lab(page, server)
    page.locator("#description").fill(description)
    page.locator("#aiButton").click()
    expect(page.locator("#aiStatus")).to_contain_text(message)
    assert editor_states(page) == "p, q, r"  # the editor keeps the automaton it had
    page.locator("#subsetAll").click()
    expect(page.locator("#subsetTable tbody tr")).to_have_count(3)


def test_ai_nfa_with_an_orphan_state_needs_checking(page, server, console_errors):
    open_lab(page, server)
    page.locator("#runner .lk-check").click()
    expect(page.locator("#runner .lk-verdict")).to_contain_text("מתקבלת")
    page.locator("#description").fill("האות השלישית מהסוף היא a e2e-nfa-orphan")
    page.locator("#aiButton").click()
    expect(page.locator("#aiStatus")).to_have_text("⚠️ נוצר NFA, אבל הוא דורש בדיקה.")
    expect(page.locator("#aiCheck li")).to_have_text(["אי אפשר להגיע ממצב ההתחלה למצבים: orphan."])
    expect(page.locator("#nfa-word")).to_have_value("")
    expect(page.locator("#runner .lk-verdict")).to_have_text("")
    expect(page.locator("#runner tbody tr")).to_have_count(0)
    page.locator("#tab-presets").click()
    page.locator("#loadPreset").click()
    expect(page.locator("#aiCheck")).to_be_hidden()
    assert console_errors == []


def test_empty_description_is_not_sent(page, server):
    open_lab(page, server)
    sent = []
    page.on("request", lambda r: sent.append(r.url) if "/nfa/generate" in r.url else None)
    page.locator("#aiButton").click()
    expect(page.locator("#aiStatus")).to_have_text("כתבו קודם תיאור של שפה.")
    assert sent == []


def test_description_from_the_url_is_filled_but_not_sent(page, server):
    page.goto(server + "/nfa?description=" + "מסתיימות%20ב-01")
    expect(page.locator("#description")).to_have_value("מסתיימות ב-01")
    expect(page.locator("#aiStatus")).to_have_text("")


@pytest.fixture(scope="module")
def server_without_key():
    proc, url = start_server({"E2E_FAKE_OPENAI": "0", "OPENAI_API_KEY": ""})
    yield url
    stop_server(proc)


def test_without_an_api_key_only_the_ai_part_is_unavailable(page, server_without_key):
    open_lab(page, server_without_key)
    page.locator("#description").fill("מסתיימות ב-01")
    page.locator("#aiButton").click()
    expect(page.locator("#aiStatus")).to_have_text("⚠️ " + SERVICE_UNAVAILABLE)
    page.locator("#runner .lk-check").click()
    expect(page.locator("#runner .lk-verdict")).to_have_text("✔ המילה 1101 מתקבלת.")
    page.locator("#subsetAll").click()
    expect(page.locator("#dfaFigure")).to_be_visible()


# ---------------- unit A2: links and quiz 2 ----------------

def test_unit2_lab_links_open_the_nfa_lab_with_a_preset(page, server, console_errors):
    page.goto(server + "/automata/module/2")
    page.locator('.tp-tab[data-tab="lab"]').click()
    links = page.locator('.tp-lab-link[href^="/nfa"]')
    expect(links).to_have_count(3)
    expect(links.nth(1)).to_have_attribute("href", "/nfa?preset=eps-union")
    links.nth(1).click()
    expect(page).to_have_url(server + "/nfa?preset=eps-union")
    wait_for_graph(page)
    expect(page.locator("#presetSelect")).to_have_value("eps-union")
    assert editor_states(page) == "s, a0, a1, b0, b1"
    assert console_errors == []


def test_unit2_quiz2_all_correct_with_explanations(page, server, console_errors):
    page.goto(server + "/automata/module/2")
    page.locator('.tp-tab[data-tab="quiz"]').click()
    page.locator('.quiz-selector[data-quiz-index="1"]').click()
    expect(page.locator("#quiz-container h2")).to_have_text("שאלון 2 – ריצה, סגור ε ובניית תת-הקבוצות")
    expect(page.locator(".tp-question")).to_have_count(10)
    for i, answer in enumerate([1, 2, 0, 2, 2, 1, 0, 1, 3, 2]):
        page.locator(f'input[name="q{i}"][value="{answer}"]').check()
    page.locator("#finish-quiz").click()
    expect(page.locator("#quiz-result")).to_have_text("ענית נכון על 10 מתוך 10 שאלות.")
    expect(page.locator(".tp-explanation:visible")).to_have_count(10)
    assert console_errors == []


# ---------------- queue 2: a readable diagram, clear ε moves, the subset construction next to its source ----------------

def test_parallel_arrows_are_one_arrow_and_epsilon_is_dashed(page, server, console_errors):
    open_lab(page, server, "?preset=eps-union")
    info = page.evaluate("""() => { const g = document.getElementById('diagram').tpGraph, cy = g.cy;
        const eps = cy.edges('.epsilon');
        return {counts: g.counts(), arrows: g.arrows(), eps: eps.length, dashed: eps.first().style('line-style'),
                loop: cy.$id('a0_a0_0|a0_a0_1').data('label'), height: document.getElementById('diagram').clientHeight}; }""")
    assert info["counts"] == {"states": 5, "transitions": 9}  # every transition is still counted
    assert info["arrows"] == 6 and info["loop"] == "0, 1"      # but parallel arrows are drawn once
    assert info["eps"] == 2 and info["dashed"] == "dashed"
    assert info["height"] < 340                                  # no tall empty box
    expect(page.locator(".tp-graph-legend li", has_text="מעבר ε")).to_have_count(1)
    assert console_errors == []


def test_a_merged_arrow_lights_up_for_each_of_its_symbols(page, server, console_errors):
    open_lab(page, server)  # ends with 01: p has one self-loop "0, 1"
    page.locator("#nfa-word").fill("0")
    page.locator("#runner .lk-end").click()
    lit = page.evaluate("() => document.getElementById('diagram').tpGraph.cy.edges('.highlight').map(e => e.id()).sort()")
    assert lit == ["p_p_0|p_p_1", "p_q_0"]
    assert highlighted(page)["edges"] == ["p_p_0", "p_q_0"]
    assert console_errors == []


def test_the_dfa_is_shown_next_to_the_nfa_it_came_from(page, server, console_errors):
    open_lab(page, server, "?preset=eps-union")
    page.locator("#subsetAll").click()
    expect(page.locator("#subsetNfaFigure")).to_be_visible()
    expect(page.locator("#dfaFigure")).to_be_visible()
    wait_for_graph(page, "subsetNfaGraph")
    wait_for_graph(page, "dfaGraph")
    page.locator('#subsetTable tbody tr[data-subset="{a0, a1, b1}"] .lk-subset-pick').click()
    assert page.evaluate("() => document.getElementById('subsetNfaGraph').tpGraph.highlighted().states") == ["a0", "a1", "b1"]
    assert page.evaluate("() => document.getElementById('dfaGraph').tpGraph.highlighted().states") == ["{a0, a1, b1}"]
    expect(page.locator("#subsetStatus")).to_contain_text("הקבוצה {a0, a1, b1} מסומנת")
    # set names fit their nodes
    width = page.evaluate("() => document.getElementById('dfaGraph').tpGraph.cy.$id('{a0, a1, b1}').width()")
    assert width > 100
    # the source graph sits in its own half of the row, not cut off
    box = page.evaluate("""() => { const g = document.getElementById('subsetNfaGraph').tpGraph.cy, bb = g.elements().renderedBoundingBox();
        return [bb.x1 >= -1, bb.x2 <= g.width() + 1]; }""")
    assert box == [True, True]
    assert console_errors == []


def test_the_empty_set_row_in_the_comparison(page, server, console_errors):
    open_lab(page, server, "?preset=a-star-b-star")
    page.locator("#subsetAll").click()
    wait_for_graph(page, "dfaGraph")
    page.locator('#subsetTable tbody tr[data-subset="∅"] .lk-subset-pick').click()
    assert page.evaluate("() => document.getElementById('subsetNfaGraph').tpGraph.highlighted().states") == []
    expect(page.locator("#subsetStatus")).to_contain_text("אין אף מצב (הקבוצה הריקה)")
    assert console_errors == []
