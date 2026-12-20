"""
NFA from a description (services/nfa_ai_service.py, POST /nfa/generate), always against a fake:
no test here reaches OpenAI (tests/conftest.py replaces the module's client).
"""
import asyncio
import json

import httpx
import openai
import pytest

from services import nfa_ai_service
from services.ai_errors import MODEL_UNAVAILABLE, SERVICE_UNAVAILABLE
from services.dfa_check import accepts
from services.e2e_fake_openai import ENDS_01_NFA, FakeAsyncOpenAI
from services.models_config import model_for
from services.nfa_lab import NfaLabError
from services.rate_limit import MAX_REQS

GOOD = {
    "is_regular": True, "alphabet": ["a", "b"], "states": ["x", "y"], "start_state": "x", "accept_states": ["y"],
    "transitions": {"x": {"a": ["x"], "ε": ["y"]}, "y": {"b": ["y"]}},
    "explanation": "x קורא a, ואז קופצים ב-ε ל-y שקורא b.",
    "accepted_examples": ["", "ab", "aabb"], "rejected_examples": ["ba"],
}


def _err(cls, status):
    req = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    return cls("boom sk-secret", response=httpx.Response(status, request=req), body=None)


# ---------------- the call ----------------

def test_generate_uses_gpt_4o_mini_through_chat_completion(fake_openai):
    fake = fake_openai["nfa_ai_service"].queue(GOOD)
    out = asyncio.run(nfa_ai_service.generate_nfa("  a* ואחריו b*  "))
    call = fake.calls[0]
    assert call["model"] == model_for("ai_chat") == "gpt-4o-mini"
    assert call["response_format"] == {"type": "json_object"} and call["temperature"] == 0.0
    assert "a* ואחריו b*" in call["messages"][-1]["content"]
    assert out["automaton"]["transitions"]["x"]["ε"] == ["y"]
    assert out["explanation"].startswith("x קורא") and out["warnings"] == []


@pytest.mark.parametrize("description, message", [("", "כתבו תיאור"), ("   ", "כתבו תיאור"), (None, "כתבו תיאור"),
                                                  ("א" * 501, "ארוך מדי")])
def test_bad_description_never_calls_the_model(fake_openai, description, message):
    with pytest.raises(NfaLabError) as exc:
        asyncio.run(nfa_ai_service.generate_nfa(description))
    assert message in str(exc.value)
    assert fake_openai["nfa_ai_service"].calls == []


# ---------------- validation of the model's answer ----------------

@pytest.mark.parametrize("content, message", [
    ("not json at all", "בפורמט הנכון"),
    ("[1, 2]", "בפורמט הנכון"),
    (json.dumps({**GOOD, "states": []}), "לפחות מצב"),
    (json.dumps({**GOOD, "start_state": "z"}), "מצב התחלה"),
    (json.dumps({**GOOD, "accept_states": ["z"]}), "מצב מקבל"),
    (json.dumps({**GOOD, "alphabet": ["ab"]}), "תו יחיד"),
    (json.dumps({**GOOD, "alphabet": ["a", "b", "c", "d", "e"]}), "עד 4"),
    (json.dumps({**GOOD, "states": [f"s{i}" for i in range(11)], "start_state": "s0", "accept_states": []}), "עד 10"),
    (json.dumps({**GOOD, "transitions": {"x": {"a": ["nowhere"]}}}), "nowhere"),
    (json.dumps({**GOOD, "transitions": {"x": {"c": ["y"]}}}), "הסימן c"),
    (json.dumps({**GOOD, "transitions": {"x": {"a": [3]}}}), "פורמט"),
    (json.dumps({"is_regular": False, "reason": "צריך לספור"}), "אינה רגולרית"),
])
def test_invalid_answers_become_hebrew_errors(fake_openai, content, message):
    fake_openai["nfa_ai_service"].queue(content)
    with pytest.raises(NfaLabError) as exc:
        asyncio.run(nfa_ai_service.generate_nfa("שפה כלשהי"))
    assert message in str(exc.value)


@pytest.mark.parametrize("alias", ["eps", "epsilon", "EPS", "", "λ"])
def test_epsilon_aliases_are_normalised(fake_openai, alias):
    fake_openai["nfa_ai_service"].queue({**GOOD, "transitions": {"x": {"a": ["x"], alias: ["y"]}, "y": {"b": ["y"]}}})
    out = asyncio.run(nfa_ai_service.generate_nfa("a* b*"))
    assert out["automaton"]["transitions"]["x"] == {"a": ["x"], "ε": ["y"]}


def test_string_targets_and_missing_explanation_are_accepted(fake_openai):
    raw = {k: v for k, v in GOOD.items() if k != "explanation"}
    fake_openai["nfa_ai_service"].queue({**raw, "transitions": {"x": {"a": "x", "ε": "y"}, "y": {"b": "y"}}})
    out = asyncio.run(nfa_ai_service.generate_nfa("a* b*"))
    assert out["automaton"]["transitions"]["x"] == {"a": ["x"], "ε": ["y"]} and out["explanation"] == ""


def test_the_models_own_examples_are_checked(fake_openai):
    fake_openai["nfa_ai_service"].queue({**GOOD, "accepted_examples": ["ab", "ba", 7, "zz"], "rejected_examples": ["b"]})
    out = asyncio.run(nfa_ai_service.generate_nfa("a* b*"))
    # "ba" should be accepted but is not; "b" should be rejected but is accepted; 7 and "zz" are ignored
    assert out["warnings"] == ["המילה ba הייתה אמורה להתקבל, אבל ה-NFA דוחה אותה.",
                               "המילה b הייתה אמורה להידחות, אבל ה-NFA מקבל אותה."]


# ---------------- the route ----------------

def test_route_returns_the_validated_nfa(client, fake_openai):
    fake_openai["nfa_ai_service"].queue(GOOD)
    r = client.post("/nfa/generate", json={"description": "a* ואחריו b*"})
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] and data["automaton"]["type"] == "NFA" and data["automaton"]["start_state"] == "x"


def test_route_invalid_answer_is_400_in_hebrew(client, fake_openai):
    fake_openai["nfa_ai_service"].queue({**GOOD, "transitions": {"x": {"a": ["nowhere"]}}})
    r = client.post("/nfa/generate", json={"description": "x"})
    assert r.status_code == 400 and r.json()["ok"] is False
    assert "ה-AI החזיר אוטומט לא תקין" in r.json()["message"]


def test_route_validates_the_body(client):
    assert client.post("/nfa/generate", json={"description": "x" * 2001}).status_code == 422
    r = client.post("/nfa/generate", json={})
    assert r.status_code == 400 and "כתבו תיאור" in r.json()["message"]


@pytest.mark.parametrize("error, status, message", [
    (_err(openai.NotFoundError, 404), 503, MODEL_UNAVAILABLE),
    (_err(openai.AuthenticationError, 401), 503, SERVICE_UNAVAILABLE),
    (_err(openai.RateLimitError, 429), 503, SERVICE_UNAVAILABLE),
    (openai.APIConnectionError(request=httpx.Request("POST", "https://x")), 503, SERVICE_UNAVAILABLE),
    (_err(openai.InternalServerError, 500), 502, SERVICE_UNAVAILABLE),
])
def test_route_openai_errors_are_hebrew_json(client, fake_openai, caplog, error, status, message):
    fake_openai["nfa_ai_service"].queue(error)
    r = client.post("/nfa/generate", json={"description": "x"})
    assert r.status_code == status
    assert r.json()["ok"] is False and r.json()["message"] == message
    assert "sk-secret" not in caplog.text


def test_lab_keeps_working_when_ai_fails(client, fake_openai):
    fake_openai["nfa_ai_service"].queue(_err(openai.AuthenticationError, 401))
    assert client.post("/nfa/generate", json={"description": "x"}).status_code == 503
    body = {"automaton": ENDS_01_NFA}
    assert client.post("/nfa/subset", json=body).json()["ok"] is False  # "eps" is the model's spelling, not the editor's
    a = {**ENDS_01_NFA, "transitions": {"s": {"ε": ["p"]}, "p": {"0": ["p", "q"], "1": ["p"]}, "q": {"1": ["r"]}}}
    assert client.post("/nfa/subset", json={"automaton": a}).json()["ok"]
    assert client.post("/nfa/simulate", json={"automaton": a, "word": "01"}).json()["accepted"]
    assert client.get("/nfa").status_code == 200


def test_route_rate_limit(client, fake_openai):
    fake_openai["nfa_ai_service"].queue(*[GOOD] * MAX_REQS)
    codes = [client.post("/nfa/generate", json={"description": "a* b*"}).status_code for _ in range(MAX_REQS + 1)]
    assert codes == [200] * MAX_REQS + [429]
    r = client.post("/nfa/generate", json={"description": "a* b*"})
    assert r.status_code == 429 and "חרגת מהמגבלה" in r.json()["message"]
    # the other features keep their own quota, and the non-AI routes have none
    assert client.post("/nfa/subset", json={"automaton": {**GOOD}}).status_code == 200


# ---------------- the browser tests' fake ----------------

@pytest.mark.parametrize("description, expect", [
    ("מסתיימות ב-01", "ok"), ("e2e-invalid-nfa", "אוטומט לא תקין"), ("e2e-not-json", "בפורמט הנכון"),
    ("a^n b^n", "אינה רגולרית"),
])
def test_e2e_fake_nfa_answers_go_through_the_same_validation(monkeypatch, description, expect):
    monkeypatch.setattr(nfa_ai_service, "client", FakeAsyncOpenAI())
    if expect == "ok":
        out = asyncio.run(nfa_ai_service.generate_nfa(description))
        nfa = out["automaton"]
        assert out["warnings"] == [] and nfa["transitions"]["s"] == {"ε": ["p"]}
        assert accepts(nfa, "1101") and not accepts(nfa, "10")
    else:
        with pytest.raises(NfaLabError) as exc:
            asyncio.run(nfa_ai_service.generate_nfa(description))
        assert expect in str(exc.value)
