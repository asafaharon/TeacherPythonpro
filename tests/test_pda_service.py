import asyncio

import pytest

from services.pda_service import (
    _normalize_pda,
    _normalize_push_list,
    _normalize_symbol,
    generate_pda,
    simulate_pda_word,
)


@pytest.mark.parametrize("raw", [None, "", "ε", "eps", "epsilon", "  ε  "])
def test_symbol_epsilon_variants(raw):
    assert _normalize_symbol(raw) == ""


def test_symbol_non_epsilon():
    assert _normalize_symbol(" a ") == "a"
    assert _normalize_symbol(5) == "5"
    assert _normalize_symbol("ε", allow_epsilon=False) == "ε"


@pytest.mark.parametrize(
    "raw, expected",
    [
        (None, []),
        ("", []),
        ("ε", []),
        ("epsilon", []),
        ("AZ", ["A", "Z"]),
        ("A Z", ["A", "Z"]),
        (["A", "ε", "", None, "eps", "Z"], ["A", "Z"]),
        ({"A": 1}, []),
    ],
)
def test_push_list(raw, expected):
    assert _normalize_push_list(raw) == expected


def test_normalize_pda_full():
    raw = {
        "type": "PDA",
        "input_alphabet": ["a", "a", "b"],
        "stack_alphabet": ["A"],
        "states": ["q0", "q1", "q1"],
        "start_state": "s",
        "accept_states": ["q1", "ghost"],
        "transitions": [
            {"from": "s", "to": "q0", "read": "ε", "pop": "eps", "push": "AZ"},
            {"to": "q1"},  # malformed, skipped
            {"from": "q0", "to": "q1", "read": "a", "pop": "A"},
        ],
    }
    pda = _normalize_pda(raw)
    assert pda["input_alphabet"] == ["a", "b"]
    assert pda["states"] == ["s", "q0", "q1"]
    assert pda["accept_states"] == ["q1"]
    assert pda["initial_stack_symbol"] == "Z" and pda["stack_alphabet"] == ["A", "Z"]
    t0, t1 = pda["transitions"]
    assert t0 == {"from": "s", "to": "q0", "read": "", "pop": "", "push": ["A", "Z"], "_index": 0}
    assert t1["push"] == []
    # _index keeps the ORIGINAL position, so a skipped transition leaves a gap
    assert [t["_index"] for t in pda["transitions"]] == [0, 2]


def test_normalize_defaults_accept_to_start():
    pda = _normalize_pda({"type": "PDA", "states": [], "accept_states": ["ghost"]})
    assert pda["states"] == ["q0"] and pda["accept_states"] == ["q0"]


def test_normalize_none_type():
    pda = _normalize_pda({"type": "none", "explanation": "לא CFL"})
    assert pda["type"] == "none" and pda["explanation"] == "לא CFL" and pda["accuracy"] == 0


def test_generate_pda_uses_model_and_normalizes(fake_openai, anbn_pda):
    fake_openai["pda_service"].queue({**anbn_pda, "transitions": [{"from": "q0", "to": "q1", "read": "ε"}]})
    pda = asyncio.run(generate_pda("a^n b^n"))
    assert pda["type"] == "PDA" and pda["transitions"][0]["read"] == ""
    assert fake_openai["pda_service"].calls[0]["response_format"] == {"type": "json_object"}


def test_generate_pda_handles_api_error(fake_openai):
    fake_openai["pda_service"].queue(RuntimeError("boom"))
    pda = asyncio.run(generate_pda("x"))
    assert pda["type"] == "none" and pda["source"] == "error"


def test_simulate_pda_word(anbn_pda):
    res = asyncio.run(simulate_pda_word(anbn_pda, "ab"))
    assert res["accepted"] is True and res["trace"]


# ---------- push order: prompt, comments and simulator agree ----------

def test_prompt_states_first_push_symbol_is_top(fake_openai, anbn_pda):
    fake = fake_openai["pda_service"].queue(anbn_pda)
    asyncio.run(generate_pda("x"))
    system = fake.calls[0]["messages"][0]["content"]
    assert "FIRST element ends up on TOP" in system
    assert "BOTTOM to TOP" not in system and "bottom-to-top" not in fake.calls[0]["messages"][1]["content"]


def test_simulator_follows_prompt_convention():
    """pop Z, push [A, Z]  (AZ): A must be on top, Z below it."""
    from services.pda_simulator import run_pda
    pda = {"type": "PDA", "states": ["q0", "q1"], "start_state": "q0", "accept_states": ["q1"],
           "initial_stack_symbol": "Z",
           "transitions": [{"from": "q0", "to": "q1", "read": "", "pop": "Z", "push": ["A", "Z"]}]}
    _, trace = run_pda(pda, "")
    assert trace[-1]["stack"][-1] == "A" and trace[-1]["stack"][-2] == "Z"
