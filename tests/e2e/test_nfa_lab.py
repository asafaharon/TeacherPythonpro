"""
NFA lab (/nfa) in the browser: presets, editor, step-by-step run (graph highlight + text),
subset construction and the DFA graph, AI generation (fake model only), RTL, light only,
and the links and quiz 2 of unit A2. No test here reaches OpenAI: the server runs with
E2E_FAKE_OPENAI=1, and the "no key" test uses a server with no key at all.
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


def wait_for_graph(page, box="nfaGraph"):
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


def graph(page, box="nfaGraph"):
    return page.evaluate(f"() => document.getElementById('{box}').tpGraph.counts()")


def highlighted(page):
    return page.evaluate("() => document.getElementById('nfaGraph').tpGraph.highlighted()")


def editor_states(page):
    return page.locator("#nfaEditor .dfa-states").input_value()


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
    expect(page.locator("#nfaGraphCaption")).to_contain_text("NFA עם 3 מצבים ו-4 מעברים")
    # headers of the editor: the alphabet and an ε column
    expect(page.locator("#nfaEditor thead th")).to_have_text(["מצב", "התחלה", "מקבל", "עם 0", "עם 1", "עם ε"])
    # tables read left-to-right inside the RTL page, their Hebrew captions right-to-left
    assert page.evaluate("getComputedStyle(document.querySelector('.tp-nfa-steps')).direction") == "ltr"
    assert page.evaluate("getComputedStyle(document.querySelector('.tp-nfa-steps caption')).direction") == "rtl"
    expect(page.locator(".tp-lab-switch a[aria-current=page]")).to_have_attribute("href", "/nfa")
    assert console_errors == []


def test_loading_a_preset_and_editing_the_table_redraws(page, server, console_errors):
    open_lab(page, server)
    page.locator("#presetSelect").select_option("eps-union")
    page.locator("#loadPreset").click()
    assert editor_states(page) == "s, a0, a1, b0, b1"
    expect(page.locator('#nfaEditor input[data-from="s"][data-symbol="ε"]')).to_have_value("a0 b0")
    assert graph(page)["states"] == 5
    page.locator('#nfaEditor input[data-from="a1"][data-symbol="1"]').fill("b0")
    page.wait_for_function("() => document.getElementById('nfaGraph').tpGraph.counts().transitions === 9")
    assert console_errors == []


def test_changing_the_alphabet(page, server, console_errors):
    open_lab(page, server)
    page.locator("#alphabetInput").fill("a, b, c")
    page.locator("#applyAlphabet").click()
    expect(page.locator("#nfaEditor thead th")).to_have_text(["מצב", "התחלה", "מקבל", "עם a", "עם b", "עם c", "עם ε"])
    assert editor_states(page) == "p, q, r"  # the states are kept
    page.locator("#alphabetInput").fill("ε")
    page.locator("#applyAlphabet").click()
    expect(page.locator("#automatonError")).to_have_text("ε היא המילה הריקה ולא תו באלפבית.")
    assert console_errors == []


# ---------------- the run ----------------

def test_step_by_step_run_highlights_and_writes_the_active_states(page, server, console_errors):
    open_lab(page, server)  # ends with 01
    page.locator("#wordInput").fill("1101")
    step = page.locator("#stepBtn")
    step.click()
    expect(page.locator("#activeStates")).to_have_text("מצבים פעילים: {p}")
    expect(page.locator("#runStatus")).to_contain_text("התחלה")
    assert highlighted(page) == {"states": ["p"], "edges": []}
    for _ in range(3):
        step.click()
    expect(page.locator("#activeStates")).to_have_text("מצבים פעילים: {p, q}")
    assert highlighted(page) == {"states": ["p", "q"], "edges": ["p_p_0", "p_q_0"]}
    step.click()
    expect(page.locator("#activeStates")).to_have_text("מצבים פעילים: {p, r}")
    expect(page.locator("#runStatus")).to_contain_text("המילה מתקבלת ✔")
    assert highlighted(page)["states"] == ["p", "r"]
    # the steps table carries the same information, with the current row marked in text
    rows = page.locator("#stepsBody tr")
    expect(rows).to_have_count(5)
    expect(rows.nth(4)).to_have_attribute("aria-current", "step")
    expect(rows.nth(4).locator("td")).to_have_text(["4 ◀", "1", "{p, r}", "{p, r}"])
    step.click()  # past the end: stays at the end
    expect(rows).to_have_count(5)
    page.locator("#resetBtn").click()
    expect(page.locator("#activeStates")).to_have_text("מצבים פעילים: {p}")
    assert console_errors == []


def test_run_with_epsilon_moves_and_a_stuck_run(page, server, console_errors):
    open_lab(page, server, "?preset=a-star-b-star")
    expect(page.locator("#runStatus")).to_contain_text("נטענה הדוגמה")
    page.locator("#wordInput").fill("ab")
    page.locator("#stepBtn").click()
    expect(page.locator("#activeStates")).to_have_text("מצבים פעילים: {x, y}")  # E(x) before reading
    page.locator("#stepBtn").click()
    expect(page.locator("#runStatus")).to_contain_text("ואחרי סגור ε: {x, y}")
    page.locator("#wordInput").fill("ba")
    page.locator("#runBtn").click()
    expect(page.locator("#activeStates")).to_have_text("מצבים פעילים: ∅")
    expect(page.locator("#runStatus")).to_contain_text("כל הריצות נתקעו")
    assert highlighted(page)["states"] == []
    assert console_errors == []


def test_invalid_word_and_invalid_table_show_hebrew_errors(page, server):
    open_lab(page, server)
    page.locator("#wordInput").fill("012")
    page.locator("#stepBtn").click()
    expect(page.locator("#runStatus")).to_have_text("⚠️ התו 2 לא שייך לאלפבית {0,1}.")
    page.locator("#wordInput").fill("01")
    page.locator('#nfaEditor input[data-from="q"][data-symbol="1"]').fill("zz")
    page.locator("#stepBtn").click()
    expect(page.locator("#runStatus")).to_have_text("⚠️ מעבר למצב שלא הוגדר: zz")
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
    expect(page.locator("#aiStatus")).to_contain_text("✔ נוצר NFA ונטען לעורך")
    assert editor_states(page) == "s, p, q, r"
    expect(page.locator('#nfaEditor input[data-from="s"][data-symbol="ε"]')).to_have_value("p")
    assert graph(page) == {"states": 4, "transitions": 5}
    page.locator("#wordInput").fill("1101")
    page.locator("#runBtn").click()
    expect(page.locator("#runStatus")).to_contain_text("המילה מתקבלת ✔")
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
    page.locator("#runBtn").click()
    expect(page.locator("#runStatus")).to_contain_text("המילה מתקבלת ✔")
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
