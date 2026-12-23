"""Automata track pages: /automata, /automata/exercises, unit tabs (hints, NFA editor, fix, lab, quiz)."""
import json
import re
from pathlib import Path
from urllib.parse import quote

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e

TRACK = Path(__file__).resolve().parents[2] / "static" / "content" / "automata"
INDEX = json.loads((TRACK / "index.json").read_text(encoding="utf-8"))
ALL = [ex for u in INDEX for ex in json.loads((TRACK / f"module-{u['id']}" / "module.json").read_text(encoding="utf-8"))["exercises"]]


def card(page, ex_id):
    return page.locator(f"#ex-{ex_id}")


# ---------------- /automata ----------------

def test_track_home_units_level_filter_and_rtl(page, server, console_errors):
    page.goto(server + "/automata")
    units = page.locator(".tp-unit")
    expect(units).to_have_count(len(INDEX))
    expect(units.first).to_contain_text("אוטומט סופי דטרמיניסטי (DFA)")
    expect(units.first).to_contain_text("8 תרגילי תיכון · 8 תרגילי תואר ראשון")
    assert page.evaluate("getComputedStyle(document.querySelector('#units-list')).direction") == "rtl"

    page.locator('#level-filters button[data-level="university"]').click()
    expect(page.locator('#level-filters button[data-level="university"]')).to_have_attribute("aria-pressed", "true")
    expect(page.locator('#level-filters button[data-level="all"]')).to_have_attribute("aria-pressed", "false")
    expect(units.first).to_contain_text("8 תרגילים ברמת תואר ראשון")

    page.locator(".tp-unit a").nth(1).click()
    expect(page).to_have_url(server + "/automata/module/2")
    expect(page.locator("#module-title")).to_have_text("אוטומט לא-דטרמיניסטי (NFA) ומעברי ε")
    assert console_errors == []


def test_progress_marks_on_track_home(page, server, console_errors):
    page.goto(server + "/automata")
    expect(page.locator(".tp-unit").first.locator(".tp-progress-badge")).to_have_count(0)

    # solve exercise a1-01 from the exercises page, then open unit 2
    page.goto(server + "/automata/exercises?q=a1-01")
    card(page, "a1-01").locator(".open-editor").click()
    editor = page.locator("#dfa-editor-a1-01")
    editor.locator(".dfa-states").fill("s, yes")
    editor.locator(".dfa-apply").click()
    editor.get_by_label("מצב מקבל: yes").check()
    editor.locator('select.dfa-target[data-from="s"][data-symbol="1"]').select_option("yes")
    editor.locator('select.dfa-target[data-from="yes"][data-symbol="0"]').select_option("yes")
    editor.locator('select.dfa-target[data-from="yes"][data-symbol="1"]').select_option("yes")
    editor.locator(".dfa-check").click()
    expect(editor.locator(".tp-dfa-result")).to_contain_text("✅ נכון!")
    expect(card(page, "a1-01").locator(".tp-solved-badge")).to_be_visible()
    page.goto(server + "/automata/module/2")
    expect(page.locator("#tab-content h2").first).to_be_visible()

    page.goto(server + "/automata")
    expect(page.locator(".tp-unit").nth(0).locator(".tp-progress-badge")).to_have_text("תרגיל אחד נפתר")
    expect(page.locator(".tp-unit").nth(1).locator(".tp-progress-badge")).to_have_text("✓ נפתחה")
    assert console_errors == []


# ---------------- /automata/exercises ----------------

def test_exercises_page_filters_and_search(page, server, console_errors):
    page.goto(server + "/automata/exercises")
    cards = page.locator("#exercises-list .tp-exercise")
    count = page.locator("#results-count")
    expect(cards).to_have_count(len(ALL))
    expect(count).to_have_text(f"נמצאו {len(ALL)} תרגילים מתוך {len(ALL)}")

    page.locator("#filter-unit").select_option("2")
    expect(cards).to_have_count(sum(ex["id"].startswith("a2-") for ex in ALL))
    page.locator("#filter-level").select_option("university")
    expect(cards).to_have_count(sum(ex["id"].startswith("a2-") and ex["level"] == "university" for ex in ALL))
    page.locator("#filter-kind").select_option("proof")
    expect(cards).to_have_count(2)
    expect(cards.first.locator(".tp-kind-badge")).to_have_text("הוכחה")

    page.locator("#filter-unit").select_option("all")
    page.locator("#filter-level").select_option("all")
    page.locator("#filter-kind").select_option("all")
    page.locator("#filter-search").fill("שמתחלקים ב-5")
    expect(cards).to_have_count(1)
    expect(cards.first).to_have_attribute("id", "ex-a1-14")

    page.locator("#filter-search").fill("אין כזה תרגיל")
    expect(cards).to_have_count(0)
    expect(page.locator("#exercises-list")).to_contain_text("לא נמצאו תרגילים")
    expect(count).to_have_text(f"נמצאו 0 תרגילים מתוך {len(ALL)}")
    assert console_errors == []


def test_url_presets_filters(page, server):
    page.goto(server + "/automata/exercises?unit=1&kind=fix")
    expect(page.locator("#filter-unit")).to_have_value("1")
    expect(page.locator("#filter-kind")).to_have_value("fix")
    expect(page.locator("#exercises-list .tp-exercise")).to_have_count(2)


def test_hints_open_one_at_a_time_then_solution(page, server, console_errors):
    page.goto(server + "/automata/exercises?q=a2-01")
    c = card(page, "a2-01")
    hint_btn = c.locator(".show-hint")
    expect(hint_btn).to_have_text("💡 רמז 1 מתוך 3")
    expect(c.locator(".tp-hint-item")).to_have_count(0)
    hint_btn.click()
    expect(c.locator(".tp-hint-item")).to_have_count(1)
    expect(hint_btn).to_have_text("💡 רמז 2 מתוך 3")
    hint_btn.click()
    hint_btn.click()
    expect(c.locator(".tp-hint-item")).to_have_count(3)
    expect(hint_btn).to_have_text("אין עוד רמזים")
    expect(hint_btn).to_be_disabled()

    solution = c.locator("#solution-a2-01")
    expect(solution).to_be_hidden()
    c.locator(".show-solution").click()
    expect(solution).to_be_visible()
    expect(solution).to_contain_text("השפה: המילים שמסתיימות ב-01.")
    expect(c.locator(".show-solution")).to_have_attribute("aria-expanded", "true")
    assert console_errors == []


def test_nfa_editor_checks_an_nfa(page, server, console_errors):
    page.goto(server + "/automata/exercises?q=a2-04")
    card(page, "a2-04").locator(".open-editor").click()
    editor = page.locator("#dfa-editor-a2-04")
    expect(editor.locator(".tp-editor-kind")).to_have_text("עורך NFA")
    editor.locator(".dfa-states").fill("p q r")
    editor.locator(".dfa-apply").click()
    editor.get_by_label("מצב מקבל: r").check()

    def cell(frm, sym, text):
        editor.locator(f'input.nfa-targets[data-from="{frm}"][data-symbol="{sym}"]').fill(text)

    cell("p", "0", "p")
    cell("p", "1", "p q")
    cell("q", "0", "r")
    result = editor.locator(".tp-dfa-result")
    editor.locator(".dfa-check").click()
    expect(result).to_have_text('❌ עדיין לא: המילה "11" צריכה להתקבל, אבל האוטומט שלך דוחה אותה.')
    cell("q", "1", "r")
    editor.locator(".dfa-check").click()
    expect(result).to_contain_text("✅ נכון!")

    cell("q", "1", "r ghost")
    editor.locator(".dfa-check").click()
    expect(result).to_have_text("⚠️ מעבר למצב שלא הוגדר: ghost")
    # the preview leaves the unknown target out instead of failing
    assert editor.locator(".tp-graph--preview").evaluate("el => el.tpGraph.counts()") == {"states": 3, "transitions": 5}
    # the browser logs the 400 that carries this message; it is the expected answer here
    assert [e for e in console_errors if "status of 400" not in e] == []


def test_epsilon_column_only_when_allowed(page, server):
    page.goto(server + "/automata/exercises?q=a2-10")
    card(page, "a2-10").locator(".open-editor").click()
    editor = page.locator("#dfa-editor-a2-10")
    expect(editor.locator(".tp-editor-kind")).to_have_text("עורך NFA (מותרים מעברי ε)")
    expect(editor.locator("thead th")).to_have_text(["מצב", "התחלה", "מקבל", "עם 0", "עם 1", "עם ε"])
    page.goto(server + "/automata/exercises?q=a2-04")
    card(page, "a2-04").locator(".open-editor").click()
    expect(page.locator("#dfa-editor-a2-04 thead th")).to_have_count(5)


def test_exercises_page_builds_editors_only_on_demand(page, server, console_errors):
    page.goto(server + "/automata/exercises")
    expect(page.locator("#exercises-list .tp-exercise")).to_have_count(len(ALL))
    checked = sum("automaton_check" in ex for ex in ALL)
    expect(page.locator(".open-editor")).to_have_count(checked)
    assert page.locator(".tp-dfa-editor table").count() == 0  # nothing built yet
    expect(page.locator("#dfa-editor-a1-03")).to_be_hidden()
    open_btn = card(page, "a1-03").locator(".open-editor")
    expect(open_btn).to_have_text("✏️ פתח עורך DFA")
    open_btn.click()
    expect(page.locator("#dfa-editor-a1-03 table")).to_have_count(1)
    expect(page.locator("#dfa-editor-a1-03 .dfa-states")).to_be_focused()
    expect(card(page, "a1-03").locator(".open-editor")).to_have_count(0)
    assert page.locator(".tp-dfa-editor table").count() == 1
    # the unit page still shows its editors directly
    page.goto(server + "/automata/module/1")
    page.locator('.tp-tab[data-tab="exercises"]').click()
    expect(page.locator("#dfa-editor-a1-03 table")).to_have_count(1)
    assert page.locator(".open-editor").count() == 0
    assert console_errors == []


# ---------------- unit page ----------------

def test_fix_exercise_starts_from_the_wrong_automaton(page, server, console_errors):
    page.goto(server + "/automata/module/1")
    page.locator('.tp-tab[data-tab="exercises"]').click()
    editor = page.locator("#dfa-editor-a1-08")
    expect(editor.locator(".dfa-states")).to_have_value("n, y")
    expect(editor.locator('select.dfa-target[data-from="y"][data-symbol="1"]')).to_have_value("n")
    result = editor.locator(".tp-dfa-result")
    editor.locator(".dfa-check").click()
    expect(result).to_have_text('❌ עדיין לא: המילה "01" צריכה להתקבל, אבל האוטומט שלך דוחה אותה.')
    editor.locator('select.dfa-target[data-from="y"][data-symbol="1"]').select_option("y")
    editor.locator(".dfa-check").click()
    expect(result).to_contain_text("✅ נכון!")
    # transition tables stay left-to-right inside the RTL page
    assert page.evaluate("getComputedStyle(document.querySelector('#dfa-editor-a1-08 table')).direction") == "ltr"
    assert console_errors == []


def test_complete_table_exercise_is_prefilled(page, server):
    page.goto(server + "/automata/module/2")
    page.locator('.tp-tab[data-tab="exercises"]').click()
    editor = page.locator("#dfa-editor-a2-07")
    expect(editor.locator("tbody tr")).to_have_count(4)
    expect(editor.locator('select.dfa-target[data-from="S"][data-symbol="1"]')).to_have_value("ST")
    expect(editor.locator('select.dfa-target[data-from="SU"][data-symbol="0"]')).to_have_value("")
    expect(editor.get_by_label("מצב מקבל: STU")).to_be_checked()


def test_lab_tab_prefills_the_lab_page(page, server, console_errors):
    page.goto(server + "/automata/module/2")
    page.locator('.tp-tab[data-tab="lab"]').click()
    link = page.locator('.tp-lab-link[href^="/automaton"]').first
    description = "מילים מעל {0,1} שהתו השני מהסוף שלהן הוא 1"
    expect(link).to_have_attribute("href", "/automaton?description=" + quote(description, safe=""))
    link.click()
    expect(page).to_have_url(server + "/automaton?description=" + quote(description, safe=""))
    expect(page.locator("#description")).to_have_value(description)
    expect(page.locator("#aiStatus")).to_have_text("")  # nothing is generated until the student asks
    expect(page.locator("#aiCheck")).to_be_hidden()
    assert console_errors == []


def test_quiz_shows_explanations(page, server, console_errors):
    page.goto(server + "/automata/module/2")
    page.locator('.tp-tab[data-tab="quiz"]').click()
    expect(page.locator(".tp-question")).to_have_count(10)
    expect(page.locator("#explanation-0")).to_be_hidden()
    page.locator('input[name="q0"][value="1"]').check()
    page.locator("#finish-quiz").click()
    expect(page.locator("#feedback-0")).to_have_text("נכון ✅")
    expect(page.locator("#explanation-0")).to_be_visible()
    expect(page.locator("#explanation-0")).to_contain_text("הסבר: זו ההגדרה")
    expect(page.locator("#quiz-result")).to_have_text("ענית נכון על 1 מתוך 10 שאלות.")
    assert console_errors == []


def test_python_module_has_no_lab_tab(page, server):
    page.goto(server + "/module/1")
    expect(page.locator("#tab-content > *").first).to_be_visible()
    expect(page.locator('.tp-tab[data-tab="lab"]')).to_be_hidden()
    expect(page.locator('.tp-tab[data-tab="ai"]')).to_be_visible()


# ---------------- formulas left-to-right inside Hebrew ----------------

HEBREW = r"[֐-׿]"


def test_formulas_are_ltr_islands_in_theory_solution_and_hints(page, server, console_errors):
    page.goto(server + "/automata/module/2")
    theory = page.locator("#tab-content")
    formula = theory.locator("bdi.tp-math", has_text="δ(p, 1) = {p, q}").first
    expect(formula).to_be_visible()
    assert formula.get_attribute("dir") == "ltr"
    assert formula.evaluate("el => getComputedStyle(el).direction") == "ltr"
    assert theory.evaluate("el => getComputedStyle(el).direction") == "rtl"
    texts = theory.locator("bdi.tp-math").all_inner_texts()
    assert len(texts) > 10 and not any(re.search(HEBREW, t) for t in texts)
    # the surrounding Hebrew sentence is unchanged as text
    assert "δ(p, 1) = {p, q}, או δ(q, 0) = ∅" in theory.inner_text()

    page.goto(server + "/automata/exercises?q=a1-01")
    c = card(page, "a1-01")
    c.locator(".show-solution").click()
    expect(c.locator("#solution-a1-01 bdi.tp-math", has_text="δ(s,0) = dead").first).to_be_visible()
    page.goto(server + "/automata/exercises?q=a2-12")
    c = card(page, "a2-12")
    c.locator(".show-hint").click()
    expect(c.locator(".tp-hint-item bdi.tp-math").first).to_contain_text("δ_N*({q0}, w)")
    assert console_errors == []


def test_python_modules_are_not_rewritten(page, server):
    page.goto(server + "/module/1")
    expect(page.locator("#tab-content > *").first).to_be_visible()
    assert page.locator("bdi.tp-math").count() == 0


# ---------------- examples drawn as graphs (automaton-graph.js / automaton-view.js) ----------------

def unit_examples(unit):
    m = json.loads((TRACK / f"module-{unit}" / "module.json").read_text(encoding="utf-8"))
    return [e for e in m["examples"] if isinstance(e, dict)]


def expected_counts(a):
    transitions = sum(len(t) if isinstance(t, list) else 1 for row in a["transitions"].values() for t in row.values())
    return {"states": len(a["states"]), "transitions": transitions}


@pytest.mark.parametrize("unit", [1, 2])
def test_example_graphs_match_the_data(page, server, console_errors, unit):
    page.goto(server + f"/automata/module/{unit}")
    page.locator('.tp-tab[data-tab="examples"]').click()
    examples = unit_examples(unit)
    expect(page.locator(".tp-graph-figure")).to_have_count(len(examples))
    for ex in examples:
        figure = page.locator(f"#graph-{ex['id']} .tp-graph-figure")
        expect(figure.locator("canvas").first).to_be_attached()
        counts = page.locator(f"#graph-{ex['id']} .tp-graph").evaluate("el => el.tpGraph.counts()")
        assert counts == expected_counts(ex["automaton"]), ex["id"]
        # text alternative: a caption and the transition table, one row per state
        expect(figure).to_have_attribute("aria-labelledby", figure.locator("figcaption").get_attribute("id"))
        expect(figure.locator("figcaption")).to_contain_text(f"{len(ex['automaton']['states'])} מצבים")
        expect(figure.locator("table tbody tr")).to_have_count(len(ex["automaton"]["states"]))
        assert figure.locator(".tp-graph").get_attribute("aria-hidden") == "true"
        assert figure.locator(".tp-graph").evaluate("el => getComputedStyle(el).direction") == "ltr"
    assert console_errors == []


def test_example_step_by_step_simulation(page, server, console_errors):
    page.goto(server + "/automata/module/1")
    page.locator('.tp-tab[data-tab="examples"]').click()
    host = page.locator("#graph-a1-x1")
    graph = host.locator(".tp-graph")
    status = host.locator(".tp-sim-status")
    expect(status).to_contain_text("התחלה: {q0}")
    assert graph.evaluate("el => el.tpGraph.highlighted()") == {"states": ["q0"], "edges": []}
    host.locator(".tp-sim-word").fill("011")
    step = host.locator(".tp-sim-step")
    step.click()
    expect(status).to_contain_text('קראנו 1 מתוך 3 תווים ("0"): {q0}')
    assert graph.evaluate("el => el.tpGraph.highlighted()") == {"states": ["q0"], "edges": ["q0_q0_0"]}
    step.click()
    expect(status).to_contain_text('קראנו 2 מתוך 3 תווים ("01"): {q1}')
    assert graph.evaluate("el => el.tpGraph.highlighted()") == {"states": ["q1"], "edges": ["q0_q1_1"]}
    step.click()
    expect(status).to_contain_text("סוף המילה: המילה מתקבלת ✔")
    host.locator(".tp-sim-reset").click()
    expect(status).to_contain_text("התחלה: {q0}")
    host.locator(".tp-sim-word").fill("2")
    step.click()
    expect(status).to_have_text('התו "2" לא שייך לאלפבית.')
    assert console_errors == []


def wait_for_example_graph(page, host_id, timeout=30_000):
    """
    The example graphs of a unit are drawn once the unit JSON and Cytoscape (from unpkg) are
    loaded; in Firefox, during a full three-browser run, that took longer than the 5 s of
    expect(). Wait explicitly for the graph controller (container.tpGraph) instead.
    """
    page.wait_for_function(f"() => Boolean(document.querySelector('#{host_id} .tp-graph')?.tpGraph)", timeout=timeout)


def test_nfa_example_simulation_with_epsilon(page, server, console_errors):
    page.goto(server + "/automata/module/2")
    page.locator('.tp-tab[data-tab="examples"]').click()
    wait_for_example_graph(page, "graph-a2-x3")
    wait_for_example_graph(page, "graph-a2-x4")
    host = page.locator("#graph-a2-x3")
    status = host.locator(".tp-sim-status")
    expect(status).to_contain_text("התחלה: {s, a0, b0}")  # ε-closure of the start state
    expect(host.locator("thead th")).to_have_text(["מצב", "0", "1", "ε"])
    host.locator(".tp-sim-word").fill("1")
    host.locator(".tp-sim-step").click()
    expect(status).to_contain_text("{a0, b1}")
    expect(status).to_contain_text("המילה מתקבלת ✔")
    assert host.locator(".tp-graph").evaluate("el => el.tpGraph.highlighted()") == {
        "states": ["a0", "b1"], "edges": ["a0_a0_1", "b0_b1_1"]}
    # the DFA built by the subset construction is drawn too (example 4)
    counts = page.locator("#graph-a2-x4 .tp-graph").evaluate("el => el.tpGraph.counts()")
    assert counts == {"states": 4, "transitions": 8}
    assert console_errors == []


def test_lab_page_uses_the_shared_graph(page, server, console_errors):
    page.goto(server + "/automaton")
    page.locator("#description").fill("מילים מעל {0,1} שמסתיימות ב-1")
    page.locator("#aiButton").click()
    page.wait_for_function("() => document.getElementById('diagram')?.tpGraph", timeout=30_000)
    graph = page.locator("#diagram")
    expect(graph.locator("canvas").first).to_be_attached()
    assert graph.evaluate("el => el.tpGraph.counts()") == {"states": 2, "transitions": 4}
    page.locator("#dfa-word").fill("01")
    page.locator("#runner .lk-check").click()
    expect(page.locator("#runner .lk-verdict")).to_contain_text("מתקבלת")
    # the highlight is the final frame: the state reached and the arrow used last
    assert graph.evaluate("el => el.tpGraph.highlighted()") == {"states": ["q1"], "edges": ["q0_q1_1"]}
    assert console_errors == []


GRAPH_DFA = {"type": "DFA", "alphabet": ["0", "1"], "states": ["q0", "q1"], "start_state": "q0",
             "accept_states": ["q1"], "transitions": {"q0": {"0": "q0", "1": "q1"}, "q1": {"0": "q0", "1": "q1"}}}


def render_in_page(page, options):
    """Draw GRAPH_DFA with AutomatonGraph.render in a fresh 400x300 box on a unit page."""
    return page.evaluate("""([a, opts]) => {
        const box = document.createElement('div');
        box.id = 'graph-test'; box.style.cssText = 'width:400px;height:300px;position:fixed;top:0;left:0;z-index:9999';
        document.body.appendChild(box);
        const g = AutomatonGraph.render(box, a, opts);
        return {positions: g.positions(), zoom: g.cy.zoom(), pan: g.cy.pan(), interactive: g.interactive,
                zooming: g.cy.userZoomingEnabled(), panning: g.cy.userPanningEnabled(),
                grabbable: g.cy.nodes().every(n => n.grabbable())};
    }""", [GRAPH_DFA, options])


def drag_node(page, state):
    """Drag a state 80px to the right with the real mouse; returns the controller's positions afterwards."""
    box = page.locator("#graph-test").bounding_box()
    rp = page.evaluate(f"() => document.getElementById('graph-test').tpGraph.cy.$id('{state}').renderedPosition()")
    x, y = box["x"] + rp["x"], box["y"] + rp["y"]
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 40, y, steps=5)
    page.mouse.move(x + 80, y, steps=5)
    page.mouse.up()
    page.mouse.wheel(0, -400)
    return page.evaluate("() => document.getElementById('graph-test').tpGraph.positions()")


def test_graph_fixed_positions_read_only(page, server, console_errors):
    page.goto(server + "/automata/module/1")
    fixed = {"q0": {"x": 0, "y": 0}, "q1": {"x": 200, "y": 50}}
    g = render_in_page(page, {"positions": fixed, "showStart": True, "interactive": False})
    assert g["positions"] == fixed
    assert g["interactive"] is False and g["zooming"] is False and g["panning"] is False and g["grabbable"] is False
    before = page.evaluate("() => { const cy = document.getElementById('graph-test').tpGraph.cy;"
                           " return {zoom: cy.zoom(), pan: cy.pan()}; }")
    assert drag_node(page, "q1") == fixed  # dragging does not move a state
    after = page.evaluate("() => { const cy = document.getElementById('graph-test').tpGraph.cy;"
                          " return {zoom: cy.zoom(), pan: cy.pan()}; }")
    assert after == before  # the wheel does not zoom
    assert console_errors == []


def test_graph_defaults_stay_interactive(page, server, console_errors):
    page.goto(server + "/automata/module/1")
    g = render_in_page(page, {})
    assert g["interactive"] is True and g["zooming"] is True and g["panning"] is True and g["grabbable"] is True
    # the lab's circle layout: two states opposite each other on one circle
    p = g["positions"]
    assert p["q0"] != p["q1"]
    moved = drag_node(page, "q1")
    assert moved["q1"]["x"] > p["q1"]["x"] + 20  # a default graph can still be dragged
    # fixed positions alone keep the graph interactive
    g2 = render_in_page(page, {"positions": {"q0": {"x": 5, "y": 5}, "q1": {"x": 105, "y": 5}}})
    assert g2["positions"] == {"q0": {"x": 5, "y": 5}, "q1": {"x": 105, "y": 5}} and g2["grabbable"] is True
    assert console_errors == []


def test_editor_preview_graph_follows_the_table(page, server, console_errors):
    page.goto(server + "/automata/exercises?q=a1-01")
    card(page, "a1-01").locator(".open-editor").click()
    editor = page.locator("#dfa-editor-a1-01")
    box = editor.locator(".tp-graph--preview")
    expect(box.locator("canvas").first).to_be_attached()
    assert box.get_attribute("aria-hidden") == "true"
    graph = "el => ({counts: el.tpGraph.counts(), positions: el.tpGraph.positions(), interactive: el.tpGraph.interactive," \
            " grab: el.tpGraph.cy.nodes().some(n => n.grabbable()), zoom: el.tpGraph.cy.userZoomingEnabled()})"
    g = box.evaluate(graph)
    assert g["counts"] == {"states": 2, "transitions": 0}  # the default "q0, q1"
    assert g["interactive"] is False and g["grab"] is False and g["zoom"] is False
    before = g["positions"]

    editor.locator('select.dfa-target[data-from="q0"][data-symbol="1"]').select_option("q1")
    editor.get_by_label("מצב מקבל: q1").check()
    g = box.evaluate(graph)
    assert g["counts"] == {"states": 2, "transitions": 1} and g["positions"] == before
    assert box.evaluate("el => el.tpGraph.cy.$id('q1').hasClass('accept')") is True

    # a new state gets a place; the old ones do not move, and the selection survives
    editor.locator(".dfa-states").fill("q0, q1, q2")
    editor.locator(".dfa-apply").click()
    g = box.evaluate(graph)
    assert g["counts"]["states"] == 3
    assert {k: g["positions"][k] for k in ("q0", "q1")} == before
    assert g["positions"]["q2"] not in before.values()

    # the check still sends the table's automaton, as before
    editor.locator(".dfa-check").click()
    expect(editor.locator(".tp-dfa-result")).to_contain_text("❌")
    assert console_errors == []


def test_editor_preview_on_unit_page_tab(page, server, console_errors):
    # editors built in a detached card are drawn once the tab is shown
    page.goto(server + "/automata/module/1")
    page.locator('.tp-tab[data-tab="exercises"]').click()
    box = page.locator("#dfa-editor-a1-03 .tp-graph--preview")
    expect(box.locator("canvas").first).to_be_attached()
    page.wait_for_function("() => document.querySelector('#dfa-editor-a1-03 .tp-graph--preview').tpGraph")
    assert box.evaluate("el => el.tpGraph.counts().states") >= 1
    assert box.evaluate("el => el.tpGraph.interactive") is False
    assert console_errors == []


# ---------------- learning experience: progress bar, exercise status, feedback, loading ----------------

def unit_checkable(unit):
    m = json.loads((TRACK / f"module-{unit}" / "module.json").read_text(encoding="utf-8"))
    return [ex["id"] for ex in m["exercises"] if ex.get("automaton_check")]


def solve_a1_01(editor):
    editor.locator(".dfa-states").fill("s, yes")
    editor.locator(".dfa-apply").click()
    editor.get_by_label("מצב מקבל: yes").check()
    editor.locator('select.dfa-target[data-from="s"][data-symbol="1"]').select_option("yes")
    editor.locator('select.dfa-target[data-from="yes"][data-symbol="0"]').select_option("yes")
    editor.locator('select.dfa-target[data-from="yes"][data-symbol="1"]').select_option("yes")
    editor.locator(".dfa-check").click()


def test_progress_bar_and_exercise_status(page, server, console_errors):
    page.goto(server + "/automata/module/1")
    progress = page.locator("#module-progress")
    bar = progress.get_by_role("progressbar")
    expect(bar).to_have_attribute("aria-valuenow", "25")  # the theory tab is open
    expect(page.locator("#tab-content")).not_to_have_attribute("aria-busy", "true")
    expect(progress.locator('[data-step="theory"]')).to_have_class(re.compile("is-done"))
    page.locator('.tp-tab[data-tab="examples"]').click()
    expect(bar).to_have_attribute("aria-valuenow", "50")

    page.locator('.tp-tab[data-tab="exercises"]').click()
    n = len(unit_checkable(1))
    expect(progress.locator('[data-step="exercises"]')).to_have_text(f"○ תרגילים 0/{n}")
    ex = page.locator("#ex-a1-01")
    status = ex.locator(".tp-status-badge")
    expect(status).to_have_text("טרם התחיל")
    expect(ex.locator(".tp-solved-badge")).to_be_hidden()
    # a wrong answer: "in progress", red feedback, nothing solved yet
    editor = page.locator("#dfa-editor-a1-01")
    editor.locator(".dfa-check").click()
    result = editor.locator(".tp-dfa-result")
    expect(result).to_have_class("tp-dfa-result is-wrong")
    expect(status).to_have_text("בתהליך")
    expect(ex).to_have_attribute("data-status", "started")
    expect(bar).to_have_attribute("aria-valuenow", "50")
    # solved: green feedback, the solved badge replaces the status, the bar moves
    solve_a1_01(editor)
    expect(result).to_have_class("tp-dfa-result is-correct")
    expect(ex.locator(".tp-solved-badge")).to_be_visible()
    expect(status).to_be_hidden()
    expect(ex).to_have_attribute("data-status", "solved")
    expect(progress.locator('[data-step="exercises"]')).to_have_text(f"◐ תרגילים 1/{n}")
    expect(bar).to_have_attribute("aria-valuenow", str(round(100 * (2 + 1 / n) / 4)))
    # kept in this browser
    page.reload()
    expect(page.locator("#ex-a1-01")).to_have_attribute("data-status", "solved")
    # unchanged: in a unit, the exercises step counts solved exercises, not the open tab
    expect(page.locator("#module-progress").get_by_role("progressbar")).to_have_attribute(
        "aria-valuenow", str(round(100 * (2 + 1 / n) / 4)))
    assert console_errors == []


def test_exercise_status_on_exercises_page(page, server, console_errors):
    page.goto(server + "/automata/exercises?q=a1-01")
    card(page, "a1-01").locator(".open-editor").click()
    expect(card(page, "a1-01").locator(".tp-status-badge")).to_have_text("טרם התחיל")
    solve_a1_01(page.locator("#dfa-editor-a1-01"))
    expect(card(page, "a1-01")).to_have_attribute("data-status", "solved")
    # exercises without a checker get no status badge
    no_check = next(ex["id"] for ex in ALL if not ex.get("automaton_check"))
    page.goto(server + f"/automata/exercises?q={no_check}")
    expect(card(page, no_check)).to_be_visible()
    assert card(page, no_check).locator(".tp-status-badge").count() == 0
    assert console_errors == []


def test_module_load_error_state(page, server, console_errors):
    # an unknown unit is now the server's 404 page (tests/e2e/test_qa_fixes.py); the client-side
    # error state is still there for a unit whose JSON fails to load
    page.route("**/static/content/automata/module-1/module.json*", lambda route: route.fulfill(status=404, body="not found"))
    page.goto(server + "/automata/module/1")
    error = page.locator("#tab-content .tp-error")
    expect(error).to_be_visible()
    expect(error).to_have_attribute("role", "alert")
    expect(page.locator("#module-title")).to_have_text("המודול לא נטען")
    expect(page.locator("#tab-content")).not_to_have_attribute("aria-busy", "true")
    expect(page.locator("#module-progress")).to_be_hidden()
    # the 404 of module.json and the logged load error are the expected outcome here
    assert [e for e in console_errors if "404" not in e and "load error" not in e] == []


# ---------------- one graph style everywhere: start ring + entry arrow, legend, zoom cap, CSS colors ----------------

def test_graph_style_start_arrow_legend_and_zoom(page, server, console_errors):
    # the lab draws the entry arrow too (left-to-right layout, arrow left of the start state)
    page.goto(server + "/automaton")
    page.locator("#description").fill("מילים מעל {0,1} שמסתיימות ב-1")
    page.locator("#aiButton").click()
    page.wait_for_function("() => document.getElementById('diagram')?.tpGraph", timeout=30_000)
    graph = page.locator("#diagram")
    expect(graph.locator("canvas").first).to_be_attached()
    lab = graph.evaluate("""el => { const cy = el.tpGraph.cy, a = cy.$id('__start__'), s = cy.$('node.start');
        return {counts: el.tpGraph.counts(), start: s.map(n => n.id()), arrowLeft: a.position().x < s.position().x,
                sameRow: Math.abs(a.position().y - s.position().y) < 1, zoom: cy.zoom()}; }""")
    assert lab["counts"] == {"states": 2, "transitions": 4} and lab["start"] == ["q0"]
    assert lab["arrowLeft"] and lab["sameRow"] and lab["zoom"] <= 1.4 + 1e-9

    # units: legend under the graph, colors from the CSS tokens, zoom capped for small automata
    page.goto(server + "/automata/module/1")
    page.locator('.tp-tab[data-tab="examples"]').click()
    host = page.locator("#graph-a1-x1")
    expect(host.locator(".tp-graph-legend li")).to_have_text(
        ["מצב התחלה (חץ נכנס)", "מצב מקבל (טבעת ירוקה)", "המצב הנוכחי בסימולציה"])
    styles = host.locator(".tp-graph").evaluate("""el => { const cy = el.tpGraph.cy;
        return {node: cy.$id('q0').style('border-color'), accept: cy.$id('q1').style('border-color'), zoom: cy.zoom()}; }""")
    assert styles["node"] == "rgb(30,27,75)"  # --graph-start (#1e1b4b), the start ring
    assert styles["accept"] == "rgb(34,197,94)"  # --graph-accept
    assert styles["zoom"] <= 1.4 + 1e-9

    # a page can recolor every graph through the tokens
    page.evaluate("document.documentElement.style.setProperty('--graph-accept', '#ff0000')")
    page.locator('.tp-tab[data-tab="theory"]').click()
    page.locator('.tp-tab[data-tab="examples"]').click()
    accept = page.locator("#graph-a1-x1 .tp-graph").evaluate("el => el.tpGraph.cy.$id('q1').style('border-color')")
    assert accept == "rgb(255,0,0)"

    # the editor preview: legend without the simulation item, zoom capped after a resize
    page.goto(server + "/automata/exercises?q=a1-01")
    card(page, "a1-01").locator(".open-editor").click()
    editor = page.locator("#dfa-editor-a1-01")
    expect(editor.locator(".tp-graph-legend li")).to_have_count(2)
    page.set_viewport_size({"width": 1600, "height": 900})
    page.wait_for_timeout(300)
    assert editor.locator(".tp-graph--preview").evaluate("el => el.tpGraph.cy.zoom()") <= 1.4 + 1e-9
    assert console_errors == []
