"""services/dfa_check.py (DFA and NFA checking) and the /automata routes."""
import copy
import json
import random
import shutil
import subprocess
from pathlib import Path

import pytest

from services.dfa_check import (
    DfaCheckError, accepts, check_exercise, epsilon_closure, first_difference, separating_word,
    validate_student, validate_student_dfa, words_up_to,
)
import services.dfa_check as dfa_check

ROOT = Path(__file__).resolve().parent.parent
B = ["0", "1"]

STARTS_WITH_1 = {  # pilot exercise 1, as a student would build it
    "states": ["s", "yes", "dead"], "start_state": "s", "accept_states": ["yes"],
    "transitions": {"s": {"0": "dead", "1": "yes"}, "yes": {"0": "yes", "1": "yes"}, "dead": {"0": "dead", "1": "dead"}},
}


# ---------------- core ----------------

def test_words_up_to_is_shortlex():
    assert list(words_up_to(B, 2)) == ["", "0", "1", "00", "01", "10", "11"]


def test_missing_transition_rejects():
    d = {"states": ["a"], "start_state": "a", "accept_states": ["a"], "transitions": {}}
    assert accepts(d, "") is True and accepts(d, "0") is False


def test_first_difference_is_shortest():
    accept_all = {"states": ["a"], "start_state": "a", "accept_states": ["a"],
                  "transitions": {"a": {"0": "a", "1": "a"}}}
    assert first_difference(accept_all, STARTS_WITH_1, B, 8) == {"word": "", "expected": "reject"}
    assert first_difference(STARTS_WITH_1, STARTS_WITH_1, B, 8) is None


@pytest.mark.parametrize("mutate, message", [
    (lambda d: d.update(states=[]), "לפחות מצב אחד"),
    (lambda d: d.update(states=["a", "a"]), "אותו שם"),
    (lambda d: d.update(states=[""]), "שם מצב לא תקין"),
    (lambda d: d.update(states=[f"q{i}" for i in range(21)]), "עד 20"),
    (lambda d: d.update(start_state="ghost"), "מצב התחלה"),
    (lambda d: d.update(accept_states=["ghost"]), "מצב מקבל"),
    (lambda d: d["transitions"].update(ghost={"0": "s"}), "ממצב שלא הוגדר"),
    (lambda d: d["transitions"]["s"].update({"2": "s"}), "לא שייך לאלפבית"),
    (lambda d: d["transitions"]["s"].update({"0": "ghost"}), "למצב שלא הוגדר"),
])
def test_validation_messages_in_hebrew(mutate, message):
    d = copy.deepcopy(STARTS_WITH_1)
    mutate(d)
    with pytest.raises(DfaCheckError, match=message):
        validate_student_dfa(d, B)


def test_empty_select_is_ignored():
    d = copy.deepcopy(STARTS_WITH_1)
    d["transitions"]["dead"] = {"0": "", "1": None}
    assert validate_student_dfa(d, B)["transitions"].get("dead") is None


def test_check_exercise_correct_and_wrong():
    assert check_exercise(1, "a1-01", STARTS_WITH_1) == {"correct": True, "method": "equivalence", "counterexample": None}
    wrong = copy.deepcopy(STARTS_WITH_1)
    wrong["accept_states"] = ["yes", "s"]
    assert check_exercise(1, "a1-01", wrong)["counterexample"] == {"word": "", "expected": "reject"}


def test_check_exercise_unknown():
    with pytest.raises(LookupError):
        check_exercise(99, "a1-01", STARTS_WITH_1)
    with pytest.raises(LookupError):
        check_exercise(1, "no-such-id", STARTS_WITH_1)


# ---------------- NFA ----------------

# words over {0,1} whose second-to-last symbol is 1: guess the position, then read one more symbol
SECOND_LAST_1 = {
    "states": ["p", "q", "r"], "start_state": "p", "accept_states": ["r"],
    "transitions": {"p": {"0": ["p"], "1": ["p", "q"]}, "q": {"0": ["r"], "1": ["r"]}},
}
# ε-NFA for (ends with 0) ∪ (odd length), built from two machines joined by ε moves
UNION_EPS = {
    "states": ["s", "a0", "a1", "b0", "b1"], "start_state": "s", "accept_states": ["a1", "b1"],
    "transitions": {
        "s": {"ε": ["a0", "b0"]},
        "a0": {"0": ["a0", "a1"], "1": ["a0"]},
        "b0": {"0": ["b1"], "1": ["b1"]}, "b1": {"0": ["b0"], "1": ["b0"]},
    },
}


def test_nfa_acceptance_matches_definition():
    for w in words_up_to(B, 7):
        assert accepts(SECOND_LAST_1, w) == (len(w) >= 2 and w[-2] == "1"), w
        assert accepts(UNION_EPS, w) == (w.endswith("0") or len(w) % 2 == 1), w


def test_epsilon_closure():
    assert epsilon_closure(UNION_EPS, ["s"]) == {"s", "a0", "b0"}
    chain = {"states": ["x", "y", "z"], "start_state": "x", "accept_states": ["z"],
             "transitions": {"x": {"ε": ["y"]}, "y": {"ε": "z"}}}
    assert epsilon_closure(chain, ["x"]) == {"x", "y", "z"} and accepts(chain, "")


def test_dfa_and_nfa_compared():
    dfa = {"states": ["e", "o"], "start_state": "e", "accept_states": ["o"],
           "transitions": {"e": {"0": "o", "1": "o"}, "o": {"0": "e", "1": "e"}}}  # odd length
    nfa = {"states": ["e", "o"], "start_state": "e", "accept_states": ["o"],
           "transitions": {"e": {"0": ["o"], "1": ["o"]}, "o": {"0": ["e"], "1": ["e"]}}}
    assert first_difference(nfa, dfa, B, 8) is None
    assert first_difference(SECOND_LAST_1, dfa, B, 8) == {"word": "0", "expected": "accept"}


def test_validate_student_nfa():
    clean = validate_student(SECOND_LAST_1, B, "NFA")
    assert clean["transitions"]["p"]["1"] == ["p", "q"]
    with_eps = validate_student(UNION_EPS, B, "NFA", epsilon=True)
    assert with_eps["transitions"]["s"]["ε"] == ["a0", "b0"]
    with pytest.raises(DfaCheckError, match="אין מעברי ε"):
        validate_student(UNION_EPS, B, "NFA", epsilon=False)
    bad = copy.deepcopy(SECOND_LAST_1)
    bad["transitions"]["q"]["0"] = ["r", "ghost"]
    with pytest.raises(DfaCheckError, match="למצב שלא הוגדר"):
        validate_student(bad, B, "NFA")
    with pytest.raises(DfaCheckError, match="לכל היותר מעבר אחד"):
        validate_student(SECOND_LAST_1, B, "DFA")
    dup = copy.deepcopy(SECOND_LAST_1)
    dup["transitions"]["p"]["0"] = ["p", "p"]
    assert validate_student(dup, B, "NFA")["transitions"]["p"]["0"] == ["p"]


# ---------------- full equivalence ----------------

def mod_k(k, accept=(0,)):
    """DFA over {0,1} counting the length mod k."""
    return {"states": [f"r{i}" for i in range(k)], "start_state": "r0", "accept_states": [f"r{i}" for i in accept],
            "transitions": {f"r{i}": {"0": f"r{(i + 1) % k}", "1": f"r{(i + 1) % k}"} for i in range(k)}}


def test_equivalent_machines_with_different_structure():
    # even length: 2 states vs 4 states (length mod 4 in {0, 2}) vs an NFA
    nfa = {"states": ["a", "b"], "start_state": "a", "accept_states": ["a"],
           "transitions": {"a": {"0": ["b"], "1": ["b"]}, "b": {"0": ["a"], "1": ["a"]}}}
    assert separating_word(mod_k(4, (0, 2)), mod_k(2), B) is None
    assert separating_word(nfa, mod_k(2), B) is None
    # implicit trap (missing transitions) vs an explicit dead state
    partial = copy.deepcopy(STARTS_WITH_1)
    del partial["transitions"]["dead"]
    partial["transitions"]["s"] = {"1": "yes"}
    assert separating_word(partial, STARTS_WITH_1, B) is None


def test_separating_word_can_be_longer_than_8():
    """Length divisible by 10 vs by 5: they first differ on a word of length 5, then 10 vs 15 ..."""
    assert separating_word(mod_k(10), mod_k(5), B) == {"word": "00000", "expected": "accept"}
    # all words vs "all words except those of length 11": the old length-8 check said "equal"
    all_but_11 = {"states": [f"r{i}" for i in range(13)], "start_state": "r0",
                  "accept_states": [f"r{i}" for i in range(13) if i != 11],
                  "transitions": {f"r{i}": {"0": f"r{min(i + 1, 12)}", "1": f"r{min(i + 1, 12)}"} for i in range(13)}}
    sigma_star = {"states": ["x"], "start_state": "x", "accept_states": ["x"], "transitions": {"x": {"0": "x", "1": "x"}}}
    assert first_difference(sigma_star, all_but_11, B, 8) is None
    assert separating_word(sigma_star, all_but_11, B) == {"word": "0" * 11, "expected": "reject"}


def test_separating_word_with_epsilon_and_empty_word():
    accept_eps_only = {"states": ["s"], "start_state": "s", "accept_states": ["s"], "transitions": {}}
    empty = {"states": ["s"], "start_state": "s", "accept_states": [], "transitions": {}}
    assert separating_word(accept_eps_only, empty, B) == {"word": "", "expected": "reject"}
    assert separating_word(UNION_EPS, UNION_EPS, B) is None
    assert separating_word(SECOND_LAST_1, UNION_EPS, B) == {"word": "0", "expected": "accept"}


def _random_automaton(rng, n, nfa):
    states = [f"s{i}" for i in range(n)]
    tr = {}
    for s in states:
        row = {}
        for a in B + (["ε"] if nfa else []):
            if nfa:
                targets = [t for t in states if rng.random() < 0.3]
                if targets:
                    row[a] = targets
            elif rng.random() < 0.85:
                row[a] = rng.choice(states)
        tr[s] = row
    return {"states": states, "start_state": "s0", "accept_states": [s for s in states if rng.random() < 0.4],
            "transitions": tr}


@pytest.mark.parametrize("nfa", [False, True], ids=["dfa", "nfa"])
def test_separating_word_matches_brute_force(nfa):
    """
    For DFAs with n1 and n2 states (plus a trap each), any difference shows up on a word of
    length < n1 + n2 + 2, so brute force up to that length is exact. For NFAs, compare
    whenever brute force finds a difference within 10 symbols.
    """
    rng = random.Random(20261130 + nfa)
    for _ in range(300):
        a = _random_automaton(rng, rng.randint(1, 4), nfa)
        b = _random_automaton(rng, rng.randint(1, 4), nfa)
        sep = separating_word(a, b, B)
        bound = len(a["states"]) + len(b["states"]) + 2 if not nfa else 10
        brute = first_difference(a, b, B, bound)
        if not nfa:
            assert sep == brute
        elif brute is not None:
            assert sep == brute  # same shortest, alphabetically first word
        else:
            assert sep is None or len(sep["word"]) > bound
        if sep is not None:  # the word really separates them
            assert accepts(a, sep["word"]) != accepts(b, sep["word"])
            assert accepts(b, sep["word"]) == (sep["expected"] == "accept")


def test_size_limit(monkeypatch):
    monkeypatch.setattr(dfa_check, "MAX_PAIRS", 3)
    with pytest.raises(DfaCheckError, match="גדול מדי"):
        separating_word(mod_k(5), mod_k(7), B)


def test_check_exercise_uses_full_equivalence():
    # a 6-state student DFA for "starts with 1" (redundant states) is accepted
    big = {"states": ["s", "y1", "y2", "y3", "d1", "d2"], "start_state": "s", "accept_states": ["y1", "y2", "y3"],
           "transitions": {"s": {"0": "d1", "1": "y1"}, "y1": {"0": "y2", "1": "y3"}, "y2": {"0": "y3", "1": "y1"},
                           "y3": {"0": "y1", "1": "y2"}, "d1": {"0": "d2", "1": "d2"}, "d2": {"0": "d1", "1": "d1"}}}
    assert check_exercise(1, "a1-01", big)["correct"] is True
    # wrong only on words of length 9: accepted by the old length-8 check, rejected now
    nine = {"states": [f"c{i}" for i in range(11)], "start_state": "c0",
            "accept_states": [f"c{i}" for i in range(1, 11) if i != 9],
            "transitions": {**{f"c{i}": {"0": f"c{i + 1}", "1": f"c{i + 1}"} for i in range(1, 10)},
                            "c0": {"1": "c1"}, "c10": {"0": "c10", "1": "c10"}}}
    assert first_difference(nine, STARTS_WITH_1, B, 8) is None
    res = check_exercise(1, "a1-01", nine)
    assert res["correct"] is False and res["counterexample"] == {"word": "100000000", "expected": "accept"}


# ---------------- routes ----------------

def test_automata_module_page(client):
    html = client.get("/automata/module/1").text
    assert 'data-track="automata"' in html and "/static/js/dfa-editor.js" in html


def test_python_module_page_track(client):
    assert 'data-track="python"' in client.get("/module/1").text


def check(client, automaton, module_id=1, exercise_id="a1-01"):
    return client.post("/automata/check", json={"module_id": module_id, "exercise_id": exercise_id, "automaton": automaton})


def test_track_pages(client):
    home = client.get("/automata")
    assert home.status_code == 200 and "/static/js/automata-home.js" in home.text and 'id="level-filters"' in home.text
    ex = client.get("/automata/exercises")
    assert ex.status_code == 200
    for script in ("dfa-editor.js", "automata-exercise.js", "automata-exercises-page.js"):
        assert f"/static/js/{script}" in ex.text
    assert 'href="/automata"' in client.get("/automata/module/1").text  # back link of the unit page
    assert 'href="/automata"' in client.get("/automaton").text  # lab navigation


def test_check_endpoint_correct(client):
    body = check(client, STARTS_WITH_1).json()
    assert body == {"ok": True, "correct": True, "method": "equivalence", "counterexample": None}


def test_check_endpoint_counterexample_without_leaking_reference(client):
    wrong = copy.deepcopy(STARTS_WITH_1)
    del wrong["transitions"]["yes"]  # "1" then anything -> trap
    r = check(client, wrong)
    body = r.json()
    assert r.status_code == 200 and body["correct"] is False
    assert body["counterexample"] == {"word": "10", "expected": "accept"}
    assert "reference" not in r.text and "transitions" not in r.text


def test_check_endpoint_errors(client):
    r = check(client, {"states": []})
    assert r.status_code == 400 and r.json()["ok"] is False
    assert check(client, STARTS_WITH_1, module_id=77).status_code == 404
    assert check(client, STARTS_WITH_1, exercise_id="a1-99").status_code == 404
    assert check(client, {}, exercise_id="").status_code == 422
    assert client.post("/automata/check", json={"module_id": 1}).status_code == 422


# ---------------- dfa-editor.js pure helpers (Node) ----------------

NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_dfa_editor_helpers_in_node():
    script = (
        f"const E = require({json.dumps(str(ROOT / 'static' / 'js' / 'dfa-editor.js'))});"
        "const out = {"
        " states: E.parseStates(' q0, q1  q2,,q0 '),"
        " dfa: E.buildDfa({states: ['a','b'], start: 'zz', accept: ['b','ghost'],"
        "                  transitions: {a: {'0': 'b', '1': ''}, b: {'0': 'ghost'}}}),"
        " ok: E.describeResult({ok: true, correct: true, method: 'equivalence'}),"
        " acc: E.describeResult({ok: true, correct: false, counterexample: {word: '10', expected: 'accept'}}),"
        " rej: E.describeResult({ok: true, correct: false, counterexample: {word: '', expected: 'reject'}}),"
        " err: E.describeResult({ok: false, message: 'צריך לבחור מצב התחלה'}),"
        " nfa: E.buildNfa({states: ['p','q'], start: 'p', accept: ['q'],"
        "                  transitions: {p: {'0': ' p,q ', '1': ''}, q: {'ε': 'p'}}}),"
        " model: E.modelFrom({states: ['p','q'], start_state: 'q', accept_states: ['p'],"
        "                     transitions: {p: {'0': ['p','q']}, q: {}}}, 'NFA'),"
        " dmodel: E.modelFrom({states: ['a'], start_state: 'a', accept_states: [],"
        "                      transitions: {a: {'0': 'a'}}}, 'DFA'),"
        "};"
        "process.stdout.write(JSON.stringify(out));"
    )
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["states"] == ["q0", "q1", "q2"]
    assert out["dfa"] == {"states": ["a", "b"], "start_state": None, "accept_states": ["b"],
                          "transitions": {"a": {"0": "b"}, "b": {}}}
    assert out["ok"] == "✅ נכון! האוטומט שלך מקבל בדיוק את אותה שפה כמו הפתרון."
    assert 'המילה "10" צריכה להתקבל' in out["acc"]
    assert "ε (המילה הריקה) צריכה להידחות" in out["rej"]
    assert out["err"] == "⚠️ צריך לבחור מצב התחלה"
    assert out["nfa"] == {"states": ["p", "q"], "start_state": "p", "accept_states": ["q"],
                          "transitions": {"p": {"0": ["p", "q"]}, "q": {"ε": ["p"]}}}
    assert out["model"] == {"states": ["p", "q"], "start": "q", "accept": ["p"],
                            "transitions": {"p": {"0": "p q"}, "q": {}}}
    assert out["dmodel"]["transitions"] == {"a": {"0": "a"}}


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_dfa_editor_stable_positions():
    script = (
        f"const E = require({json.dumps(str(ROOT / 'static' / 'js' / 'dfa-editor.js'))});"
        "const ltr = {a: {x: 0, y: 0}, b: {x: 150, y: 0}, c: {x: 150, y: 0}};"
        "const first = E.stablePositions(['a','b'], {}, ltr);"
        "const out = {"
        " first,"
        " kept: E.stablePositions(['a','b','c'], first, {a: {x: 0, y: 0}, b: {x: 300, y: 0}, c: {x: 150, y: 0}}),"
        " clash: E.stablePositions(['a','b','c'], {}, ltr),"
        " dropped: E.stablePositions(['b'], first, {b: {x: 0, y: 0}}),"
        " noLtr: E.stablePositions(['x','y'], {}, null),"
        " clean: E.previewAutomaton({states: ['p','q'], transitions: {p: {'0': ['p','ghost'], '1': ['ghost']}, q: {'0': 'zz'}}}),"
        "};"
        "process.stdout.write(JSON.stringify(out));"
    )
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["first"] == {"a": {"x": 0, "y": 0}, "b": {"x": 150, "y": 0}}
    # existing states keep their place even when the left-to-right layout would move them
    assert out["kept"]["a"] == {"x": 0, "y": 0} and out["kept"]["b"] == {"x": 150, "y": 0}
    assert out["kept"]["c"] == {"x": 300, "y": 0}  # its ltr spot is taken -> next free column
    assert out["clash"]["c"] == {"x": 300, "y": 0}
    assert out["dropped"] == {"b": {"x": 150, "y": 0}}  # removed states are forgotten
    assert out["noLtr"] == {"x": {"x": 0, "y": 0}, "y": {"x": 150, "y": 0}}
    # unknown targets (a typo in an NFA cell) are not drawn
    assert out["clean"]["transitions"] == {"p": {"0": ["p"]}, "q": {}}


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_dfa_editor_result_tone():
    script = (
        f"const E = require({json.dumps(str(ROOT / 'static' / 'js' / 'dfa-editor.js'))});"
        "process.stdout.write(JSON.stringify([E.resultTone({ok: true, correct: true}),"
        " E.resultTone({ok: true, correct: false, counterexample: {word: '1', expected: 'accept'}}),"
        " E.resultTone({ok: false, message: 'x'}), E.resultTone(null)]));"
    )
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr
    assert json.loads(res.stdout) == ["correct", "wrong", "error", "error"]
