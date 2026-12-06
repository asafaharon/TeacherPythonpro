"""
OpenAI failures (retired model, bad key, quota, network, other API status) on every
route that calls the model: JSON with a plain Hebrew message and 503/502, never a 500.
"""
import asyncio
import logging

import httpx
import openai
import pytest

from services.ai_errors import MODEL_UNAVAILABLE, SERVICE_UNAVAILABLE, AIServiceError, chat_completion
from services.e2e_fake_openai import model_not_found
from services.tm_language_library import get_language

REQ = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
SECRET = "sk-proj-abc123SECRET"


def status_error(cls, code):
    return cls(f"Error code: {code} - Incorrect API key provided: {SECRET}",
               response=httpx.Response(code, request=REQ), body=None)


# route -> (fake service that is called first, request kwargs, page-specific fields to check)
ROUTES = {
    "/generate_automaton": ("language_spec_service", {"data": {"description": "מילים שמסתיימות ב-1"}},
                            {"type": "none", "status": "ai_error", "user_message": MODEL_UNAVAILABLE}),
    "/pda/generate": ("pda_service", {"data": {"description": "a^n b^n"}},
                      {"type": "none", "explanation": MODEL_UNAVAILABLE, "source": "ai_error"}),
    "/pda/generate_and_simulate/tree": ("pda_service", {"json": {"description": "a^n b^n", "word": "ab"}},
                                        {"accepted": False, "error": MODEL_UNAVAILABLE}),
    "/tm/generate": ("tm_service", {"json": {"language_description": "a^n b^n"}}, {"ok": False}),
    "/nfa/generate": ("nfa_ai_service", {"json": {"description": "מסתיימות ב-01"}}, {"ok": False}),
    "/ask_ai": ("ai_service", {"json": {"question": "מה זה print?", "module_id": 1}},
                {"detail": MODEL_UNAVAILABLE}),
}


@pytest.mark.parametrize("route", ROUTES)
def test_model_not_found_returns_hebrew_json_503(route, client, fake_openai):
    service, kwargs, fields = ROUTES[route]
    fake_openai[service].queue(model_not_found("o3-mini"))
    r = client.post(route, **kwargs)
    assert r.status_code == 503
    assert r.headers["content-type"].startswith("application/json")
    body = r.json()
    assert body["error_kind"] == "model_not_found" and body["message"] == MODEL_UNAVAILABLE
    assert body.items() >= fields.items()


@pytest.mark.parametrize("error, kind, status", [
    (status_error(openai.AuthenticationError, 401), "auth", 503),
    (status_error(openai.RateLimitError, 429), "rate_limit", 503),
    (openai.APIConnectionError(request=REQ), "connection", 503),
    (openai.APITimeoutError(request=REQ), "connection", 503),
    (status_error(openai.InternalServerError, 500), "api_error", 502),
    (status_error(openai.BadRequestError, 400), "api_error", 502),
])
@pytest.mark.parametrize("route", ROUTES)
def test_other_openai_errors(route, error, kind, status, client, fake_openai):
    service, kwargs, _ = ROUTES[route]
    fake_openai[service].queue(error)
    r = client.post(route, **kwargs)
    assert r.status_code == status
    assert r.json()["error_kind"] == kind and r.json()["message"] == SERVICE_UNAVAILABLE


def test_dfa_later_step_failure_is_also_reported(client, fake_openai):
    """Regularity passes, the SPEC call hits a retired model."""
    fake_openai["language_spec_service"].queue({"is_regular": True, "reason": ""}, model_not_found("gpt-x"))
    r = client.post("/generate_automaton", data={"description": "x"})
    assert r.status_code == 503 and r.json()["user_message"] == MODEL_UNAVAILABLE


def test_dfa_repair_failure_keeps_the_first_dfa(client, fake_openai, ends_with_1_dfa):
    """The optional repair step failing should not throw away a DFA we already have."""
    spec = {"alphabet": ["0", "1"], "accepted_examples": ["1"], "rejected_examples": ["1"]}  # forces score < 95
    fake_openai["language_spec_service"].queue({"is_regular": True, "reason": ""}, spec)
    fake_openai["automaton_service"].queue(ends_with_1_dfa, model_not_found("gpt-x"))
    r = client.post("/generate_automaton", data={"description": "x"})
    assert r.status_code == 200 and r.json()["type"] == "DFA" and r.json()["source"] == "model"


def test_tm_repair_call_failure_is_reported(client, fake_openai):
    fake_openai["tm_service"].queue("not json", model_not_found("gpt-x"))
    r = client.post("/tm/generate", json={"language_description": "a^n b^n"})
    assert r.status_code == 503 and r.json() == {
        "ok": False, "error_kind": "model_not_found", "message": MODEL_UNAVAILABLE,
    }


def test_successful_calls_are_unchanged(client, fake_openai):
    fake_openai["tm_service"].queue(dict(get_language("astar").spec))
    assert client.post("/tm/generate", json={"language_description": "a* only"}).json()["ok"] is True


def test_log_names_type_and_model_but_not_the_key(fake_openai, caplog, monkeypatch):
    monkeypatch.setenv("MODEL_PDA", "retired-model")
    fake = fake_openai["pda_service"].queue(status_error(openai.AuthenticationError, 401))
    caplog.set_level(logging.INFO)
    with pytest.raises(AIServiceError) as info:
        asyncio.run(chat_completion(fake_client(fake), "pda_build", messages=[]))
    assert info.value.model == "retired-model" and info.value.kind == "auth"
    logged = "\n".join(r.getMessage() for r in caplog.records)
    assert "AuthenticationError" in logged and "retired-model" in logged and "pda_build" in logged
    assert SECRET not in logged and "sk-" not in logged


def test_route_logs_do_not_leak_the_key(client, fake_openai, caplog):
    caplog.set_level(logging.DEBUG)
    for route, (service, kwargs, _) in ROUTES.items():
        fake_openai[service].queue(status_error(openai.AuthenticationError, 401))
        client.post(route, **kwargs)
    assert SECRET not in caplog.text


def test_non_openai_errors_are_not_wrapped(fake_openai):
    fake = fake_openai["pda_service"].queue(ValueError("boom"))
    with pytest.raises(ValueError):
        asyncio.run(chat_completion(fake_client(fake), "pda_build", messages=[]))


def fake_client(completions):
    from types import SimpleNamespace
    return SimpleNamespace(chat=SimpleNamespace(completions=completions))


# ---------- the e2e fake ----------

def test_e2e_fake_raises_model_not_found():
    from services.e2e_fake_openai import MODEL_MISSING_HINT, FakeAsyncOpenAI
    fake = FakeAsyncOpenAI()
    with pytest.raises(openai.NotFoundError) as info:
        asyncio.run(fake.chat.completions.create(
            model="o3-mini", messages=[{"role": "user", "content": f"x {MODEL_MISSING_HINT}"}]))
    assert info.value.status_code == 404 and "o3-mini" in str(info.value)
