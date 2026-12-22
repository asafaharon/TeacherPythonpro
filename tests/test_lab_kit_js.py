"""The shared lab kit and the four labs' pure helpers, through Node (static/js/lab-*.js, nfa-lab.js)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from services.dfa_presets import DFA_PRESETS
from services.pda_lab import PDA_PRESETS
from services.pda_lab import steps as pda_steps
from services.tm_language_library import get_language
from services.tm_simulator import init_config, run_tm, snapshot_window

JS = Path(__file__).resolve().parent.parent / "static" / "js"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")


def run(body):
    req = lambda name: f"require({json.dumps(str(JS / name))})"
    script = (f"const K = {req('lab-kit.js')}; const D = {req('lab-dfa.js')}; const T = {req('lab-tm.js')}; "
              f"const P = {req('lab-pda.js')}; const N = {req('nfa-lab.js')};"
              f"process.stdout.write(JSON.stringify((() => {{ {body} }})()));")
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


# ---------------- the kit ----------------

def test_word_rules_and_alphabet():
    out = run("return [K.normalizeWord(' ε '), K.normalizeWord('aεb'), K.badSymbol('abca', ['a','b']), "
              "K.badSymbol('', ['a']), K.badSymbol('ab', ['a','b']), K.alphabetText(['0','1'])];")
    assert out == ["", "ab", "c", None, None, "{0,1}"]


def test_verdict_text_is_hebrew_and_names_the_empty_word():
    out = run("return [K.verdictText('', true), K.verdictText('ab', false, 'סיבה.')];")
    assert out == ["✔ המילה ε (המילה הריקה) מתקבלת.", "✘ המילה ab נדחית. סיבה."]


def test_manual_stepping_moves_stay_in_range():
    out = run("return [K.move(2, 5, 'next'), K.move(5, 5, 'next'), K.move(0, 5, 'prev'), K.move(3, 5, 'prev'), "
              "K.move(3, 5, 'reset'), K.move(1, 5, 'end')];")
    assert out == [3, 5, 0, 2, 0, 5]


# ---------------- DFA ----------------

def test_dfa_frames_accept_reject_and_trap():
    dfa = json.dumps(next(p["automaton"] for p in DFA_PRESETS if p["id"] == "aaa-then-b"))
    out = run(f"const d = {dfa}; return ['aaab', 'aaaba', 'ab', ''].map(w => D.dfaFrames(d, w));")
    acc, rej, trap, empty = out
    assert acc["accepted"] and [f["current"] for f in acc["frames"]] == ["s0", "s1", "s2", "s3", "s4"]
    assert acc["frames"][4]["highlight"] == {"states": ["s4"], "edges": ["s3_s4_b"]}
    assert not rej["accepted"] and rej["frames"][-1]["highlight"]["states"] == ["s3"]
    # the final highlight is the real final state; a trap highlights nothing and says so
    assert not trap["accepted"] and trap["stuck"] and trap["frames"][-1]["highlight"]["states"] == []
    assert "בור" in trap["frames"][-1]["text"]
    assert len(empty["frames"]) == 1 and not empty["accepted"]


def test_dfa_ai_warnings():
    out = run("return D.aiWarnings({warnings: [{type: 'false_reject', word: ''}, {type: 'false_accept', word: 'ab'}], note: 'הערה'});")
    assert out == ["המילה ε (המילה הריקה) הייתה אמורה להתקבל, אבל האוטומט דוחה אותה.",
                   'המילה "ab" הייתה אמורה להידחות, אבל האוטומט מקבל אותה.', "הערה"]


# ---------------- NFA ----------------

def test_nfa_frames_follow_the_server_run(client):
    from services.nfa_lab import preset, simulate, validate_nfa
    run_json = json.dumps(simulate(validate_nfa(preset("a-star-b-star")["automaton"]), "ba"))
    frames = run(f"return N.framesFromRun({run_json});")
    assert [f["current"] for f in frames] == ["{x, y}", "{y}", "∅"]
    assert frames[-1]["highlight"]["states"] == []  # the empty set: nothing is highlighted


# ---------------- PDA ----------------

def test_pda_frames_from_the_steps_path():
    pda = PDA_PRESETS[0]["pda"]
    res = json.dumps(pda_steps(pda, "ab"))
    out = run(f"return P.pdaFrames({json.dumps(pda)}, {res});")
    assert out["accepted"] and [f["after"] for f in out["frames"]] == ["q0", "q0", "q1", "q1", "q2"]
    assert out["frames"][1]["highlight"]["edges"] == ["e0"] and out["frames"][1]["detail"] == "AZ"
    assert "מסלול מקבל" in out["summary"]
    rej = run(f"return P.pdaFrames({json.dumps(pda)}, {json.dumps(pda_steps(pda, 'ba'))});")
    assert not rej["accepted"] and "תמיד המעבר הראשון" in rej["summary"]


def test_pda_labels():
    out = run("return [P.transitionLabel({read: '', pop: 'Z', push: ['A', 'Z']}), P.edgeKind({read: 'a', pop: '', push: ['A']}), P.stackText(['Z', 'A'])];")
    assert out == ["ε, Z → AZ", "push_only", "AZ"]


# ---------------- TM ----------------

def _tm_frames(word, cap=600, spec=None):
    spec = spec or get_language("astar").spec
    cfg = init_config(word, spec["blank"], spec["start_state"])
    init = {"config": cfg, "window": snapshot_window(cfg["tape"], cfg["head"], spec["blank"], 3)}
    res = run_tm(spec, word, max_steps=cap, window_radius=3)
    return run(f"const s = {json.dumps(spec)}; const g = T.graphOf(s); "
               f"return T.tmFrames(s, {json.dumps(init)}, {json.dumps(res)}, {cap}, g.edgeId);")


def test_tm_frames_accept_reject_and_final_highlight():
    acc = _tm_frames("aa")
    assert acc["accepted"] and acc["frames"][-1]["highlight"]["states"] == ["qa"]
    assert acc["frames"][1]["transition"] == "δ(q0, a) = (q0, a, R)" and "[" in acc["frames"][1]["detail"]
    rej = _tm_frames("ab")
    assert not rej["accepted"] and rej["frames"][-1]["highlight"]["states"] == ["qr"]
    empty = _tm_frames("")
    assert empty["accepted"] and len(empty["frames"]) == 2


def test_tm_that_does_not_halt_gets_its_own_verdict():
    spec = {"type": "TM", "states": ["q0", "qa"], "input_alphabet": ["a"], "tape_alphabet": ["a", "_"], "blank": "_",
            "start_state": "q0", "accept_states": ["qa"], "reject_states": [],
            "transitions": [{"from": "q0", "read": "a", "to": "q0", "write": "a", "move": "S"}]}
    out = _tm_frames("a", cap=20, spec=spec)
    assert out["verdict"].startswith("⏹ המכונה לא עצרה תוך 20 צעדים") and len(out["frames"]) == 21


def test_tm_graph_merges_parallel_arrows_and_spec_from_form():
    out = run("const g = T.graphOf({states: ['p', 'q'], start_state: 'p', accept_states: ['q'], input_alphabet: ['a'],"
              " transitions: [{from: 'p', to: 'q', read: 'a', write: 'b', move: 'R'}, {from: 'p', to: 'q', read: 'b', write: 'b', move: 'L'}]});"
              " return [g.automaton.transitions, g.edgeId('p', 'q'), T.specFromForm({states: 'p', start: 'p', accept: 'q', reject: '',"
              " input_alphabet: 'a', blank: '', rows: [{from: 'p', read: 'a', write: '', move: 'R', to: 'q'}, {from: '', read: '', write: '', move: 'R', to: ''}]})];")
    transitions, edge, spec = out
    assert transitions == {"p": {"a→b, R\nb→b, L": "q"}} and edge == "p_q_a→b, R\nb→b, L"
    assert spec["states"] == ["p"]  # only the listed states: a typo in a transition is reported by the server
    assert spec["tape_alphabet"] == ["a", "_"] and spec["blank"] == "_"
    assert spec["transitions"] == [{"from": "p", "read": "a", "write": "a", "move": "R", "to": "q"}]


def test_the_same_status_and_preset_lines_in_every_lab():
    out = run("return [K.aiStatusText('DFA', true), K.aiStatusText('NFA', false), "
              "K.aiStatusText('מכונת טיורינג', false, {feminine: true}), K.presetInfoText('x')];")
    assert out == ["✔ נוצר DFA ונטען לעורך.", "⚠️ נוצר NFA, אבל הוא דורש בדיקה.",
                   "⚠️ נוצרה מכונת טיורינג, אבל היא דורשת בדיקה.", 'נטענה הדוגמה: x. אפשר לערוך אותה בלשונית "עריכה ידנית".']


def test_a_word_from_the_old_alphabet_is_cleared():
    out = run("const f = (v, a) => { const i = {value: v}; K.keepWordFor(i, a); return i.value; };"
              " return [f('0110', ['a', 'b']), f('abba', ['a', 'b']), f('', ['a']), f('ε', ['a'])];")
    assert out == ["", "abba", "", "ε"]


@pytest.mark.parametrize("module, name", [("services.dfa_presets", "DFA_PRESETS"), ("services.nfa_lab", "PRESETS")])
def test_every_ready_example_opens_with_a_word_it_accepts(module, name):
    import importlib
    from services.dfa_check import accepts
    for p in getattr(importlib.import_module(module), name):
        a = p["automaton"]
        assert set(p["sample"]) <= set(a["alphabet"]) and accepts(a, p["sample"]), p["id"]


# ---------------- the diagram (automaton-graph.js): readable in the DFA and NFA labs ----------------

def graph_js(body):
    script = (f"const G = require({json.dumps(str(JS / 'automaton-graph.js'))});"
              f"process.stdout.write(JSON.stringify((() => {{ {body} }})()));")
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


NFA_JS = "{states: ['p', 'q'], start_state: 'p', accept_states: ['q'], transitions: {p: {'0': ['p'], '1': ['p', 'q'], 'ε': ['q']}}}"


def test_merged_arrows_keep_every_transition_and_epsilon_stays_apart():
    edges = graph_js(f"return G.toElements({NFA_JS}, {{merge: true}}).filter(e => e.data.source)"
                     ".map(e => [e.data.id, e.data.label, e.classes, e.data.members]);")
    assert edges == [["p_p_0|p_p_1", "0, 1", "", ["p_p_0", "p_p_1"]],  # one self-loop, one label
                     ["p_q_1", "1", "", ["p_q_1"]],
                     ["p_q_ε", "ε", "epsilon", ["p_q_ε"]]]          # ε is its own dashed arrow


def test_without_merge_epsilon_arrows_are_marked_too():
    classes = graph_js(f"return G.toElements({NFA_JS}).filter(e => e.data.source).map(e => [e.data.id, e.classes]);")
    assert ["p_q_ε", "epsilon"] in classes and ["p_p_0", ""] in classes


def test_epsilon_is_dashed_in_its_own_color():
    rule = graph_js("return G.styleFor(G.PALETTE).find(r => r.selector === 'edge.epsilon').style;")
    assert rule["line-style"] == "dashed" and rule["line-color"] == "#c2410c"


def test_box_height_follows_the_rows_and_wide_nodes_fit_set_names():
    out = graph_js("return [G.fitHeightFor(1), G.fitHeightFor(2), G.fitHeightFor(9), "
                   "G.nodeWidthFor('q0'), G.nodeWidthFor('{a0, a1, b1}') > 100];")
    assert out == [215, 320, 440, 50, True]


# ---------------- queue 3: the table editor never drops a transition silently ----------------

def editor_js(body):
    script = (f"const E = require({json.dumps(str(JS / 'dfa-editor.js'))});"
              f"process.stdout.write(JSON.stringify((() => {{ {body} }})()));")
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_unknown_states_in_nfa_cells_are_named():
    out = editor_js("const m = {states: ['p', 'q'], transitions: {p: {'0': 'p zz', 'ε': 'q'}, q: {'1': 'x, p'}}};"
                    " return [E.unknownTargets(m), E.problemText(E.unknownTargets(m), [])];")
    unknown, text = out
    assert unknown == [{"from": "p", "symbol": "0", "missing": ["zz"]}, {"from": "q", "symbol": "1", "missing": ["x"]}]
    assert "בתא של p עם 0 כתוב מצב שלא קיים: zz." in text and "בתא של q עם 1" in text


def test_transitions_into_a_removed_state_are_reported():
    out = editor_js("const m = {states: ['q0', 'q1'], transitions: {q0: {'0': 'q0', '1': 'q2'}, q1: {'0': ''}}};"
                    " const d = E.danglingTargets(m); return [d, E.problemText([], d), E.problemText([], [])];")
    dangling, text, empty = out
    assert dangling == [{"from": "q0", "symbol": "1", "to": "q2"}]
    assert text == "המעברים האלה הפנו למצב שהוסר מהרשימה, ולכן נמחקו: δ(q0, 1) = q2."
    assert empty == ""
