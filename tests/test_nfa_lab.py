"""NFA lab logic (services/nfa_lab.py): validation, ε-closure, step-by-step run, subset construction."""
import itertools
import re

import pytest

from services.dfa_check import accepts, separating_word
from services.dfa_validator import run_dfa
from services.nfa_lab import (EMPTY_SET, MAX_STATES, MAX_WORD, PRESETS, NfaLabError, closure, preset,
                              set_name, simulate, subset_construction, validate_nfa)

EPS = "ε"


def words(alphabet, n):
    for k in range(n + 1):
        for t in itertools.product(alphabet, repeat=k):
            yield "".join(t)


def nfa(**over):
    base = {"alphabet": ["0", "1"], "states": ["p", "q", "r"], "start_state": "p", "accept_states": ["r"],
            "transitions": {"p": {"0": ["p", "q"], "1": ["p"]}, "q": {"1": ["r"]}}}
    return validate_nfa({**base, **over})


ENDS_01 = nfa()
EPS_NFA = validate_nfa(preset("eps-union")["automaton"])
AB = validate_nfa(preset("a-star-b-star")["automaton"])


# ---------------- validation ----------------

@pytest.mark.parametrize("raw, message", [
    ("not a dict", "פורמט"),
    ({"alphabet": [], "states": ["p"], "start_state": "p"}, "אלפבית"),
    ({"alphabet": ["0", "1", "2", "3", "4"], "states": ["p"], "start_state": "p"}, "עד 4"),
    ({"alphabet": ["01"], "states": ["p"], "start_state": "p"}, "תו יחיד"),
    ({"alphabet": [" "], "states": ["p"], "start_state": "p"}, "תו יחיד"),
    ({"alphabet": [EPS], "states": ["p"], "start_state": "p"}, "ε"),
    ({"alphabet": ["0", "0"], "states": ["p"], "start_state": "p"}, "פעמיים"),
    ({"alphabet": ["0"], "states": [], "start_state": "p"}, "לפחות מצב"),
    ({"alphabet": ["0"], "states": [f"s{i}" for i in range(MAX_STATES + 1)], "start_state": "s0"}, f"עד {MAX_STATES}"),
    ({"alphabet": ["0"], "states": ["p", "p"], "start_state": "p"}, "אותו שם"),
    ({"alphabet": ["0"], "states": ["p"], "start_state": "x"}, "מצב התחלה"),
    ({"alphabet": ["0"], "states": ["p"], "start_state": "p", "accept_states": ["x"]}, "מצב מקבל"),
    ({"alphabet": ["0"], "states": ["p"], "start_state": "p", "transitions": {"p": {"0": ["x"]}}}, "x"),
    ({"alphabet": ["0"], "states": ["p"], "start_state": "p", "transitions": {"x": {"0": ["p"]}}}, "x"),
    ({"alphabet": ["0"], "states": ["p"], "start_state": "p", "transitions": {"p": {"1": ["p"]}}}, "לאלפבית {0}"),
    ({"alphabet": ["0"], "states": ["p"], "start_state": "p", "transitions": {"p": {"0": [1]}}}, "פורמט"),
    ({"alphabet": ["0"], "states": ["p"], "start_state": "p", "transitions": "p"}, "פורמט"),
])
def test_invalid_nfa_gets_a_hebrew_message(raw, message):
    with pytest.raises(NfaLabError) as exc:
        validate_nfa(raw)
    assert message in str(exc.value)
    assert re.search("[א-ת]", str(exc.value))


def test_validation_cleans_the_automaton():
    clean = validate_nfa({"alphabet": ["a"], "states": ["x", "y"], "start_state": "x", "accept_states": ["y", "y"],
                          "transitions": {"x": {"a": "y", EPS: ["y", "y"]}, "y": {"a": []}}, "extra": 1})
    assert clean == {"type": "NFA", "alphabet": ["a"], "states": ["x", "y"], "start_state": "x", "accept_states": ["y"],
                     "transitions": {"x": {"a": ["y"], EPS: ["y"]}}}


# ---------------- ε-closure ----------------

def test_closure_without_epsilon_is_the_set_itself():
    assert closure(ENDS_01, ["q", "p"]) == ["p", "q"]  # in the order of the states


def test_closure_follows_chains_and_cycles():
    a = validate_nfa({"alphabet": ["0"], "states": ["a", "b", "c", "d"], "start_state": "a",
                      "transitions": {"a": {EPS: ["b"]}, "b": {EPS: ["c"]}, "c": {EPS: ["a"]}, "d": {"0": ["a"]}}})
    assert closure(a, ["a"]) == ["a", "b", "c"]
    assert closure(a, ["d"]) == ["d"]
    assert closure(a, []) == []
    assert closure(EPS_NFA, ["s"]) == ["s", "a0", "b0"]


# ---------------- simulation ----------------

def test_run_step_by_step_on_ends_with_01():
    run = simulate(ENDS_01, "1101")
    assert run["start"] == ["p"]
    assert [(s["symbol"], s["before"], s["after"]) for s in run["steps"]] == [
        ("1", ["p"], ["p"]), ("1", ["p"], ["p"]), ("0", ["p"], ["p", "q"]), ("1", ["p", "q"], ["p", "r"])]
    assert run["steps"][3]["edges"] == [["p", "1", "p"], ["q", "1", "r"]]
    assert run["accepted"] and not run["stuck"] and run["final"] == ["p", "r"]


def test_run_shows_moves_before_and_after_the_closure():
    run = simulate(AB, "ab")
    assert run["start"] == ["x", "y"]
    first, second = run["steps"]
    assert first["moved"] == ["x"] and first["after"] == ["x", "y"]  # ε from x adds y
    assert second["moved"] == ["y"] and second["after"] == ["y"]
    assert run["accepted"]


def test_stuck_run_stops_reading():
    run = simulate(AB, "bab")
    assert [s["after"] for s in run["steps"]] == [["y"], []]
    assert run["stuck"] and not run["accepted"] and run["final"] == []


def test_empty_word():
    run = simulate(AB, "")
    assert run["steps"] == [] and run["accepted"] and not run["stuck"]
    assert not simulate(ENDS_01, "")["accepted"]


@pytest.mark.parametrize("word, message", [("012", "2"), ("0" * (MAX_WORD + 1), str(MAX_WORD))])
def test_bad_word(word, message):
    with pytest.raises(NfaLabError) as exc:
        simulate(ENDS_01, word)
    assert message in str(exc.value)


@pytest.mark.parametrize("p", PRESETS, ids=[p["id"] for p in PRESETS])
def test_simulation_agrees_with_the_checker(p):
    a = validate_nfa(p["automaton"])
    for w in words(a["alphabet"], 7):
        assert simulate(a, w)["accepted"] == accepts(a, w), w


# ---------------- subset construction ----------------

def test_subset_construction_of_ends_with_01_in_discovery_order():
    res = subset_construction(ENDS_01)
    assert [(r["name"], r["moves"]) for r in res["rows"]] == [
        ("{p}", {"0": "{p, q}", "1": "{p}"}),
        ("{p, q}", {"0": "{p, q}", "1": "{p, r}"}),
        ("{p, r}", {"0": "{p, q}", "1": "{p}"}),
    ]
    assert [r["accepting"] for r in res["rows"]] == [False, False, True]
    assert res["rows"][0]["start"] and res["dfa"]["start_state"] == "{p}"
    assert res["max_states"] == 8


def test_subset_construction_starts_from_the_closure_and_keeps_the_empty_set():
    res = subset_construction(AB)
    assert [r["name"] for r in res["rows"]] == ["{x, y}", "{y}", EMPTY_SET]
    assert res["dfa"]["transitions"][EMPTY_SET] == {"a": EMPTY_SET, "b": EMPTY_SET}
    assert res["dfa"]["accept_states"] == ["{x, y}", "{y}"]


def test_set_names():
    assert set_name([]) == EMPTY_SET and set_name(["p"]) == "{p}" and set_name(["p", "q"]) == "{p, q}"


@pytest.mark.parametrize("p", PRESETS, ids=[p["id"] for p in PRESETS])
def test_the_dfa_is_total_and_equivalent_to_the_nfa(p):
    a = validate_nfa(p["automaton"])
    dfa = subset_construction(a)["dfa"]
    assert all(set(dfa["transitions"][s]) == set(a["alphabet"]) for s in dfa["states"])
    assert separating_word(dfa, a, a["alphabet"]) is None  # full equivalence, not only short words
    for w in words(a["alphabet"], 8):
        assert run_dfa(dfa, w) == accepts(a, w), w


def test_worst_case_stays_within_2_to_the_n():
    # "the 4th symbol from the end is 1": the DFA needs all 2^4 subsets that contain the start state
    states = ["s0", "s1", "s2", "s3", "s4"]
    a = validate_nfa({"alphabet": ["0", "1"], "states": states, "start_state": "s0", "accept_states": ["s4"],
                      "transitions": {"s0": {"0": ["s0"], "1": ["s0", "s1"]},
                                      **{f"s{i}": {"0": [f"s{i + 1}"], "1": [f"s{i + 1}"]} for i in (1, 2, 3)}}})
    res = subset_construction(a)
    assert len(res["rows"]) == 16 <= res["max_states"] == 32


# ---------------- presets ----------------

@pytest.mark.parametrize("p", PRESETS, ids=[p["id"] for p in PRESETS])
def test_presets_match_their_language(p):
    a = validate_nfa(p["automaton"])
    rx = re.compile(p["regex"])
    wrong = [w for w in words(a["alphabet"], 8) if accepts(a, w) != bool(rx.fullmatch(w))]
    assert not wrong, wrong[:5]
    assert p["label"].strip() and p["example"].startswith("דוגמה")


def test_presets_are_the_unit_2_examples():
    import json
    from pathlib import Path
    unit = json.loads((Path(__file__).resolve().parent.parent / "static/content/automata/module-2/module.json")
                      .read_text(encoding="utf-8"))
    examples = [ex["automaton"] for ex in unit["examples"] if isinstance(ex, dict)]
    for p in PRESETS:
        a = validate_nfa(p["automaton"])
        same = [e for e in examples if e["alphabet"] == a["alphabet"] and separating_word(a, e, a["alphabet"]) is None]
        assert same, p["id"]


def test_unknown_preset():
    with pytest.raises(LookupError):
        preset("nope")
