import ast
import asyncio
import time
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest

from services import automaton_service, rate_limit
from services.rate_limit import MAX_REQS, WINDOW_SEC, rate_limited
from services.tm_language_library import get_language

ROOT = Path(__file__).resolve().parent.parent


# ================= limiter =================

def test_limit_per_bucket_and_ip():
    for _ in range(MAX_REQS):
        assert not rate_limited("1.1.1.1", "pda")
    assert rate_limited("1.1.1.1", "pda")
    assert not rate_limited("1.1.1.1", "tm")       # other bucket
    assert not rate_limited("2.2.2.2", "pda")      # other ip


def test_window_expires(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(rate_limit.time, "time", lambda: now[0])
    for _ in range(MAX_REQS):
        rate_limited("ip", "tm")
    assert rate_limited("ip", "tm")
    now[0] += WINDOW_SEC + 1
    assert not rate_limited("ip", "tm")


# ================= endpoints =================

@pytest.fixture
def cheap_dfa_pipeline(monkeypatch, ends_with_1_dfa):
    monkeypatch.setattr(automaton_service, "check_language_regularity", AsyncMock(return_value={"is_regular": True}))
    monkeypatch.setattr(automaton_service, "build_language_spec", AsyncMock(return_value={"accepted_examples": ["1"]}))
    monkeypatch.setattr(automaton_service, "build_dfa_from_spec", AsyncMock(side_effect=lambda spec: dict(ends_with_1_dfa)))


def test_generate_automaton_rate_limited(client, cheap_dfa_pipeline):
    for _ in range(MAX_REQS):
        assert client.post("/generate_automaton", data={"description": "x"}).status_code == 200
    r = client.post("/generate_automaton", data={"description": "x"})
    assert r.status_code == 429 and str(MAX_REQS) in r.json()["detail"]
    automaton_service.build_dfa_from_spec.assert_awaited()


def test_pda_generate_rate_limited(client, fake_openai, anbn_pda):
    fake_openai["pda_service"].queue(*[anbn_pda] * MAX_REQS)
    for _ in range(MAX_REQS):
        assert client.post("/pda/generate", data={"description": "x"}).status_code == 200
    r = client.post("/pda/generate", data={"description": "x"})
    body = r.json()
    # shape the PDA page already renders for "no PDA"
    assert r.status_code == 429 and body["type"] == "none" and str(MAX_REQS) in body["explanation"]


def test_pda_generate_and_simulate_shares_pda_bucket(client, fake_openai, anbn_pda):
    fake_openai["pda_service"].queue(*[anbn_pda] * MAX_REQS)
    for _ in range(MAX_REQS):
        client.post("/pda/generate", data={"description": "x"})
    r = client.post("/pda/generate_and_simulate/tree", json={"description": "x", "word": "ab"})
    assert r.status_code == 429


def test_tm_generate_rate_limited(client, fake_openai):
    fake_openai["tm_service"].queue(*[get_language("astar").spec] * MAX_REQS)
    for _ in range(MAX_REQS):
        assert client.post("/tm/generate", json={"language_description": "only a"}).json()["ok"] is True
    r = client.post("/tm/generate", json={"language_description": "only a"})
    # shape the TM page already renders: {ok: false, message}
    assert r.status_code == 429 and r.json()["ok"] is False and str(MAX_REQS) in r.json()["message"]


def test_buckets_are_independent_across_features(client, fake_openai, anbn_pda):
    fake_openai["ai_service"].queue(*["ok"] * MAX_REQS)
    for _ in range(MAX_REQS):
        client.post("/ask_ai", json={"question": "q"})
    assert client.post("/ask_ai", json={"question": "q"}).status_code == 429
    fake_openai["pda_service"].queue(anbn_pda)
    assert client.post("/pda/generate", data={"description": "x"}).status_code == 200


def test_rate_limited_request_does_not_call_openai(client, fake_openai):
    for _ in range(MAX_REQS):
        rate_limited("testclient", "tm")
    client.post("/tm/generate", json={"language_description": "only a"})
    assert fake_openai["tm_service"].calls == []


# ================= async: OpenAI calls no longer block the event loop =================

@pytest.mark.parametrize("service, method, url, kwargs", [
    ("pda_service", "post", "/pda/generate", {"data": {"description": "x"}}),
    ("tm_service", "post", "/tm/generate", {"json": {"language_description": "only a"}}),
    ("ai_service", "post", "/ask_ai", {"json": {"question": "q"}}),
])
def test_concurrent_requests_overlap(fake_openai, anbn_pda, service, method, url, kwargs):
    from main import app

    response = {"pda_service": anbn_pda, "tm_service": get_language("astar").spec, "ai_service": "ok"}[service]
    fake = fake_openai[service].queue(response, response)
    fake.delay = 0.4

    async def scenario():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
            start = time.perf_counter()
            r1, r2 = await asyncio.gather(*(getattr(ac, method)(url, **kwargs) for _ in range(2)))
            return time.perf_counter() - start, r1, r2

    elapsed, r1, r2 = asyncio.run(scenario())
    assert r1.status_code == r2.status_code == 200
    # sequential (blocking) would take >= 0.8s; overlapping awaits take ~0.4s
    assert elapsed < 0.75, f"requests did not overlap ({elapsed:.2f}s)"


@pytest.mark.parametrize("path", sorted((ROOT / "services").glob("*.py")), ids=lambda p: p.name)
def test_services_use_async_openai_client(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "openai":
            assert [a.name for a in node.names] == ["AsyncOpenAI"], path.name
        if isinstance(node, ast.Call) and getattr(node.func, "attr", None) == "create":
            # every client.chat.completions.create(...) must be awaited
            parents = [p for p in ast.walk(tree) if isinstance(p, ast.Await) and p.value is node]
            assert parents, f"{path.name}:{node.lineno} create() is not awaited"
