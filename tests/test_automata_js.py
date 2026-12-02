"""Pure helpers of the automata track pages through Node: filtering, search, level filter, solved progress."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "static" / "js"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")


def run(body):
    script = (
        f"const X = require({json.dumps(str(JS / 'automata-exercise.js'))});"
        f"const H = require({json.dumps(str(JS / 'automata-home.js'))});"
        f"const P = require({json.dumps(str(JS / 'progress.js'))});"
        f"const out = (() => {{ {body} }})();"
        "process.stdout.write(JSON.stringify(out));"
    )
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


ITEMS = """[
  {unitId: 1, unitTitle: 'A1 · DFA', ex: {id: 'a1-01', kind: 'build', level: 'high_school', question: 'בנו DFA למילים שמתחילות ב-1'}},
  {unitId: 1, unitTitle: 'A1 · DFA', ex: {id: 'a1-09', kind: 'build', level: 'university', question: 'מספרים בינאריים <b>שמתחלקים</b> ב-3'}},
  {unitId: 2, unitTitle: 'A2 · NFA', ex: {id: 'a2-03', kind: 'proof', level: 'university', question: 'הוכיחו שבניית תת-הקבוצות נכונה'}},
  {unitId: 2, unitTitle: 'A2 · NFA', ex: {id: 'a2-01', kind: 'accept', level: 'high_school', question: 'האם המילה 0101 מתקבלת?'}},
]"""


def ids(filters):
    return run(f"return X.filterExercises({ITEMS}, {json.dumps(filters)}).map(i => i.ex.id);")


def test_filters():
    assert ids({}) == ["a1-01", "a1-09", "a2-03", "a2-01"]
    assert ids({"unit": "2"}) == ["a2-03", "a2-01"]
    assert ids({"level": "university"}) == ["a1-09", "a2-03"]
    assert ids({"kind": "build"}) == ["a1-01", "a1-09"]
    assert ids({"unit": "1", "level": "high_school", "kind": "build"}) == ["a1-01"]
    assert ids({"unit": "2", "kind": "build"}) == []


def test_search_text_unit_id_and_kind_label():
    assert ids({"query": "מתחלקים ב-3"}) == ["a1-09"]  # tags are ignored
    assert ids({"query": "  NFA  "}) == ["a2-03", "a2-01"]  # unit title, case-insensitive
    assert ids({"query": "a2-01"}) == ["a2-01"]
    assert ids({"query": "הוכחה"}) == ["a2-03"]  # kind label
    assert ids({"query": "0101 מתקבלת"}) == ["a2-01"]  # every word must match
    assert ids({"query": "zzz"}) == []


def test_kind_labels_cover_the_six_kinds():
    labels = run("return X.KIND_LABELS;")
    assert set(labels) == {"build", "accept", "find_language", "complete_table", "fix", "proof"}


def test_units_for_level():
    out = run("""
        const units = [
          {id: 1, levels: ['high_school', 'university'], exercises: {high_school: 8, university: 8}},
          {id: 2, levels: ['university'], exercises: {high_school: 0, university: 10}},
        ];
        return ['all', 'high_school', 'university'].map(l => H.unitsForLevel(units, l).map(u => u.id));
    """)
    assert out == [[1, 2], [1], [1, 2]]


def test_progress_text_and_solved_prefix():
    out = run("""
        const p = P.createProgress(P.memoryStorage());
        const unit = {id: 2};
        const empty = H.progressText(p, unit);
        p.markVisited('automata-2'); p.saveQuizScore('automata-2', 0, 7, 10);
        p.markSolved('a2-01'); p.markSolved('a2-04'); p.markSolved('a2-04'); p.markSolved('a1-01'); p.markSolved('a12-01');
        const p1 = P.createProgress(P.memoryStorage()); p1.markSolved('a2-02');
        return [empty, H.progressText(p, unit), H.progressText(p1, unit), p.isSolved('a2-04'), p.isSolved('a2-05'),
                p.solvedWithPrefix('a1-'), p.getLastTab('x'), p.setLastTab('x', 'lab'), p.getLastTab('x')];
    """)
    assert out == ["", "✓ נפתחה · שאלון 7/10 · 2 תרגילים נפתרו", "תרגיל אחד נפתר", True, False, 1, "theory", True, "lab"]


def test_split_formulas():
    script = (
        f"const F = require({json.dumps(str(JS / 'formula-dir.js'))});"
        "const cases = ['הקבוצה {p, q} מקבלת', 'δ(s,0) = dead   δ(s,1) = yes', 'ε (המילה הריקה)',"
        " 'תרגיל 1 – בנו DFA', 'L(A) = { w ∈ Σ* | δ*(q0, w) ∈ F }.',"
        " 'מ-{p,q} על 1: δ(p,1) ∪ δ(q,1) = {p,q}. הקבוצות', 'שימו לב (δ(q, a) = ∅) כאן', 'print(x)'];"
        "process.stdout.write(JSON.stringify(cases.map(c => F.splitFormulas(c))));"
    )
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    math = [[p["text"] for p in parts if p["math"]] for parts in out]
    assert math == [
        ["{p, q}"], ["δ(s,0) = dead   δ(s,1) = yes"], ["ε"], [], ["L(A) = { w ∈ Σ* | δ*(q0, w) ∈ F }"],
        ["{p,q}", "δ(p,1) ∪ δ(q,1) = {p,q}"], ["(δ(q, a) = ∅)"], [],
    ]
    # nothing is lost or reordered, and no formula contains Hebrew
    cases = ["הקבוצה {p, q} מקבלת", "δ(s,0) = dead   δ(s,1) = yes", "ε (המילה הריקה)", "תרגיל 1 – בנו DFA",
             "L(A) = { w ∈ Σ* | δ*(q0, w) ∈ F }.", "מ-{p,q} על 1: δ(p,1) ∪ δ(q,1) = {p,q}. הקבוצות",
             "שימו לב (δ(q, a) = ∅) כאן", "print(x)"]
    assert ["".join(p["text"] for p in parts) for parts in out] == cases
    assert not any(any("֐" <= ch <= "׿" for ch in t) for row in math for t in row)


def test_automaton_graph_helpers():
    script = (
        f"const G = require({json.dumps(str(JS / 'automaton-graph.js'))});"
        f"const V = require({json.dumps(str(JS / 'automaton-view.js'))});"
        "const dfa = {type: 'DFA', alphabet: ['0','1'], states: ['q0','q1'], start_state: 'q0', accept_states: ['q1'],"
        "             transitions: {q0: {'0': 'q0', '1': 'q1'}, q1: {'0': 'q0', '1': 'q1'}}};"
        "const nfa = {type: 'NFA', alphabet: ['0','1'], states: ['s','a','b','z'], start_state: 's', accept_states: ['b'],"
        "             transitions: {s: {'ε': ['a'], '1': ['s','b']}, a: {'0': ['a','b']}}};"
        "const els = G.toElements(dfa, {showStart: true});"
        "let cur = G.startSet(nfa); const st1 = G.step(nfa, cur, '1');"
        "const out = {"
        " ids: els.map(e => e.data.id), classes: els.map(e => e.classes || ''),"
        " counts: [G.countElements(dfa), G.countElements(nfa)],"
        " pos: G.ltrPositions(nfa), start: [...G.startSet(nfa)].sort(),"
        " step1: {states: [...st1.states].sort(), edges: st1.edges.sort()},"
        " acc: G.isAccepting(nfa, st1.states), dead: [...G.step(nfa, new Set(['b']), '0').states],"
        " describe: V.describe(nfa), set: V.setText(new Set(['b','s']), nfa.states),"
        "};"
        "process.stdout.write(JSON.stringify(out));"
    )
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    # same edge ids as the lab page always used: src_dst_symbol
    assert out["ids"] == ["q0", "q1", "q0_q0_0", "q0_q1_1", "q1_q0_0", "q1_q1_1", "__start__", "__start___edge"]
    # q0 is the start state (darker ring), q1 accepting
    assert out["classes"][:2] == ["start", "accept"] and out["classes"][-2:] == ["start-anchor", "start-edge"]
    assert out["counts"] == [{"states": 2, "transitions": 4}, {"states": 4, "transitions": 5}]
    # left to right: start in column 0, then BFS levels; the unreachable z after them
    pos = out["pos"]
    assert pos["s"]["x"] == 0 and pos["a"]["x"] == pos["b"]["x"] == 150 and pos["z"]["x"] == 300
    assert out["start"] == ["a", "s"]  # ε-closure
    # a has no move on 1; s -1-> {s, b}, and the ε-closure of s adds a again
    assert out["step1"] == {"states": ["a", "b", "s"], "edges": ["s_b_1", "s_s_1"]}
    assert out["acc"] is True and out["dead"] == []
    assert out["describe"] == "NFA עם 4 מצבים ו-5 מעברים, מעל האלפבית {0,1}. מצב התחלה: s. מצבים מקבלים: b."
    assert out["set"] == "{s, b}"


def test_automaton_graph_fixed_positions_and_read_only():
    script = (
        f"const G = require({json.dumps(str(JS / 'automaton-graph.js'))});"
        "const dfa = {type: 'DFA', alphabet: ['0','1'], states: ['q0','q1','q2'], start_state: 'q0', accept_states: ['q1'],"
        "             transitions: {q0: {'0': 'q0', '1': 'q1'}, q1: {'0': 'q2', '1': 'q1'}, q2: {'0': 'q2', '1': 'q2'}}};"
        "const strip = o => { const c = Object.assign({}, o); delete c.elements; delete c.style; return c; };"
        "const out = {"
        " lab: strip(G.graphOptions(dfa)),"
        " ltr: G.graphOptions(dfa, {layout: 'ltr'}).layout,"
        " fixed: G.graphOptions(dfa, {positions: {q0: {x: 10, y: 20}, q1: {x: 300, y: -40}, q9: {x: 1, y: 1},"
        "                                          q2: {x: 'bad', y: 0}}}).layout,"
        " ro: strip(G.graphOptions(dfa, {interactive: false})),"
        " sameElements: JSON.stringify(G.graphOptions(dfa, {interactive: false, positions: {}}).elements)"
        "               === JSON.stringify(G.graphOptions(dfa).elements),"
        "};"
        "process.stdout.write(JSON.stringify(out));"
    )
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    # defaults = what the lab always got: circle layout and no interaction flags (Cytoscape's own)
    assert out["lab"] == {"layout": {"name": "circle"}}
    assert out["ltr"]["name"] == "preset" and out["ltr"]["positions"]["q0"] == {"x": 0, "y": 0}
    fixed = out["fixed"]
    assert fixed["name"] == "preset"
    assert fixed["positions"]["q0"] == {"x": 10, "y": 20} and fixed["positions"]["q1"] == {"x": 300, "y": -40}
    assert fixed["positions"]["q2"] == out["ltr"]["positions"]["q2"]  # invalid value -> the ltr place
    assert fixed["positions"]["__start__"] == {"x": -70, "y": 20}  # entry arrow left of the fixed start
    assert out["ro"] == {"layout": {"name": "circle"}, "userZoomingEnabled": False, "userPanningEnabled": False,
                         "boxSelectionEnabled": False, "autoungrabify": True, "autounselectify": True}
    assert out["sameElements"] is True


def test_module_progress_and_exercise_status():
    out = run("""
        let t = 0;
        const p = P.createProgress(P.memoryStorage(), () => ++t);
        const ids = ['a1-01', 'a1-02', 'a1-03', 'a1-04'];
        const empty = p.moduleProgress('automata-1', {exerciseIds: ids});
        p.markTabSeen('automata-1', 'theory'); p.markTabSeen('automata-1', 'theory'); p.markTabSeen('automata-1', 'nope');
        p.markStarted('a1-02'); p.markStarted('a1-01'); p.markSolved('a1-01');
        p.saveQuizScore('automata-1', 0, 6, 10); p.saveQuizScore('automata-1', 1, 9, 10);
        const mid = p.moduleProgress('automata-1', {exerciseIds: ids});
        // python module: no checkable exercises -> the exercises step is "tab opened"
        p.markTabSeen('3', 'exercises'); p.markTabSeen('3', 'examples');
        const py = p.moduleProgress('3');
        // data saved before this version (no seen / started) still loads
        const old = P.memoryStorage();
        old.setItem(P.KEY, JSON.stringify({visited: {'1': 1}, quizzes: {}, lastTab: {}, solved: {'a2-01': 5}}));
        const q = P.createProgress(old);
        return {empty, mid, py, seen: p.seenTabs('automata-1'),
                status: ['a1-01', 'a1-02', 'a1-03'].map(id => p.exerciseStatus(id)),
                old: [q.exerciseStatus('a2-01'), q.seenTabs('1'), q.moduleProgress('1').percent, q.markTabSeen('1', 'quiz'), q.seenTabs('1')]};
    """)
    assert out["empty"] == {"percent": 0, "steps": [
        {"id": "theory", "value": 0}, {"id": "examples", "value": 0},
        {"id": "exercises", "value": 0, "done": 0, "total": 4}, {"id": "quiz", "value": 0}]}
    assert out["mid"]["steps"] == [
        {"id": "theory", "value": 1}, {"id": "examples", "value": 0},
        {"id": "exercises", "value": 0.25, "done": 1, "total": 4}, {"id": "quiz", "value": 0.9, "done": 9, "total": 10}]
    assert out["mid"]["percent"] == 54  # (1 + 0 + 0.25 + 0.9) / 4
    assert out["py"]["percent"] == 50 and out["py"]["steps"][2] == {"id": "exercises", "value": 1}
    assert out["seen"] == ["theory"]
    assert out["status"] == ["solved", "started", "new"]
    assert out["old"] == ["solved", [], 0, True, ["quiz"]]


def node_json(script):
    res = subprocess.run([NODE, "-e", script + ";process.stdout.write(JSON.stringify(out));"],
                         capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_graph_palette_from_css_variables():
    out = node_json(
        f"const G = require({json.dumps(str(JS / 'automaton-graph.js'))});"
        "const vars = {'--graph-node': ' #123456 ', '--graph-accept': '', '--graph-start': '#000'};"
        "const c = G.paletteFrom(n => vars[n]);"
        "const style = sel => G.styleFor(c).find(r => r.selector === sel).style;"
        "const both = G.toElements({states: ['s'], start_state: 's', accept_states: ['s'], transitions: {}})[0].classes;"
        "const out = {c, node: style('node')['background-color'], start: style('node.start')['border-color'],"
        " edge: style('edge.start-edge')['line-color'],"
        " same: JSON.stringify(G.styleFor(G.paletteFrom(null))) === JSON.stringify(G.STYLE), both}"
    )
    assert out["node"] == "#123456"  # trimmed CSS value wins
    assert out["c"]["accept"] == "#22c55e"  # empty value keeps the default
    assert out["start"] == "#000" and out["edge"] == "#000"  # start ring and entry arrow share a color
    assert out["same"] is True  # no CSS -> the original look
    assert out["both"] == "start accept"


HIGHLIGHT_CASES = [
    'def f(x):  # הערה "לא"\n    return print("שלום # לא הערה", 3.5, x) if x else None',
    "s = '''a\nb'''\nt = f'{x}' + r\"\d\"",
    'print("לא נסגר',
    "",
    "מספר = 12e3 # 7",
]


def test_python_highlighter_keeps_the_text():
    out = node_json(
        f"const H = require({json.dumps(str(JS / 'code-highlight.js'))});"
        f"const cases = {json.dumps(HIGHLIGHT_CASES)};"
        "const out = cases.map(c => { const t = H.tokenize(c);"
        " return {text: t.map(x => x.text).join(''), marked: t.filter(x => x.cls).map(x => [x.cls, x.text])}; })"
    )
    assert [c["text"] for c in out] == HIGHLIGHT_CASES  # nothing lost, added or reordered
    assert out[0]["marked"] == [
        ["keyword", "def"], ["comment", '# הערה "לא"'], ["keyword", "return"], ["builtin", "print"],
        ["string", '"שלום # לא הערה"'], ["number", "3.5"], ["keyword", "if"], ["keyword", "else"], ["keyword", "None"]]
    assert [m[0] for m in out[1]["marked"]] == ["string", "string", "string"]  # ''' ''', f'', r""
    assert out[2]["marked"] == [["builtin", "print"], ["string", '"לא נסגר']]  # an unclosed string ends the line
    assert out[3]["marked"] == []
    assert out[4]["marked"] == [["number", "12e3"], ["comment", "# 7"]]


def test_home_helpers():
    out = node_json(
        f"const P = require({json.dumps(str(JS / 'progress.js'))});"
        f"const Home = require({json.dumps(str(JS / 'home.js'))});"
        "let t = 0; const p = P.createProgress(P.memoryStorage(), () => ++t);"
        "const none = p.lastVisited();"
        "p.markVisited('3'); p.markVisited('automata-2'); p.markVisited('3');"
        "p.markTabSeen('3', 'theory'); p.markTabSeen('3', 'examples');"
        "p.markTabSeen('automata-2', 'theory'); p.markSolved('a2-01');"
        "const out = {none, last: p.lastVisited(),"
        " urls: ['3', 'automata-2', 'x', '', 'automata-', '12'].map(Home.moduleUrlFromKey),"
        " py: Home.trackPercent(p, [{key: '1'}, {key: '3'}]),"
        " au: Home.trackPercent(p, [{key: 'automata-1'}, {key: 'automata-2', exerciseIds: ['a2-01', 'a2-02']}]),"
        " empty: Home.trackPercent(p, []), opened: Home.openedCount(p, ['1', '3', 'automata-2'])}"
    )
    assert out["none"] is None
    assert out["last"] == {"key": "3", "at": 3}  # opened again last
    assert out["urls"] == ["/module/3", "/automata/module/2", None, None, None, "/module/12"]
    assert out["py"] == 25  # module 3 at 50%, module 1 at 0%
    assert out["au"] == round((0 + round(100 * (1 + 0.5) / 4)) / 2)
    assert out["empty"] == 0 and out["opened"] == 2
