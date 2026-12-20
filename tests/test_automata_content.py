"""
Content of the automata learning track (static/content/automata): schema of every unit,
exercise and quiz, and the mathematics behind it.

- every automaton_check: the reference is valid, agrees with must_accept / must_reject,
  with language_regex, and with an independent Python predicate per exercise id; DFA
  references also agree with the project's DFA simulator (services/dfa_validator.run_dfa);
- "fix" exercises start from an automaton that is really wrong, "complete_table" ones from
  a partial table that the reference completes;
- "accept" answers and "find_language" regexes agree with the given automaton;
- quiz questions with a verify block have exactly one correct option.
"""
import itertools
import json
import re
from pathlib import Path

import pytest

from services.dfa_check import EPSILON, accepts
from services.dfa_validator import run_dfa

ROOT = Path(__file__).resolve().parent.parent
TRACK = ROOT / "static" / "content" / "automata"
LEVELS = {"high_school", "university"}
KINDS = {"build", "accept", "find_language", "complete_table", "fix", "proof"}
CHECKED_KINDS = {"build", "fix", "complete_table"}


def _load(p):
    return json.loads(p.read_text(encoding="utf-8"))


INDEX = _load(TRACK / "index.json")
IDS = [m["id"] for m in INDEX]
MODULES = {i: _load(TRACK / f"module-{i}" / "module.json") for i in IDS}
EXERCISES = [(i, ex) for i, m in MODULES.items() for ex in m["exercises"]]
CHECKS = [(i, ex) for i, ex in EXERCISES if "automaton_check" in ex]
EXAMPLES = [(i, ex) for i, m in MODULES.items() for ex in m["examples"] if isinstance(ex, dict)]
QUESTIONS = [(i, k, qu) for i, m in MODULES.items() for k, quiz in enumerate(m["quizzes"]) for qu in quiz["questions"]]


def words(alphabet, n):
    for k in range(n + 1):
        for t in itertools.product(alphabet, repeat=k):
            yield "".join(t)


def symbols_of(automaton):
    return sorted({a for row in automaton["transitions"].values() for a in row} - {EPSILON})


# ---------------- index + unit shape ----------------

def test_index_shape():
    assert IDS == list(range(1, len(IDS) + 1))
    for m in INDEX:
        assert {"id", "title", "summary", "levels", "exercises"} <= set(m)
        assert set(m["levels"]) <= LEVELS and m["summary"].strip()


def test_folders_match_index():
    assert {int(p.name.split("-")[1]) for p in TRACK.glob("module-*")} == set(IDS)


@pytest.mark.parametrize("i", IDS)
def test_index_counts_match_module(i):
    entry = next(x for x in INDEX if x["id"] == i)
    exercises = MODULES[i]["exercises"]
    assert entry["exercises"] == {lvl: sum(ex["level"] == lvl for ex in exercises) for lvl in sorted(LEVELS)}
    assert set(entry["levels"]) == {ex["level"] for ex in exercises}
    assert entry["title"] == MODULES[i]["title"] and entry["summary"] == MODULES[i]["summary"]


@pytest.mark.parametrize("i", IDS)
def test_unit_shape(i):
    m = MODULES[i]
    assert m["id"] == i and m["level"] in LEVELS
    theory = m["theoryHTML"]
    assert 'class="tp-extension"' in theory, "every unit has a university extension block"
    assert "טעויות נפוצות" in theory, "every unit lists common mistakes"
    examples = [e for e in m["examples"] if not (isinstance(e, str) and e.startswith("###"))]
    assert 4 <= len(examples) <= 6
    for e in m["examples"]:
        assert (isinstance(e, str) and e.strip()) or ({"id", "html", "automaton"} <= set(e) and e["html"].strip())
    assert m["lab"] and all({"path", "label", "description"} <= set(x) for x in m["lab"])
    assert all(x["path"] in {"/automaton", "/nfa", "/pda", "/tm"} for x in m["lab"])
    # links to the NFA lab open one of its ready-made automata (services/nfa_lab.PRESETS)
    from services.nfa_lab import PRESETS
    assert all(x.get("preset") in {p["id"] for p in PRESETS} for x in m["lab"] if x["path"] == "/nfa")
    assert all("preset" not in x for x in m["lab"] if x["path"] != "/nfa")


@pytest.mark.parametrize("i", IDS)
def test_unit_exercises_balance(i):
    exercises = MODULES[i]["exercises"]
    levels = [ex["level"] for ex in exercises]
    assert len(exercises) >= 10
    assert levels.count("high_school") == levels.count("university"), "half high school, half university"
    assert levels == sorted(levels, key=["high_school", "university"].index), "high school first"
    assert len({ex["kind"] for ex in exercises}) >= 5, "a mix of exercise kinds"


def test_exercise_ids_unique_across_track():
    ids = [ex["id"] for _, ex in EXERCISES]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("i, ex", EXERCISES, ids=[ex["id"] for _, ex in EXERCISES])
def test_exercise_shape(i, ex):
    assert re.fullmatch(rf"a{i}-\d\d", ex["id"])
    assert ex["kind"] in KINDS and ex["level"] in LEVELS
    assert ex["question"].strip() and ex["solution"].strip()
    assert len(ex["hints"]) == 3 and all(isinstance(h, str) and h.strip() for h in ex["hints"])
    assert len(set(ex["hints"])) == 3
    # hints and solutions are shown with textContent, so markup would appear literally
    assert not any(re.search(r"<[a-z/]", s) for s in ex["hints"] + [ex["solution"]])
    assert ("automaton_check" in ex) == (ex["kind"] in CHECKED_KINDS)
    if ex["kind"] == "accept":
        assert ex["given"] and ex["answers"]
    if ex["kind"] == "find_language":
        assert ex["given"] and ex["answer_regex"]
    if ex["kind"] in {"fix", "complete_table"}:
        assert "initial" in ex["automaton_check"]


@pytest.mark.parametrize("i", IDS)
def test_quiz_shape(i):
    quizzes = MODULES[i]["quizzes"]
    assert quizzes
    for quiz in quizzes:
        qs = quiz["questions"]
        assert quiz["title"].strip() and len(qs) == 10
        difficulty = [qu["difficulty"] for qu in qs]
        assert set(difficulty) <= {1, 2, 3} and difficulty == sorted(difficulty), "ordered from easy to hard"
        assert len(set(qu["answer"] for qu in qs)) >= 3, "answers not all in one position"
        for qu in qs:
            assert 0 <= qu["answer"] < len(qu["options"]) and len(set(qu["options"])) == len(qu["options"]) == 4
            assert qu["explanation"].strip()


@pytest.mark.parametrize("i", IDS)
def test_html_has_no_scripts_or_handlers(i):
    m = MODULES[i]
    examples = [e if isinstance(e, str) else e["html"] for e in m["examples"]]
    blob = m["theoryHTML"] + "".join(examples) + "".join(ex["question"] for ex in m["exercises"])
    assert not re.search(r"<script|\son\w+=|javascript:", blob, re.I)


# ---------------- automaton_check ----------------

# Independent statement of every checked exercise, written from the exercise text.
PREDICATES = {
    "a1-01": lambda w: w.startswith("1"),
    "a1-02": lambda w: w.count("1") % 2 == 0,
    "a1-03": lambda w: w.endswith("00"),
    "a1-04": lambda w: "01" in w,
    "a1-05": lambda w: "11" not in w,
    "a1-07": lambda w: len(w) % 3 == 0,
    "a1-08": lambda w: "0" in w,
    "a1-09": lambda w: int(w or "0", 2) % 3 == 0,
    "a1-10": lambda w: w.count("0") % 2 == 0 and w.count("1") % 2 == 1,
    "a1-11": lambda w: len(w) >= 3 and w[-3] == "1",
    "a1-13": lambda w: len(w) % 2 == 0 or w.endswith("1"),
    "a1-14": lambda w: int(w or "0", 2) % 5 == 0,
    "a2-04": lambda w: len(w) >= 2 and w[-2] == "1",
    "a2-05": lambda w: w.endswith("00") or w.endswith("11"),
    "a2-06": lambda w: w.endswith("01"),
    "a2-07": lambda w: "11" in w,
    "a2-08": lambda w: w.startswith("1") and w.endswith("0"),
    "a2-09": lambda w: w.endswith("0") or len(w) % 2 == 1,
    "a2-10": lambda w: w.startswith("1") or len(w) % 2 == 0,
    "a2-11": lambda w: any(w[k] == "a" and w[k + 2] == "b" for k in range(len(w) - 2)),
    "a2-15": lambda w: re.fullmatch("a*b*", w) is not None,
}


@pytest.mark.parametrize("i, ex", CHECKS, ids=[ex["id"] for _, ex in CHECKS])
def test_reference_is_valid_and_matches_the_exercise(i, ex):
    check = ex["automaton_check"]
    assert check["type"] in {"DFA", "NFA"}
    alphabet = check["alphabet"]
    assert alphabet and all(isinstance(a, str) and len(a) == 1 and a != EPSILON for a in alphabet)
    assert isinstance(check["exhaustive_up_to"], int) and 1 <= check["exhaustive_up_to"] <= 12
    ref = check["reference"]
    states = ref["states"]
    assert ref["start_state"] in states and set(ref["accept_states"]) <= set(states)
    allowed = set(alphabet) | ({EPSILON} if check.get("epsilon") else set())
    for s, row in ref["transitions"].items():
        assert s in states and set(row) <= allowed, s
        for t in row.values():
            assert set([t] if isinstance(t, str) else t) <= set(states), s
    if check["type"] == "DFA":  # total and deterministic, and agrees with the project's simulator
        for s in states:
            assert set(ref["transitions"][s]) == set(alphabet) and all(isinstance(t, str) for t in ref["transitions"][s].values())
        sim = {**ref, "alphabet": alphabet}
        for w in words(alphabet, check["exhaustive_up_to"]):
            assert accepts(ref, w) == run_dfa(sim, w), w

    assert check["must_accept"] and check["must_reject"]
    assert all(accepts(ref, w) for w in check["must_accept"])
    assert not any(accepts(ref, w) for w in check["must_reject"])

    pred = PREDICATES[ex["id"]]
    wrong = [w for w in words(alphabet, check["exhaustive_up_to"]) if accepts(ref, w) != pred(w)]
    assert not wrong, wrong[:5]
    if "language_regex" in check:
        rx = re.compile(check["language_regex"])
        wrong = [w for w in words(alphabet, check["exhaustive_up_to"]) if accepts(ref, w) != bool(rx.fullmatch(w))]
        assert not wrong, wrong[:5]


STARTS = [c for c in CHECKS if "initial" in c[1]["automaton_check"]]


@pytest.mark.parametrize("i, ex", STARTS, ids=[ex["id"] for _, ex in STARTS])
def test_editor_starting_point(i, ex):
    check = ex["automaton_check"]
    ref, initial = check["reference"], check["initial"]
    assert initial["start_state"] in initial["states"]
    if ex["kind"] == "fix":  # the automaton to fix is really wrong
        assert any(accepts(initial, w) != accepts(ref, w) for w in words(check["alphabet"], check["exhaustive_up_to"]))
    if ex["kind"] == "complete_table":  # the partial table is part of the reference, with some cells missing
        assert initial["states"] == ref["states"] and initial["accept_states"] == ref["accept_states"]
        filled = [(s, a) for s, row in initial["transitions"].items() for a in row]
        assert all(initial["transitions"][s][a] == ref["transitions"][s][a] for s, a in filled)
        assert len(filled) < sum(len(row) for row in ref["transitions"].values())


# ---------------- examples with an automaton (graph in the unit page) ----------------

# Independent statement of every example automaton, from the example's text.
EXAMPLE_PREDICATES = {
    "a1-x1": lambda w: w.endswith("1"),
    "a1-x2": lambda w: w.count("0") % 2 == 0,
    "a1-x3": lambda w: w.startswith("0"),
    "a1-x4": lambda w: len(w) % 2 == 0,
    "a1-x5": lambda w: "11" in w,
    "a1-x6": lambda w: w.endswith("1"),
    "a2-x1": lambda w: w.endswith("01"),
    "a2-x2": lambda w: len(w) >= 2 and w[-2] == "1",
    "a2-x3": lambda w: w.endswith("0") or len(w) % 2 == 1,
    "a2-x4": lambda w: len(w) >= 2 and w[-2] == "1",
    "a2-x5": lambda w: re.fullmatch("a*b*", w) is not None,
    "a2-x6": lambda w: "101" in w,
}


def test_example_ids_unique():
    ids = [ex["id"] for _, ex in EXAMPLES]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("i, ex", EXAMPLES, ids=[ex["id"] for _, ex in EXAMPLES])
def test_example_automaton_is_valid_and_matches_the_example(i, ex):
    assert re.fullmatch(rf"a{i}-x\d+", ex["id"])
    a = ex["automaton"]
    assert a["type"] in {"DFA", "NFA"}
    alphabet, states = a["alphabet"], a["states"]
    assert alphabet and all(isinstance(s, str) and len(s) == 1 and s != EPSILON for s in alphabet)
    assert states and len(set(states)) == len(states) and all(isinstance(s, str) and s for s in states)
    assert a["start_state"] in states and set(a["accept_states"]) <= set(states)
    symbols = set(alphabet) | ({EPSILON} if a["type"] == "NFA" else set())
    for s, row in a["transitions"].items():
        assert s in states and set(row) <= symbols, s
        for t in row.values():
            if a["type"] == "DFA":
                assert isinstance(t, str) and t in states
            else:
                assert isinstance(t, list) and t and set(t) <= set(states)
    if a["type"] == "DFA":  # the graph shows a complete DFA
        assert all(set(a["transitions"].get(s, {})) == set(alphabet) for s in states)
    wrong = [w for w in words(alphabet, 8) if accepts(a, w) != EXAMPLE_PREDICATES[ex["id"]](w)]
    assert not wrong, wrong[:5]
    assert "<table" not in ex["html"], "the view renders the transition table from the data"


def test_every_example_automaton_has_a_predicate():
    assert {ex["id"] for _, ex in EXAMPLES} == set(EXAMPLE_PREDICATES)


# ---------------- accept / find_language / quiz verify ----------------

ACCEPT = [e for e in EXERCISES if e[1]["kind"] == "accept"]
FIND = [e for e in EXERCISES if e[1]["kind"] == "find_language"]


@pytest.mark.parametrize("i, ex", ACCEPT, ids=[ex["id"] for _, ex in ACCEPT])
def test_accept_answers(i, ex):
    answers = ex["answers"]
    assert all(accepts(ex["given"], a["word"]) == a["accepted"] for a in answers)
    assert {a["accepted"] for a in answers} == {True, False}
    for a in answers:  # each word is mentioned in the question
        assert (a["word"] or "ε") in ex["question"]


@pytest.mark.parametrize("i, ex", FIND, ids=[ex["id"] for _, ex in FIND])
def test_find_language_regex(i, ex):
    rx = re.compile(ex["answer_regex"])
    wrong = [w for w in words(symbols_of(ex["given"]), 8) if accepts(ex["given"], w) != bool(rx.fullmatch(w))]
    assert not wrong, wrong[:5]


VERIFIED = [(i, k, qu) for i, k, qu in QUESTIONS if "verify" in qu]


@pytest.mark.parametrize("i, k, qu", VERIFIED, ids=[f"a{i}-quiz{k + 1}-q{n}" for n, (i, k, qu) in enumerate(VERIFIED)])
def test_quiz_exactly_one_correct_option(i, k, qu):
    v = qu["verify"]
    if v["type"] in ("accepted_option", "rejected_option"):
        want = v["type"] == "accepted_option"
        hits = [j for j, o in enumerate(qu["options"]) if accepts(v["automaton"], "" if o == "ε" else o) == want]
    else:
        assert v["type"] == "state_after"
        state = v["automaton"]["start_state"]
        for c in v["word"]:
            state = v["automaton"]["transitions"][state][c]
        hits = [j for j, s in enumerate(v["option_states"]) if s == state]
    assert hits == [qu["answer"]]
