"""
Schema of the automata learning track (static/content/automata) and correctness of every
automaton_check: the reference DFA must be valid, agree with the project's DFA simulator
(services/dfa_validator.run_dfa) and with must_accept / must_reject.
For the pilot module, each reference is also compared with an independent Python predicate.
"""
import itertools
import json
import re
from pathlib import Path

import pytest

from services.dfa_check import accepts
from services.dfa_validator import run_dfa

ROOT = Path(__file__).resolve().parent.parent
TRACK = ROOT / "static" / "content" / "automata"
LEVELS = {"high_school", "university"}


def _load(p):
    return json.loads(p.read_text(encoding="utf-8"))


INDEX = _load(TRACK / "index.json")
IDS = [m["id"] for m in INDEX]
MODULES = {i: _load(TRACK / f"module-{i}" / "module.json") for i in IDS}
CHECKS = [(i, k, ex["automaton_check"]) for i, m in MODULES.items()
          for k, ex in enumerate(m["exercises"]) if "automaton_check" in ex]


def words(alphabet, n):
    for k in range(n + 1):
        for t in itertools.product(alphabet, repeat=k):
            yield "".join(t)


# ---------------- index + module shape ----------------

def test_index_shape():
    assert IDS == list(range(1, len(IDS) + 1))
    for m in INDEX:
        assert {"id", "title", "summary", "levels", "exercises"} <= set(m)
        assert set(m["levels"]) <= LEVELS and m["summary"].strip()


@pytest.mark.parametrize("i", IDS)
def test_index_counts_match_module(i):
    entry = next(x for x in INDEX if x["id"] == i)
    exercises = MODULES[i]["exercises"]
    assert entry["exercises"] == {lvl: sum(ex["level"] == lvl for ex in exercises) for lvl in sorted(LEVELS)}
    assert set(entry["levels"]) == {ex["level"] for ex in exercises}


def test_folders_match_index():
    assert {int(p.name.split("-")[1]) for p in TRACK.glob("module-*")} == set(IDS)


@pytest.mark.parametrize("i", IDS)
def test_module_shape(i):
    m = MODULES[i]
    assert m["id"] == i
    assert m["title"] == next(x["title"] for x in INDEX if x["id"] == i)
    assert m["level"] in LEVELS and m["theoryHTML"].strip()
    assert m["examples"] and all(isinstance(e, str) and e.strip() for e in m["examples"])
    assert len(m["exercises"]) == 10
    for ex in m["exercises"]:
        assert {"question", "solution", "level"} <= set(ex)
        assert ex["level"] in LEVELS and ex["question"].strip() and ex["solution"].strip()
    assert [len(q["questions"]) for q in m["quizzes"]] == [10, 10]
    for quiz in m["quizzes"]:
        for q in quiz["questions"]:
            assert 0 <= q["answer"] < len(q["options"]) and len(set(q["options"])) == len(q["options"])


@pytest.mark.parametrize("i", IDS)
def test_answers_are_not_all_in_one_position(i):
    answers = [q["answer"] for quiz in MODULES[i]["quizzes"] for q in quiz["questions"]]
    assert len(set(answers)) >= 3


# ---------------- automaton_check ----------------

@pytest.mark.parametrize("i, k, check", CHECKS, ids=[f"m{i}-ex{k + 1}" for i, k, _ in CHECKS])
def test_automaton_check_reference_is_valid_and_consistent(i, k, check):
    assert check["type"] == "DFA"
    alphabet = check["alphabet"]
    assert alphabet and all(isinstance(a, str) and len(a) == 1 for a in alphabet)
    assert isinstance(check["exhaustive_up_to"], int) and 1 <= check["exhaustive_up_to"] <= 12

    ref = check["reference"]
    states = ref["states"]
    assert ref["start_state"] in states and set(ref["accept_states"]) <= set(states)
    # total and deterministic over the alphabet
    for s in states:
        assert set(ref["transitions"][s]) == set(alphabet), s
        assert set(ref["transitions"][s].values()) <= set(states), s

    # the checker's acceptance agrees with the project's DFA simulator
    sim = {**ref, "alphabet": alphabet}
    for w in words(alphabet, check["exhaustive_up_to"]):
        assert accepts(ref, w) == run_dfa(sim, w), w

    assert check["must_accept"] and check["must_reject"]
    assert all(accepts(ref, w) for w in check["must_accept"])
    assert not any(accepts(ref, w) for w in check["must_reject"])


# independent statement of each pilot exercise (module 1), in exercise order
PILOT_PREDICATES = [
    lambda w: w.startswith("1"),
    lambda w: "0" in w,
    lambda w: w.count("1") % 2 == 0,
    lambda w: w.endswith("00"),
    lambda w: "01" in w,
    lambda w: len(w) % 3 == 0,
    lambda w: "11" not in w,
    lambda w: len(w) > 0 and w[0] == w[-1],
    lambda w: int(w or "0", 2) % 3 == 0,
    lambda w: w.count("0") % 2 == 0 and w.count("1") % 2 == 1,
]


@pytest.mark.parametrize("k", range(10), ids=lambda k: f"ex{k + 1}")
def test_pilot_reference_matches_exercise_wording(k):
    check = MODULES[1]["exercises"][k]["automaton_check"]
    pred = PILOT_PREDICATES[k]
    wrong = [w for w in words(check["alphabet"], check["exhaustive_up_to"]) if accepts(check["reference"], w) != pred(w)]
    assert not wrong, wrong[:5]


def test_pilot_levels():
    levels = [ex["level"] for ex in MODULES[1]["exercises"]]
    assert levels == ["high_school"] * 8 + ["university"] * 2
    assert all("הרחבה לתואר ראשון" in ex["question"] for ex in MODULES[1]["exercises"][8:])


def test_pilot_theory_has_university_extension():
    theory = MODULES[1]["theoryHTML"]
    assert 'class="tp-extension"' in theory and "δ*" in theory and "Q1 × Q2" in theory


def test_pilot_html_has_no_scripts_or_handlers():
    m = MODULES[1]
    blob = m["theoryHTML"] + "".join(m["examples"])
    assert not re.search(r"<script|\son\w+=", blob, re.I)
