"""
The ready-made machines of the labs and the lab-only server helpers (no AI):
DFA presets (services/dfa_presets.py) and PDA presets (services/pda_lab.py) against independent
predicates on every word up to length 8; manual PDA / TM validation with Hebrew messages; the
path the PDA lab steps through; the PDA self-check on the model's example words.
"""
import itertools

import pytest

from services.dfa_check import accepts
from services.dfa_presets import DFA_PRESETS
from services.pda_lab import PDA_PRESETS, PdaLabError, check_pda_examples, steps, validate_manual_pda
from services.pda_simulator import run_pda


def words(alphabet, n=8):
    for k in range(n + 1):
        for t in itertools.product(alphabet, repeat=k):
            yield "".join(t)


DFA_PREDICATES = {
    "ends-with-1": lambda w: w.endswith("1"),
    "even-zeros": lambda w: w.count("0") % 2 == 0,
    "div-by-3": lambda w: int(w or "0", 2) % 3 == 0,
    "aaa-then-b": lambda w: w.startswith("aaa") and w.endswith("b"),
}


def balanced(w):
    depth = 0
    for c in w:
        depth += 1 if c == "(" else -1
        if depth < 0:
            return False
    return depth == 0


PDA_PREDICATES = {
    "anbn": lambda w: len(w) % 2 == 0 and w == "a" * (len(w) // 2) + "b" * (len(w) // 2),
    "wwr": lambda w: len(w) % 2 == 0 and w == w[::-1],
    "balanced": balanced,
}


@pytest.mark.parametrize("p", DFA_PRESETS, ids=[p["id"] for p in DFA_PRESETS])
def test_dfa_presets_accept_exactly_their_language(p):
    a = p["automaton"]
    assert set(DFA_PREDICATES) == {x["id"] for x in DFA_PRESETS}
    wrong = [w for w in words(a["alphabet"]) if accepts(a, w) != DFA_PREDICATES[p["id"]](w)]
    assert not wrong, wrong[:5]
    assert all(isinstance(t, str) for row in a["transitions"].values() for t in row.values())  # deterministic


@pytest.mark.parametrize("p", PDA_PRESETS, ids=[p["id"] for p in PDA_PRESETS])
def test_pda_presets_accept_exactly_their_language(p):
    assert set(PDA_PREDICATES) == {x["id"] for x in PDA_PRESETS}
    wrong = [w for w in words(p["pda"]["input_alphabet"], 8) if run_pda(p["pda"], w)[0] != PDA_PREDICATES[p["id"]](w)]
    assert not wrong, wrong[:5]


def test_pda_page_lists_the_presets(client):
    html = client.get("/pda").text
    assert all(f'"id": "{p["id"]}"' in html for p in PDA_PRESETS)


def test_dfa_page_lists_the_presets(client):
    html = client.get("/automaton").text
    assert all(f'"id": "{p["id"]}"' in html for p in DFA_PRESETS)


# ---------------- PDA: the path the student steps through ----------------

ANBN = PDA_PRESETS[0]["pda"]


def test_steps_follow_an_accepting_path_with_transition_indexes():
    res = steps(ANBN, "aabb")
    assert res["accepted"] and res["path"] == "accepting"
    assert [t["state"] for t in res["trace"]] == ["q0", "q0", "q0", "q1", "q1", "q1", "q2"]
    assert [t.get("transition_index") for t in res["trace"]] == [None, 0, 0, 1, 2, 2, 3]
    assert res["trace"][-1]["stack"] == ["Z"]


def test_rejected_word_shows_the_first_choice_path_and_why_it_stopped():
    res = steps(ANBN, "aab")
    assert not res["accepted"] and res["path"] == "first_choice" and res["stop_reason"] == "no_transition"


def test_steps_route(client):
    r = client.post("/pda/steps", json={"pda": ANBN, "word": ""})
    assert r.json()["ok"] and r.json()["accepted"] is True
    r = client.post("/pda/steps", json={"pda": {"type": "none"}, "word": "a"})
    assert r.status_code == 400 and "אוטומט מחסנית" in r.json()["message"]


# ---------------- PDA: manual editor ----------------

MANUAL = {"states": "q0, q1, q2", "start_state": "q0", "accept_states": "q2", "input_alphabet": "a, b",
          "stack_alphabet": "A", "initial_stack_symbol": "Z",
          "transitions": [{"from": "q0", "read": "a", "pop": "", "push": "A", "to": "q0"},
                          {"from": "q0", "read": "", "pop": "", "push": "", "to": "q1"},
                          {"from": "q1", "read": "b", "pop": "A", "push": "", "to": "q1"},
                          {"from": "q1", "read": "ε", "pop": "Z", "push": "Z", "to": "q2"}]}


def test_manual_pda_is_normalized_and_works():
    pda = validate_manual_pda(MANUAL)
    assert pda["type"] == "PDA" and pda["stack_alphabet"] == ["A", "Z"] and pda["accept_states"] == ["q2"]
    assert [t["_index"] for t in pda["transitions"]] == [0, 1, 2, 3]
    assert all(run_pda(pda, w)[0] == PDA_PREDICATES["anbn"](w) for w in words(["a", "b"], 6))


@pytest.mark.parametrize("change, message", [
    ({"states": ""}, "לפחות מצב"),
    ({"states": "q0 q0"}, "אותו שם"),
    ({"start_state": "x"}, "מצב ההתחלה"),
    ({"accept_states": "zz"}, "zz"),
    ({"input_alphabet": "ab"}, "תווים בודדים"),
    ({"input_alphabet": "ε"}, "תווים בודדים"),
    ({"transitions": [{"from": "q9", "read": "a", "pop": "", "push": "", "to": "q0"}]}, "q9"),
    ({"transitions": [{"from": "q0", "read": "c", "pop": "", "push": "", "to": "q0"}]}, "התו c"),
    ({"transitions": [{"from": "q0", "read": "a", "pop": "Q", "push": "", "to": "q0"}]}, "הסמל Q"),
    ({"transitions": [{"from": "q0", "read": "a", "pop": "", "push": "AQ", "to": "q0"}]}, "בדחיפה"),
])
def test_manual_pda_errors_are_hebrew(change, message):
    with pytest.raises(PdaLabError) as exc:
        validate_manual_pda({**MANUAL, **change})
    assert message in str(exc.value)


def test_normalize_route(client):
    assert client.post("/pda/normalize", json={"pda": MANUAL}).json()["ok"] is True
    r = client.post("/pda/normalize", json={"pda": {**MANUAL, "start_state": "x"}})
    assert r.status_code == 400 and "מצב ההתחלה" in r.json()["message"]


# ---------------- PDA: AI self-check ----------------

def test_pda_examples_check():
    good = dict(ANBN, simulation_examples={"accepted": ["", "ab"], "rejected": ["ba"]})
    assert check_pda_examples(good) == {"verified": True, "warnings": []}
    bad = dict(ANBN, simulation_examples={"accepted": ["ba"], "rejected": ["ab"]})
    assert check_pda_examples(bad)["warnings"] == ["המילה ba הייתה אמורה להתקבל, אבל האוטומט דוחה אותה.",
                                                   "המילה ab הייתה אמורה להידחות, אבל האוטומט מקבל אותה."]
    assert check_pda_examples(dict(ANBN, simulation_examples={}))["verified"] is False


def test_pda_generate_returns_the_check(client, fake_openai):
    raw = {k: v for k, v in ANBN.items()}
    raw["transitions"] = [{k: v for k, v in t.items() if k != "_index"} for t in ANBN["transitions"]]
    raw["simulation_examples"] = {"accepted": ["ab"], "rejected": ["aab", "ba"]}
    fake_openai["pda_service"].queue(raw)
    data = client.post("/pda/generate", data={"description": "aⁿbⁿ"}).json()
    assert data["type"] == "PDA" and data["verified"] is True and data["warnings"] == []


# ---------------- TM: manual editor validation ----------------

TM = {"states": ["q0", "qa"], "start_state": "q0", "accept_states": ["qa"], "reject_states": [],
      "input_alphabet": ["a"], "tape_alphabet": ["a", "_"], "blank": "_",
      "transitions": [{"from": "q0", "read": "a", "write": "a", "move": "R", "to": "q0"},
                      {"from": "q0", "read": "_", "write": "_", "move": "S", "to": "qa"}]}


def test_tm_validate_accepts_a_valid_machine(client):
    r = client.post("/tm/validate", json={"spec": TM})
    assert r.json()["ok"] and r.json()["spec"]["type"] == "TM"


@pytest.mark.parametrize("change, message", [
    ({"start_state": "x"}, "מצב ההתחלה"),
    ({"transitions": [{"from": "q0", "read": "a", "write": "a", "move": "R", "to": "zz"}]}, "מעבר למצב שלא הוגדר: zz."),
    ({"transitions": [{"from": "q0", "read": "a", "write": "a", "move": "X", "to": "q0"}]}, "L (שמאלה)"),
    ({"transitions": [{"from": "q0", "read": "a", "write": "a", "move": "R", "to": "q0"},
                      {"from": "q0", "read": "a", "write": "a", "move": "L", "to": "q0"}]}, "שני מעברים"),
    ({"input_alphabet": ["b"]}, "אלפבית הקלט"),
])
def test_tm_validate_errors_are_hebrew(client, change, message):
    r = client.post("/tm/validate", json={"spec": {**TM, **change}})
    assert r.status_code == 400 and message in r.json()["message"]
