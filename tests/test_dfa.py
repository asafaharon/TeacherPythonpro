import asyncio
import json
from unittest.mock import AsyncMock

import pytest

from services import automaton_service
from services.automaton_service import validate_and_fix_dfa
from services.dfa_validator import run_dfa, validate_dfa_against_spec


# ================= dfa_validator =================

@pytest.mark.parametrize("word, ok", [("1", True), ("01", True), ("", False), ("10", False)])
def test_run_dfa(ends_with_1_dfa, word, ok):
    assert run_dfa(ends_with_1_dfa, word) is ok


def test_run_dfa_symbol_outside_alphabet_rejects(ends_with_1_dfa):
    assert run_dfa(ends_with_1_dfa, "12") is False


def test_run_dfa_missing_transition_raises(ends_with_1_dfa):
    del ends_with_1_dfa["transitions"]["q1"]
    with pytest.raises(KeyError):
        run_dfa(ends_with_1_dfa, "11")


def test_score_perfect(ends_with_1_dfa):
    res = validate_dfa_against_spec(ends_with_1_dfa, {"accepted_examples": ["1", "01"], "rejected_examples": ["0", ""]})
    assert res == {"valid": True, "errors": [], "score": 100}


def test_score_deducts_15_per_error(ends_with_1_dfa):
    spec = {"accepted_examples": ["0"], "rejected_examples": ["1"]}
    res = validate_dfa_against_spec(ends_with_1_dfa, spec)
    assert res["score"] == 70 and res["valid"] is False
    assert [e["type"] for e in res["errors"]] == ["false_reject", "false_accept"]


def test_score_floors_at_zero(ends_with_1_dfa):
    res = validate_dfa_against_spec(ends_with_1_dfa, {"accepted_examples": ["0"] * 10})
    assert res["score"] == 0


def test_out_of_alphabet_example_counts_as_reject(ends_with_1_dfa):
    res = validate_dfa_against_spec(ends_with_1_dfa, {"accepted_examples": ["a"]})
    assert res["errors"][0]["type"] == "false_reject"


def test_no_examples_is_invalid(ends_with_1_dfa):
    res = validate_dfa_against_spec(ends_with_1_dfa, {})
    assert res["valid"] is False and res["score"] == 0 and res["errors"][0]["type"] == "no_examples"


# ================= automaton_service.validate_and_fix_dfa =================

def test_fix_completes_missing_transitions_with_trap():
    fixed = validate_and_fix_dfa({
        "alphabet": ["a", "b"], "states": ["q0", "q0", "q1"], "start_state": "q0",
        "accept_states": ["q1", "ghost"], "transitions": {"q0": {"a": "q1"}},
    })
    assert fixed["states"] == ["q0", "q1", "TRAP"]
    assert fixed["transitions"]["q0"] == {"a": "q1", "b": "TRAP"}
    assert fixed["transitions"]["q1"] == {"a": "TRAP", "b": "TRAP"}
    assert fixed["transitions"]["TRAP"] == {"a": "TRAP", "b": "TRAP"}
    assert fixed["accept_states"] == ["q1"]
    assert fixed["type"] == "DFA"


def test_fix_adds_undeclared_target_as_sink_and_inserts_start():
    fixed = validate_and_fix_dfa({
        "alphabet": ["0"], "states": ["q1"], "start_state": "q0",
        "transitions": {"q0": {"0": "qX"}, "q1": {"0": "q1"}},
    })
    assert fixed["states"][0] == "q0" and "qX" in fixed["states"]
    assert fixed["transitions"]["qX"] == {"0": "qX"}


def test_fix_defaults():
    fixed = validate_and_fix_dfa({})
    assert fixed["alphabet"] == ["0", "1"] and fixed["states"][0] == "q0" and fixed["start_state"] == "q0"


def test_fix_trap_marked_accepting_is_not_accepting():
    fixed = validate_and_fix_dfa({
        "alphabet": ["0"], "states": ["q0"], "start_state": "q0",
        "accept_states": ["TRAP", "q0"], "transitions": {},
    })
    assert fixed["accept_states"] == ["q0"]


def test_fix_declared_trap_is_never_accepting():
    fixed = validate_and_fix_dfa({
        "alphabet": ["0"], "states": ["q0", "TRAP"], "start_state": "q0",
        "accept_states": ["TRAP"], "transitions": {"q0": {"0": "TRAP"}, "TRAP": {"0": "TRAP"}},
    })
    assert fixed["accept_states"] == []


def test_fix_undeclared_sink_marked_accepting_is_not_accepting():
    fixed = validate_and_fix_dfa({
        "alphabet": ["0"], "states": ["q0"], "start_state": "q0",
        "accept_states": ["dead"], "transitions": {"q0": {"0": "dead"}},
    })
    assert "dead" in fixed["states"] and fixed["accept_states"] == []


def test_fix_sinks_are_added_in_deterministic_order():
    raw = {"alphabet": ["0", "1"], "states": ["q0"], "start_state": "q0",
           "transitions": {"q0": {"0": "z_sink", "1": "a_sink"}}}
    assert validate_and_fix_dfa(raw)["states"] == ["q0", "z_sink", "a_sink"]


# ================= automaton_service.generate_automaton_html =================

SPEC_ONE_ERROR = {"accepted_examples": ["1", "01", "0"], "rejected_examples": ["", "10"]}  # "0" is wrong -> 85


@pytest.fixture
def pipeline(monkeypatch, ends_with_1_dfa):
    mocks = {
        "check_language_regularity": AsyncMock(return_value={"is_regular": True, "reason": ""}),
        "build_language_spec": AsyncMock(return_value={"accepted_examples": ["1"], "rejected_examples": ["0"]}),
        "build_dfa_from_spec": AsyncMock(return_value=dict(ends_with_1_dfa)),
        "repair_dfa": AsyncMock(return_value=dict(ends_with_1_dfa)),
    }
    for name, m in mocks.items():
        monkeypatch.setattr(automaton_service, name, m)
    return mocks


def _run(desc="מילים שמסתיימות ב-1"):
    return json.loads(asyncio.run(automaton_service.generate_automaton_html(desc)).body)


def test_pipeline_non_regular(pipeline):
    pipeline["check_language_regularity"].return_value = {"is_regular": False, "reason": "pumping"}
    out = _run()
    assert out["status"] == "non_regular_language" and out["details"] == "pumping"
    pipeline["build_language_spec"].assert_not_called()


def test_pipeline_high_confidence(pipeline):
    out = _run()
    assert out["status"] == "high_confidence" and out["accuracy"] == 100 and out["source"] == "model"


def test_pipeline_low_confidence(pipeline):
    pipeline["build_language_spec"].return_value = {"accepted_examples": ["0", "00", "10"], "rejected_examples": []}
    out = _run()
    assert out["status"] == "low_confidence" and out["accuracy"] == 55 and "note" in out


def test_pipeline_perfect_score_skips_repair(pipeline):
    _run()
    pipeline["repair_dfa"].assert_not_called()


@pytest.fixture
def wrong_dfa(ends_with_1_dfa):
    """Accepts everything: fails every rejected example."""
    return {**ends_with_1_dfa, "accept_states": ["q0", "q1"]}


def test_pipeline_score_85_repairs_once_and_uses_better_result(pipeline, ends_with_1_dfa):
    pipeline["build_language_spec"].return_value = SPEC_ONE_ERROR
    pipeline["repair_dfa"].return_value = {**ends_with_1_dfa, "accept_states": ["q0", "q1"]}  # worse
    out = _run()
    pipeline["repair_dfa"].assert_called_once()
    assert out["accuracy"] == 85 and out["source"] == "model" and out["status"] == "approximate"


def test_pipeline_repair_that_improves_is_used(pipeline, wrong_dfa, ends_with_1_dfa):
    pipeline["build_dfa_from_spec"].return_value = dict(wrong_dfa)
    pipeline["build_language_spec"].return_value = {"accepted_examples": ["1"], "rejected_examples": ["0", "10", ""]}
    pipeline["repair_dfa"].return_value = dict(ends_with_1_dfa)
    out = _run()
    pipeline["repair_dfa"].assert_called_once()
    args = pipeline["repair_dfa"].call_args.args
    assert len(args[3]) == 3  # the validation errors are passed to the repair prompt
    assert out == {**out, "accuracy": 100, "source": "repaired", "status": "high_confidence", "warnings": []}


def test_pipeline_low_score_repaired_to_approximate(pipeline, wrong_dfa, ends_with_1_dfa):
    pipeline["build_dfa_from_spec"].return_value = dict(wrong_dfa)
    pipeline["build_language_spec"].return_value = {"accepted_examples": ["1"], "rejected_examples": ["0", "10", "", "00"]}
    # "contains a 1": wrong only on "10"
    pipeline["repair_dfa"].return_value = {**ends_with_1_dfa, "accept_states": ["q1"],
                                           "transitions": {"q0": {"0": "q0", "1": "q1"}, "q1": {"0": "q1", "1": "q1"}}}
    out = _run()
    # original: 4 errors -> 40; repaired accepts "10" only -> 85
    assert out["accuracy"] == 85 and out["source"] == "repaired" and out["status"] == "approximate"
    assert "note" not in out


def test_pipeline_repair_failure_keeps_original(pipeline):
    pipeline["build_language_spec"].return_value = SPEC_ONE_ERROR
    pipeline["repair_dfa"].side_effect = ValueError("bad json from model")
    out = _run()
    assert out["accuracy"] == 85 and out["source"] == "model"


@pytest.mark.parametrize("n_errors", range(1, 8))
def test_repair_attempted_at_most_once_for_any_imperfect_score(pipeline, n_errors):
    pipeline["build_language_spec"].return_value = {"accepted_examples": ["0"] * n_errors + ["1"], "rejected_examples": []}
    pipeline["repair_dfa"].return_value = {"alphabet": ["0", "1"], "states": ["q0"], "start_state": "q0"}
    _run()
    assert pipeline["repair_dfa"].call_count == 1


def test_repair_dfa_calls_model_and_fixes_output(fake_openai):
    fake = fake_openai["automaton_service"].queue({"alphabet": ["0"], "states": ["q0"], "start_state": "q0", "accept_states": ["TRAP"]})
    fixed = asyncio.run(automaton_service.repair_dfa("desc", {"a": 1}, {"states": []}, [{"type": "false_accept"}]))
    assert fixed["transitions"]["q0"] == {"0": "TRAP"} and fixed["accept_states"] == []
    assert "false_accept" in fake.calls[0]["messages"][1]["content"]


def test_dead_code_removed():
    for name in ("fallback_even_length_dfa", "is_non_regular_text", "check_regular_with_gpt",
                 "NON_REGULAR_KEYWORDS", "REPAIR_THRESHOLD"):
        assert not hasattr(automaton_service, name), name


# ================= LLM-backed helpers (mocked) =================

def test_build_dfa_from_spec_fixes_model_output(fake_openai):
    fake_openai["automaton_service"].queue({"alphabet": ["0"], "states": ["q0"], "start_state": "q0", "transitions": {}})
    dfa = asyncio.run(automaton_service.build_dfa_from_spec({"alphabet": ["0"]}))
    assert dfa["transitions"]["q0"] == {"0": "TRAP"}


def test_language_spec_defaults(fake_openai):
    from services.language_spec_service import build_language_spec
    fake_openai["language_spec_service"].queue({"alphabet": ["a"]})
    spec = asyncio.run(build_language_spec("x"))
    assert spec["accepted_examples"] == [] and spec["formal_rules"] == [] and spec["alphabet"] == ["a"]


def test_check_regularity_uses_chat_model_params(fake_openai):
    from services.language_spec_service import check_language_regularity
    fake = fake_openai["language_spec_service"].queue({"is_regular": True, "reason": "r"})
    assert asyncio.run(check_language_regularity("x")) == {"is_regular": True, "reason": "r"}
    call = fake.calls[0]
    assert call["model"] == "gpt-4.1"  # the default in services/models_config.py
    assert call["temperature"] == 0.0 and call["response_format"] == {"type": "json_object"}
    assert [m["role"] for m in call["messages"]] == ["system", "user"]
    assert "reasoning_effort" not in call
