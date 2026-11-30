"""services/dfa_check.py and the /automata routes."""
import copy
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from services.dfa_check import (
    DfaCheckError, accepts, check_exercise, first_difference, validate_student_dfa, words_up_to,
)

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
    assert check_exercise(1, 0, STARTS_WITH_1) == {"correct": True, "checked_up_to": 8, "counterexample": None}
    wrong = copy.deepcopy(STARTS_WITH_1)
    wrong["accept_states"] = ["yes", "s"]
    assert check_exercise(1, 0, wrong)["counterexample"] == {"word": "", "expected": "reject"}


def test_check_exercise_unknown():
    with pytest.raises(LookupError):
        check_exercise(99, 0, STARTS_WITH_1)
    with pytest.raises(LookupError):
        check_exercise(1, 99, STARTS_WITH_1)


# ---------------- routes ----------------

def test_automata_module_page(client):
    html = client.get("/automata/module/1").text
    assert 'data-track="automata"' in html and "/static/js/dfa-editor.js" in html


def test_python_module_page_track(client):
    assert 'data-track="python"' in client.get("/module/1").text


def test_check_endpoint_correct(client):
    body = client.post("/automata/check", json={"module_id": 1, "exercise_index": 0, "dfa": STARTS_WITH_1}).json()
    assert body == {"ok": True, "correct": True, "checked_up_to": 8, "counterexample": None}


def test_check_endpoint_counterexample_without_leaking_reference(client):
    wrong = copy.deepcopy(STARTS_WITH_1)
    del wrong["transitions"]["yes"]  # "1" then anything -> trap
    r = client.post("/automata/check", json={"module_id": 1, "exercise_index": 0, "dfa": wrong})
    body = r.json()
    assert r.status_code == 200 and body["correct"] is False
    assert body["counterexample"] == {"word": "10", "expected": "accept"}
    assert "reference" not in r.text and "transitions" not in r.text


def test_check_endpoint_errors(client):
    r = client.post("/automata/check", json={"module_id": 1, "exercise_index": 0, "dfa": {"states": []}})
    assert r.status_code == 400 and r.json()["ok"] is False
    assert client.post("/automata/check", json={"module_id": 7, "exercise_index": 0, "dfa": STARTS_WITH_1}).status_code == 404
    assert client.post("/automata/check", json={"module_id": 1, "exercise_index": -1, "dfa": {}}).status_code == 422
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
        " ok: E.describeResult({ok: true, correct: true, checked_up_to: 8}),"
        " acc: E.describeResult({ok: true, correct: false, counterexample: {word: '10', expected: 'accept'}}),"
        " rej: E.describeResult({ok: true, correct: false, counterexample: {word: '', expected: 'reject'}}),"
        " err: E.describeResult({ok: false, message: 'צריך לבחור מצב התחלה'}),"
        "};"
        "process.stdout.write(JSON.stringify(out));"
    )
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["states"] == ["q0", "q1", "q2"]
    assert out["dfa"] == {"states": ["a", "b"], "start_state": None, "accept_states": ["b"],
                          "transitions": {"a": {"0": "b"}, "b": {}}}
    assert out["ok"].startswith("✅") and "עד אורך 8" in out["ok"]
    assert 'המילה "10" צריכה להתקבל' in out["acc"]
    assert "ε (המילה הריקה) צריכה להידחות" in out["rej"]
    assert out["err"] == "⚠️ צריך לבחור מצב התחלה"
