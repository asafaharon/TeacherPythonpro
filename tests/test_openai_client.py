"""The client factory and the E2E fake (used only with E2E_FAKE_OPENAI=1)."""
import asyncio
import importlib
import json

import pytest
from openai import AsyncOpenAI

from services import openai_client
from services.e2e_fake_openai import FakeAsyncOpenAI, respond


def test_production_client_is_real_async_openai(monkeypatch):
    monkeypatch.delenv("E2E_FAKE_OPENAI", raising=False)
    assert isinstance(openai_client.make_openai_client(), AsyncOpenAI)


@pytest.mark.parametrize("value", ["", "0", "true", "yes"])
def test_only_exact_flag_enables_fake(monkeypatch, value):
    monkeypatch.setenv("E2E_FAKE_OPENAI", value)
    assert isinstance(openai_client.make_openai_client(), AsyncOpenAI)


def test_flag_enables_fake(monkeypatch):
    monkeypatch.setenv("E2E_FAKE_OPENAI", "1")
    assert isinstance(openai_client.make_openai_client(), FakeAsyncOpenAI)


def test_unrecognised_prompt_fails_loudly():
    with pytest.raises(ValueError):
        respond([{"role": "user", "content": "something else"}])


# --- the fake's answers are valid for the real services (same pipeline the browser tests use) ---

@pytest.fixture
def fake_everywhere(monkeypatch):
    monkeypatch.setenv("E2E_FAKE_OPENAI", "1")
    mods = ["ai_service", "language_spec_service", "automaton_service", "pda_service", "tm_service"]
    for name in mods:
        monkeypatch.setattr(importlib.import_module(f"services.{name}"), "client", FakeAsyncOpenAI())


def test_fake_dfa_pipeline_is_high_confidence(fake_everywhere):
    from services.automaton_service import generate_automaton_html
    out = json.loads(asyncio.run(generate_automaton_html("מילים שמסתיימות ב-1")).body)
    assert out["status"] == "high_confidence" and out["accuracy"] == 100


def test_fake_dfa_non_regular(fake_everywhere):
    from services.automaton_service import generate_automaton_html
    out = json.loads(asyncio.run(generate_automaton_html("a^n b^n")).body)
    assert out["status"] == "non_regular_language"


def test_fake_palindrome_pda_shows_nondeterminism(fake_everywhere):
    from services.npda_tree_engine import run_npda_with_tree
    from services.pda_service import generate_pda
    from services.pda_simulator import run_pda_first_choice
    pda = asyncio.run(generate_pda("פלינדרום זוגי"))
    assert run_pda_first_choice(pda, "abba")["accepted"] is False
    assert run_npda_with_tree(pda, "abba")["accepted"] is True


@pytest.mark.parametrize("desc, start", [("a^n b^n c^n", "qS"), ("only a", "q0")])
def test_fake_tm_is_valid(fake_everywhere, desc, start):
    from services.tm_service import generate_tm_from_nl
    spec = asyncio.run(generate_tm_from_nl(desc))
    assert spec["type"] == "TM" and spec["start_state"] == start and spec["explanation_he"]


def test_fake_chat_xss_payload(fake_everywhere):
    assert "<script>" in respond([{"role": "system", "content": "עוזר בלמידת פייתון"},
                                  {"role": "user", "content": "שאלה: XSS please\n\nתקציר"}])
