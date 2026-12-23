"""
The four automata labs (DFA /automaton, NFA /nfa, PDA /pda, TM /tm) against the deterministic
fake model. Most tests run on all four labs: they share one UX contract (templates/_lab_kit.html,
static/js/lab-kit.js) – the same page structure and button names, the empty word (empty field
and the ε button), a Hebrew message for a symbol outside the alphabet, results cleared after a
change, a final highlight that matches the real final state, manual stepping only, AI results
with the same reliability notice, and one PNG + one JSON export. Lab-specific parts follow.
"""
import json
from dataclasses import dataclass

import pytest
from playwright.sync_api import expect

from services.tm_language_library import _LANGUAGES
from tests.e2e.conftest import start_server, stop_server

pytestmark = pytest.mark.e2e


@pytest.fixture(scope="module")
def server(browser_name):
    """One server per browser: the AI routes' rate limits are not shared by the three engines."""
    proc, url = start_server()
    yield url
    stop_server(proc)


@dataclass
class Lab:
    id: str
    path: str
    preset: str          # a ready-made machine
    accept: str          # a word it accepts
    reject: str          # a word it rejects
    bad: str             # a symbol outside its alphabet
    alphabet: str
    empty_accepted: bool  # the verdict for ε
    ai: str              # a description the fake model answers
    other_preset: str


LABS = [
    Lab("dfa", "/automaton", "ends-with-1", "1011", "110", "2", "{0,1}", False, "מילים מעל {0,1} שמסתיימות ב-1", "even-zeros"),
    Lab("nfa", "/nfa", "ends-01", "1101", "10", "2", "{0,1}", False, "מילים שמסתיימות ב-01", "contains-101"),
    Lab("pda", "/pda", "anbn", "aabb", "aab", "c", "{a,b}", True, "aⁿbⁿ", "wwr"),
    Lab("tm", "/tm", "anbncn", "abc", "aabc", "x", "{a,b,c}", False, "a^n b^n c^n", "astar"),
]
IDS = [lab.id for lab in LABS]


def word(page, lab):
    return page.locator(f"#{lab.id}-word")


def verdict(page):
    return page.locator(".lk-verdict").first


def open_lab(page, server, lab):
    page.goto(server + lab.path)
    page.wait_for_load_state("networkidle")


def load_preset(page, lab, preset=None):
    page.locator("#tab-presets").click()
    page.locator(f'#presetSelect option[value="{preset or lab.preset}"]').wait_for(state="attached")
    page.locator("#presetSelect").select_option(preset or lab.preset)
    page.locator("#loadPreset").click()
    page.wait_for_function("() => document.getElementById('diagram')?.tpGraph", timeout=30_000)
    expect(page.locator("#runner .lk-check")).to_be_enabled()


def check(page, lab, text):
    word(page, lab).fill(text)
    page.locator("#runner .lk-check").click()


def highlighted(page):
    return page.evaluate("() => document.getElementById('diagram').tpGraph.highlighted().states")


# ---------------- one page structure ----------------

@pytest.mark.parametrize("lab", LABS, ids=IDS)
def test_same_structure_and_hebrew_names_in_every_lab(page, server, console_errors, lab):
    open_lab(page, server, lab)
    assert page.locator("html").get_attribute("dir") == "rtl"
    titles = page.locator("main h2.tp-section-title").all_inner_texts()
    assert titles[0].startswith("1. יצירת") and titles[1] == "2. הדיאגרמה" and titles[2] == "3. בדיקת מילה וסימולציה"
    expect(page.locator(".lk-tabs [role=tab]")).to_have_text(["🪄 תיאור בעברית (AI)", "📚 דוגמאות מוכנות", "✏️ עריכה ידנית"])
    expect(page.locator("#runner button")).to_have_text(["בדיקה", "ε", "⏮ איפוס", "◀ קודם", "▶ הבא", "⏭ עד הסוף"])
    expect(page.locator("#exportBar button")).to_have_text(["📷 ייצוא תמונה (PNG)", "⬇ ייצוא JSON"])
    expect(page.locator(".tp-graph-legend").first).to_contain_text("מצב נוכחי בסימולציה (כתוב גם בטקסט)")
    expect(page.locator("label[for='%s-word']" % lab.id)).to_have_text("מילה לבדיקה")  # a visible label, not a placeholder
    text = page.locator("main").inner_text()
    for english in ("Reset", "Running", "ACCEPT", "REJECT", "window_radius", "Delay", "Stopped", "Max steps"):
        assert english not in text, english
    assert console_errors == []


@pytest.mark.parametrize("lab", [lab for lab in LABS if lab.id in ("pda", "tm")], ids=lambda lab: lab.id)
def test_nothing_is_active_before_a_machine_exists(page, server, console_errors, lab):
    # (the DFA and NFA labs open with a ready-made example loaded)
    open_lab(page, server, lab)
    expect(page.locator("#emptyState")).to_be_visible()
    for button in page.locator("#runner button, #exportBar button").all():
        expect(button).to_be_disabled()
    expect(page.locator("#runner .lk-disabled-note")).to_have_text("קודם צרו או טענו מכונה.")
    if lab.id == "pda":
        expect(page.locator("#runTreeBtn")).to_be_disabled()
        expect(page.locator("#whyNondetBtn")).to_be_disabled()
        expect(page.locator("button", has_text="עץ חישוב")).to_have_count(1)  # one tree button only
    assert console_errors == []


# ---------------- word check ----------------

@pytest.mark.parametrize("lab", LABS, ids=IDS)
def test_accept_and_reject_with_a_hebrew_verdict(page, server, console_errors, lab):
    open_lab(page, server, lab)
    load_preset(page, lab)
    check(page, lab, lab.accept)
    expect(verdict(page)).to_contain_text(f"✔ המילה {lab.accept} מתקבלת.")
    check(page, lab, lab.reject)
    expect(verdict(page)).to_contain_text(f"✘ המילה {lab.reject} נדחית.")
    assert console_errors == []


@pytest.mark.parametrize("lab", LABS, ids=IDS)
def test_the_empty_word_in_every_lab(page, server, console_errors, lab):
    open_lab(page, server, lab)
    load_preset(page, lab)
    expected = "✔ המילה ε (המילה הריקה) מתקבלת." if lab.empty_accepted else "✘ המילה ε (המילה הריקה) נדחית."
    word(page, lab).fill("abc")
    page.locator("#runner .lk-epsilon").click()  # the ε button runs the empty word, not only clears
    expect(word(page, lab)).to_have_value("")
    expect(verdict(page)).to_contain_text(expected)
    for typed in ("", "ε", "  "):
        check(page, lab, typed)
        expect(verdict(page)).to_contain_text(expected)
    assert word(page, lab).evaluate("el => el.validationMessage") == ""  # no browser validation bubble
    assert console_errors == []


@pytest.mark.parametrize("lab", LABS, ids=IDS)
def test_a_symbol_outside_the_alphabet_is_named(page, server, console_errors, lab):
    open_lab(page, server, lab)
    load_preset(page, lab)
    check(page, lab, lab.accept + lab.bad)
    expect(verdict(page)).to_have_text(
        f"⚠️ התו {lab.bad} לא שייך לאלפבית {lab.alphabet}. אפשר להשתמש רק בתווים האלה (או במילה הריקה).")
    expect(page.locator("#runner tbody tr")).to_have_count(0)
    assert console_errors == []


# ---------------- manual step-by-step ----------------

@pytest.mark.parametrize("lab", LABS, ids=IDS)
def test_manual_stepping_and_the_final_highlight(page, server, console_errors, lab):
    open_lab(page, server, lab)
    load_preset(page, lab)
    word(page, lab).fill(lab.accept)
    nxt, prev = page.locator("#runner .lk-next"), page.locator("#runner .lk-prev")
    nxt.click()
    expect(page.locator("#runner .lk-current")).to_contain_text("צעד 0 מתוך")
    nxt.click()
    nxt.click()
    prev.click()
    rows = page.locator("#runner tbody tr")
    expect(rows).to_have_count(2)
    expect(rows.nth(1)).to_have_attribute("aria-current", "step")
    expect(verdict(page)).to_have_text("")  # the verdict waits for the end
    page.wait_for_timeout(1200)
    expect(rows).to_have_count(2)  # nothing moves by itself
    page.locator("#runner .lk-end").click()
    expect(verdict(page)).to_contain_text("מתקבלת")
    expect(nxt).to_be_disabled()
    # the highlight is the state the last row and the text name
    last_after = rows.last.locator("td").nth(4).inner_text().strip()
    states = highlighted(page)
    assert states and all(s in last_after for s in states), (states, last_after)
    page.locator("#runner .lk-reset").click()
    expect(rows).to_have_count(1)
    expect(prev).to_be_disabled()
    assert console_errors == []


@pytest.mark.parametrize("lab", [lab for lab in LABS if lab.id in ("dfa", "nfa")], ids=lambda lab: lab.id)
def test_a_dead_run_highlights_nothing(page, server, console_errors, lab):
    open_lab(page, server, lab)
    load_preset(page, lab, "aaa-then-b" if lab.id == "dfa" else "a-star-b-star")
    check(page, lab, "ba")
    expect(verdict(page)).to_contain_text("✘ המילה ba נדחית.")
    assert highlighted(page) == []  # the trap / the empty set: no state is active
    expect(page.locator("#runner .lk-current")).to_contain_text("בור" if lab.id == "dfa" else "∅")
    assert console_errors == []


# ---------------- stale results ----------------

@pytest.mark.parametrize("lab", LABS, ids=IDS)
def test_old_results_are_cleared_after_any_change(page, server, console_errors, lab):
    open_lab(page, server, lab)
    load_preset(page, lab)
    check(page, lab, lab.accept)
    expect(verdict(page)).to_contain_text("מתקבלת")
    word(page, lab).press("End")
    word(page, lab).type(lab.reject[-1])  # editing the word
    expect(verdict(page)).to_have_text("")
    expect(page.locator("#runner tbody tr")).to_have_count(0)
    assert highlighted(page) == []
    check(page, lab, lab.accept)
    expect(verdict(page)).to_contain_text("מתקבלת")
    load_preset(page, lab, lab.other_preset)  # another machine
    expect(verdict(page)).to_have_text("")
    expect(word(page, lab)).to_have_value("")
    expect(page.locator("#runner tbody tr")).to_have_count(0)
    assert console_errors == []


# ---------------- AI (fake model) ----------------

@pytest.mark.parametrize("lab", LABS, ids=IDS)
def test_ai_result_gets_the_same_reliability_notice(page, server, console_errors, lab):
    open_lab(page, server, lab)
    page.locator("#description").fill(lab.ai)
    page.locator("#aiButton").click()
    box = page.locator("#aiCheck")
    expect(box).to_be_visible()
    expect(box).to_contain_text("✔ נוצר ב-AI ועבר את הבדיקה האוטומטית על מילות הדוגמה. זו לא הוכחה: ה-AI עלול לטעות")
    assert "100%" not in page.locator("main").inner_text() and "דיוק" not in page.locator("main").inner_text()
    page.wait_for_function("() => document.getElementById('diagram')?.tpGraph", timeout=30_000)
    check(page, lab, lab.accept)
    expect(verdict(page)).to_contain_text("מתקבלת")
    assert console_errors == []


@pytest.mark.parametrize("lab, hint", [(LABS[1], "e2e-nfa-orphan"), (LABS[3], "e2e-tm-loops")], ids=["nfa", "tm"])
def test_a_wrong_ai_machine_is_not_a_quiet_success(page, server, lab, hint):
    open_lab(page, server, lab)
    page.locator("#description").fill(f"שפה {hint}")
    page.locator("#aiButton").click()
    box = page.locator("#aiCheck")
    expect(box).to_contain_text("⚠️ נוצר ב-AI, אבל הוא דורש בדיקה")
    expect(box.locator("li").first).to_be_visible()
    expect(page.locator("#aiStatus")).not_to_contain_text("✔")


def test_dfa_non_regular_language(page, server, console_errors):
    page.goto(server + "/automaton")
    page.locator("#description").fill("a^n b^n: אותו מספר של a ושל b")
    page.locator("#aiButton").click()
    expect(page.locator("#aiStatus")).to_contain_text("אינה שפה רגולרית")
    expect(page.locator("#aiCheck")).to_be_hidden()
    expect(page.locator("#diagramCaption")).to_contain_text("DFA עם 2 מצבים")  # the example on screen stays
    assert console_errors == []


# ---------------- DFA and NFA side by side ----------------

DFA, NFA = LABS[0], LABS[1]
SHAPE = """() => [...document.querySelectorAll(
    'main h2.tp-section-title, .lk-tabs [role=tab], .lk-panel > label, .lk-panel button, #runner button, #runner label,'
    + ' .tp-graph-legend li, #exportBar button')].map(e => e.textContent.trim().replace(/DFA|NFA/g, 'X'))"""


def test_dfa_and_nfa_have_the_same_page(page, server, console_errors):
    page.goto(server + DFA.path)
    dfa = page.evaluate(SHAPE)
    page.goto(server + NFA.path)
    # NFA-only: the subset construction section and the ε item of the legend
    nfa = [x for x in page.evaluate(SHAPE) if not x.startswith(("4. בניית תת-הקבוצות", "מעבר ε"))]
    assert dfa == nfa
    assert console_errors == []


@pytest.mark.parametrize("lab, preset, sample", [(DFA, None, "1011"), (NFA, None, "1101"),
                                                  (DFA, "aaa-then-b", "aaab"), (NFA, "a-star-b-star", "aab")],
                         ids=["dfa", "nfa", "dfa-preset", "nfa-preset"])
def test_both_open_with_an_example_and_a_word_from_its_alphabet(page, server, console_errors, lab, preset, sample):
    page.goto(server + lab.path + (f"?preset={preset}" if preset else ""))
    page.wait_for_function("() => document.getElementById('diagram')?.tpGraph", timeout=30_000)
    expect(page.locator("#emptyState")).to_be_hidden()
    expect(page.locator("#presetInfo")).to_contain_text('נטענה הדוגמה:')
    expect(word(page, lab)).to_have_value(sample)
    page.locator("#runner .lk-check").click()
    expect(verdict(page)).to_have_text(f"✔ המילה {sample} מתקבלת.")
    assert console_errors == []


@pytest.mark.parametrize("lab", [DFA, NFA], ids=["dfa", "nfa"])
def test_changing_the_alphabet_clears_a_word_from_the_old_one(page, server, console_errors, lab):
    page.goto(server + lab.path)
    page.wait_for_function("() => document.getElementById('diagram')?.tpGraph", timeout=30_000)
    check(page, lab, "10")
    page.locator("#tab-manual").click()
    page.locator("#alphabetInput").fill("a, b")
    page.locator("#applyAlphabet").click()
    expect(word(page, lab)).to_have_value("")
    expect(verdict(page)).to_have_text("")
    assert console_errors == []


@pytest.mark.parametrize("lab", [DFA, NFA], ids=["dfa", "nfa"])
def test_the_legend_matches_the_colors_in_the_graph(page, server, console_errors, lab):
    page.goto(server + lab.path)
    page.wait_for_function("() => document.getElementById('diagram')?.tpGraph", timeout=30_000)
    page.locator("#runner .lk-next").click()
    colors = page.evaluate("""() => {
        const cy = document.getElementById('diagram').tpGraph.cy, css = (sel, p) => getComputedStyle(document.querySelector(sel))[p];
        const norm = c => c.split(' ').join('');
        const current = cy.nodes('.highlight').first(), accept = cy.nodes('.accept').first();
        return {legendCurrent: norm(css('.tp-legend-mark--current', 'backgroundColor')), graphCurrent: norm(current.style('background-color')),
                legendAccept: norm(css('.tp-legend-mark--accept', 'borderTopColor')), graphAccept: norm(accept.style('border-color'))}; }""")
    assert colors["legendCurrent"] == colors["graphCurrent"]
    assert colors["legendAccept"] == colors["graphAccept"]
    assert console_errors == []


# ---------------- export ----------------

@pytest.mark.parametrize("lab", LABS, ids=IDS)
def test_one_json_and_one_png_export(page, server, console_errors, lab):
    open_lab(page, server, lab)
    load_preset(page, lab)
    with page.expect_download() as dl:
        page.locator("#exportBar .lk-export-json").click()
    data = json.loads(open(dl.value.path(), encoding="utf-8").read())
    assert data["states"] and data["start_state"]
    with page.expect_download() as dl:
        page.locator("#exportBar .lk-export-png").click()
    assert dl.value.suggested_filename.endswith(".png")
    assert console_errors == []


# ---------------- manual editing ----------------

def test_dfa_manual_table(page, server, console_errors):
    page.goto(server + "/automaton")
    page.locator("#tab-manual").click()
    editor = page.locator("#dfaEditor")
    editor.locator(".dfa-states").fill("e, o")
    editor.locator(".dfa-apply").click()
    editor.get_by_label("מצב מקבל: e").check()
    for src, sym, dst in [("e", "0", "o"), ("e", "1", "e"), ("o", "0", "e"), ("o", "1", "o")]:
        editor.locator(f'select.dfa-target[data-from="{src}"][data-symbol="{sym}"]').select_option(dst)
    page.wait_for_function("() => document.getElementById('diagram')?.tpGraph?.counts().transitions === 4")
    check(page, LABS[0], "1001")
    expect(verdict(page)).to_contain_text("✔ המילה 1001 מתקבלת.")  # two zeros
    assert console_errors == []


def test_pda_manual_table_with_a_hebrew_error(page, server, console_errors):
    page.goto(server + "/pda")
    page.locator("#tab-manual").click()
    for field, value in [("#pdaStates", "q0, q1"), ("#pdaStart", "q0"), ("#pdaAccept", "q1"), ("#pdaInput", "a"), ("#pdaStack", "A")]:
        page.locator(field).fill(value)
    page.locator("#pdaAddRow").click()
    row = page.locator("#pdaRows tr").last
    for key, value in [("from", "q0"), ("read", "a"), ("pop", ""), ("push", "A"), ("to", "q9")]:
        row.locator(f'[data-key="{key}"]').fill(value)
    page.locator("#pdaApply").click()
    expect(page.locator("#manualError")).to_have_text("⚠️ מעבר 1: המצב q9 לא הוגדר.")
    row.locator('[data-key="to"]').fill("q1")
    page.locator("#pdaApply").click()
    expect(page.locator("#manualError")).to_be_hidden()
    page.wait_for_function("() => document.getElementById('diagram')?.tpGraph")
    check(page, LABS[2], "a")
    expect(verdict(page)).to_contain_text("✔ המילה a מתקבלת.")
    assert [e for e in console_errors if "400" not in e] == []  # the rejected machine is an expected 400


def test_tm_manual_table_with_a_hebrew_error(page, server, console_errors):
    page.goto(server + "/tm")
    page.locator("#tab-manual").click()
    for field, value in [("#tmStates", "q0, qa"), ("#tmStart", "q0"), ("#tmAccept", "qa"), ("#tmInput", "a")]:
        page.locator(field).fill(value)
    for r in [("q0", "a", "a", "R", "q0"), ("q0", "_", "_", "S", "qz")]:
        page.locator("#tmAddRow").click()
        row = page.locator("#tmRows tr").last
        for key, value in zip(("from", "read", "write", "to"), (r[0], r[1], r[2], r[4])):
            row.locator(f'[data-key="{key}"]').fill(value)
        row.locator('[data-key="move"]').select_option(r[3])
    page.locator("#tmApply").click()
    expect(page.locator("#manualError")).to_have_text("⚠️ מעבר למצב שלא הוגדר: qz.")
    page.locator("#tmRows tr").last.locator('[data-key="to"]').fill("qa")
    page.locator("#tmApply").click()
    page.wait_for_function("() => document.getElementById('diagram')?.tpGraph")
    check(page, LABS[3], "aaa")
    expect(verdict(page)).to_contain_text("✔ המילה aaa מתקבלת.")
    assert [e for e in console_errors if "400" not in e] == []  # the rejected machine is an expected 400


# ---------------- lab-specific ----------------

def test_pda_stack_tree_and_nondeterminism_demo(page, server, console_errors):
    page.goto(server + "/pda")
    load_preset(page, LABS[2], "wwr")
    check(page, LABS[2], "abba")
    expect(verdict(page)).to_contain_text("מוצג מסלול מקבל")
    expect(page.locator("#stackView .stack-badge")).to_have_count(1)
    expect(page.locator("#stackView .stack-badge-bottom")).to_have_text("Z")
    page.locator("#runTreeBtn").click()
    expect(page.locator("#treeResult")).to_contain_text("✔ קיימת הרצה שמקבלת")
    expect(page.locator("#treeGraph canvas").first).to_be_attached()
    page.locator("#whyNondetBtn").click()
    box = page.locator("#nondetExplain")
    expect(box).to_contain_text("מסלול דטרמיניסטי יחיד (תמיד המעבר הראשון) נכשל")
    expect(box).to_contain_text("בעץ החישוב יש ענף אחר שמגיע לקבלה")
    check(page, LABS[2], "ab")
    expect(verdict(page)).to_contain_text("תמיד המעבר הראשון")  # which path is shown, in words
    assert console_errors == []


def test_pda_model_text_is_escaped(page, server, console_errors):
    payload = '<img src=x onerror="window.__xss=1">'
    page.route("**/pda/generate", lambda route: route.fulfill(json={
        "type": "none", "explanation": f"לא CFL {payload}", "source": "model", "logic": "", "accuracy": 0}))
    page.goto(server + "/pda")
    page.locator("#description").fill("x")
    page.locator("#aiButton").click()
    expect(page.locator("#aiStatus")).to_contain_text(payload)
    page.unroute("**/pda/generate")
    page.route("**/pda/generate", lambda route: route.fulfill(json={
        "type": "PDA", "states": [payload, "q1"], "start_state": payload, "accept_states": ["q1"],
        "initial_stack_symbol": "Z", "input_alphabet": ["a"], "stack_alphabet": ["Z"],
        "transitions": [{"from": payload, "to": "q1", "read": "a", "pop": "", "push": [], "_index": 0}],
        "explanation": payload, "logic": "", "source": "model", "verified": False, "warnings": [payload]}))
    page.locator("#aiButton").click()
    expect(page.locator("#transitionTableBody")).to_contain_text(payload)
    expect(page.locator("#aiCheck")).to_contain_text(payload)
    assert page.locator("main img").count() == 0
    page.wait_for_timeout(300)
    assert page.evaluate("window.__xss") is None
    assert console_errors == []


def test_tm_diagram_next_to_the_tape(page, server, console_errors):
    page.goto(server + "/tm")
    load_preset(page, LABS[3], "anbn")
    counts = page.evaluate("() => document.getElementById('diagram').tpGraph.counts()")
    assert counts["states"] >= 3 and counts["transitions"] >= 3
    expect(page.locator("#diagramCaption")).to_contain_text("תווית חץ: קורא→כותב, תזוזה")
    word(page, LABS[3]).fill("ab")
    page.locator("#runner .lk-next").click()
    expect(page.locator("#tapeRow .lk-tape-cell")).not_to_have_count(0)
    expect(page.locator("#tapeRow .is-head")).to_have_count(1)
    expect(page.locator("#tapeRow .is-head .lk-tape-symbol")).to_have_text("a")
    page.locator("#runner .lk-next").click()
    expect(page.locator("#tapeRow .is-head .lk-tape-index")).not_to_have_text("0")  # the head moved
    assert console_errors == []


@pytest.mark.parametrize("lang", _LANGUAGES, ids=lambda l: l.id)
def test_tm_ready_made_machines(page, server, console_errors, lang):
    page.goto(server + "/tm")
    load_preset(page, LABS[3], lang.id)
    expect(page.locator("#presetInfo")).to_contain_text(lang.title)
    accept = next(w for w in lang.examples_accept if w)
    reject = next(w for w in lang.examples_reject if w)
    check(page, LABS[3], accept)
    expect(verdict(page)).to_contain_text("מתקבלת", timeout=30_000)
    check(page, LABS[3], reject)
    expect(verdict(page)).to_contain_text("נדחית", timeout=30_000)
    assert console_errors == []


def test_tm_new_input_never_reuses_the_old_tape(page, server, console_errors):
    page.goto(server + "/tm")
    load_preset(page, LABS[3], "astar")
    check(page, LABS[3], "")
    expect(verdict(page)).to_contain_text("✔ המילה ε (המילה הריקה) מתקבלת.")
    word(page, LABS[3]).fill("b")
    expect(verdict(page)).to_have_text("")  # reset at once, no Reset button needed
    page.locator("#runner .lk-end").click()
    expect(verdict(page)).to_contain_text("✘ המילה b נדחית.")
    assert console_errors == []


# ---------------- queue 3: safe table editing, numbered examples ----------------

def test_nfa_cell_with_a_missing_state_is_an_error_not_a_silent_drop(page, server, console_errors):
    page.goto(server + "/nfa")
    page.wait_for_function("() => document.getElementById('diagram')?.tpGraph", timeout=30_000)
    page.locator("#tab-manual").click()
    cell = page.locator('#nfaEditor input[data-from="q"][data-symbol="1"]')
    cell.fill("r z")
    problems = page.locator("#nfaEditor .dfa-problems")
    expect(problems).to_have_text("בתא של q עם 1 כתוב מצב שלא קיים: z. הוסיפו אותו לרשימת המצבים, או תקנו את התא.")
    expect(cell).to_have_attribute("aria-invalid", "true")
    check(page, NFA, "01")
    expect(verdict(page)).to_have_text("⚠️ מעבר למצב שלא הוגדר: z")  # the run refuses too
    cell.fill("r")
    expect(problems).to_be_hidden()
    expect(cell).not_to_have_attribute("aria-invalid", "true")
    assert [e for e in console_errors if "400" not in e] == []


def test_removing_a_dfa_state_says_which_transitions_went_with_it(page, server, console_errors):
    page.goto(server + "/automaton")
    page.wait_for_function("() => document.getElementById('diagram')?.tpGraph", timeout=30_000)
    page.locator("#tab-manual").click()
    page.locator("#dfaEditor .dfa-states").fill("q0")
    page.locator("#dfaEditor .dfa-apply").click()
    expect(page.locator("#dfaEditor .dfa-problems")).to_have_text(
        "המעברים האלה הפנו למצב שהוסר מהרשימה, ולכן נמחקו: δ(q0, 1) = q1.")
    page.locator('#dfaEditor select.dfa-target[data-from="q0"][data-symbol="1"]').select_option("q0")
    expect(page.locator("#dfaEditor .dfa-problems")).to_be_hidden()
    assert console_errors == []


@pytest.mark.parametrize("lab", LABS, ids=IDS)
def test_ready_examples_are_numbered_without_gaps(page, server, console_errors, lab):
    open_lab(page, server, lab)
    page.locator("#tab-presets").click()
    page.locator("#presetSelect option").first.wait_for(state="attached")
    numbers = [t.split(".", 1)[0] for t in page.locator("#presetSelect option").all_inner_texts()]
    assert numbers == [str(i) for i in range(1, len(numbers) + 1)]
    assert console_errors == []
