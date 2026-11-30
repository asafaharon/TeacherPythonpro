import copy

import pytest

from services.tm_language_library import get_language
from services.tm_simulator import (
    TMSpecError,
    init_config,
    run_tm,
    snapshot_window,
    step_tm,
    validate_tm_spec,
)


@pytest.fixture
def astar():
    return copy.deepcopy(get_language("astar").spec)


# ---------- validate_tm_spec ----------

def test_valid_spec_passes(astar):
    validate_tm_spec(astar)


@pytest.mark.parametrize(
    "mutate, msg",
    [
        (lambda s: s.update(type="DFA"), "type"),
        (lambda s: s.update(states=[]), "states"),
        (lambda s: s.update(start_state="nope"), "start_state"),
        (lambda s: s.update(blank="__"), "blank"),
        (lambda s: s.update(tape_alphabet=["a", "b"]), "blank must appear"),
        (lambda s: s.update(input_alphabet=["a", "z"]), "subset"),
        (lambda s: s.update(transitions="oops"), "list"),
        (lambda s: s["transitions"][0].update({"from": "ghost"}), "from"),
        (lambda s: s["transitions"][0].update(to="ghost"), "to"),
        (lambda s: s["transitions"][0].update(read="ab"), "read must be 1 char"),
        (lambda s: s["transitions"][0].update(write=""), "write must be 1 char"),
        (lambda s: s["transitions"][0].update(read="z"), "not in tape_alphabet"),
        (lambda s: s["transitions"][0].update(move="X"), "move"),
        (lambda s: s.update(accept_states=["ghost"]), "accept_states"),
        (lambda s: s.update(reject_states=["ghost"]), "reject_states"),
    ],
)
def test_invalid_spec_rejected(astar, mutate, msg):
    mutate(astar)
    with pytest.raises(TMSpecError, match=msg):
        validate_tm_spec(astar)


def test_nondeterminism_rejected(astar):
    astar["transitions"].append({"from": "q0", "read": "a", "to": "qr", "write": "a", "move": "S"})
    with pytest.raises(TMSpecError, match="non-deterministic"):
        validate_tm_spec(astar)


def test_malformed_transition_wrapped_as_spec_error(astar):
    astar["transitions"] = [None]
    with pytest.raises(TMSpecError, match="Invalid TM spec"):
        validate_tm_spec(astar)


# ---------- config / window ----------

def test_init_config_and_window():
    cfg = init_config("ab", blank="_", start_state="q0")
    assert cfg == {"state": "q0", "head": 0, "step": 0, "tape": {0: "a", 1: "b"}}
    win = snapshot_window(cfg["tape"], 0, "_", radius=1)
    assert [c["symbol"] for c in win] == ["_", "a", "b"]
    assert [c["is_head"] for c in win] == [False, True, False]


# ---------- step_tm ----------

def test_step_sequence_until_accept(astar):
    cfg = init_config("a", "_", "q0")
    r1 = step_tm(astar, cfg)
    assert r1["halted"] is False and r1["accepted"] is None
    assert r1["transition"] == {"from": "q0", "read": "a", "to": "q0", "write": "a", "move": "R"}
    assert r1["config"]["head"] == 1 and r1["config"]["step"] == 1

    r2 = step_tm(astar, r1["config"])
    assert r2["halted"] is True and r2["accepted"] is True and r2["reason"] == "transition"

    r3 = step_tm(astar, r2["config"])
    assert r3["reason"] == "accept_state" and r3["accepted"] is True


def test_step_reject_state(astar):
    r = step_tm(astar, {"state": "qr", "head": 0, "step": 3, "tape": {}})
    assert r["halted"] and r["accepted"] is False and r["reason"] == "reject_state"


def test_step_stuck_no_transition(astar):
    # 'c' is not on the machine's alphabet, so there is no transition for it
    r = step_tm(astar, init_config("c", "_", "q0"))
    assert r["halted"] and r["accepted"] is False and r["reason"] == "stuck_no_transition"


def test_step_accepts_string_tape_keys_from_json(astar):
    r = step_tm(astar, {"state": "q0", "head": 0, "step": 0, "tape": {"0": "a"}})
    assert r["config"]["tape"] == {0: "a"}


def test_writing_blank_keeps_tape_sparse():
    spec = {
        "type": "TM", "states": ["q0", "qa"], "input_alphabet": ["a"],
        "tape_alphabet": ["a", "_"], "blank": "_", "start_state": "q0",
        "accept_states": ["qa"], "reject_states": [],
        "transitions": [{"from": "q0", "read": "a", "to": "qa", "write": "_", "move": "L"}],
    }
    r = step_tm(spec, init_config("a", "_", "q0"))
    assert r["config"]["tape"] == {} and r["config"]["head"] == -1


# ---------- run_tm ----------

def test_run_accept_and_reject(astar):
    ok = run_tm(astar, "aaa")
    assert ok["halted"] and ok["accepted"] is True and len(ok["trace"]) == 4
    bad = run_tm(astar, "ab")
    assert bad["halted"] and bad["accepted"] is False


def test_run_stuck(astar):
    res = run_tm(astar, "c")
    assert res["reason"] == "stuck_no_transition" and res["accepted"] is False


def test_run_max_steps_reached():
    loop = {
        "type": "TM", "states": ["q0"], "input_alphabet": [], "tape_alphabet": ["_"],
        "blank": "_", "start_state": "q0", "accept_states": [], "reject_states": [],
        "transitions": [{"from": "q0", "read": "_", "to": "q0", "write": "_", "move": "R"}],
    }
    res = run_tm(loop, "", max_steps=25)
    assert res["halted"] is False and res["reason"] == "max_steps_reached"
    assert len(res["trace"]) == 25


def test_run_validates_spec(astar):
    astar["type"] = "x"
    with pytest.raises(TMSpecError):
        run_tm(astar, "a")
