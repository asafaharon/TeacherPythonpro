"""
Shared test fixtures.

Every service module creates a module-level `client = OpenAI(...)` at import time,
so a dummy key is set before anything is imported, and an autouse fixture replaces
each `client` with a fake. A test that triggers an OpenAI call it did not script
fails loudly instead of reaching the network.
"""
import asyncio
import json
import os
from types import SimpleNamespace

os.environ["OPENAI_API_KEY"] = "test-key-not-real"  # must precede service imports

import pytest

SERVICES_WITH_CLIENT = [
    "services.ai_service",
    "services.language_spec_service",
    "services.automaton_service",
    "services.pda_service",
    "services.tm_service",
    "services.nfa_ai_service",
]


class FakeCompletions:
    def __init__(self, name):
        self.name = name
        self.responses = []
        self.calls = []
        self.delay = 0.0

    def queue(self, *responses):
        """Queue responses: a str/dict becomes message content, an Exception is raised."""
        for r in responses:
            self.responses.append(json.dumps(r, ensure_ascii=False) if isinstance(r, dict) else r)
        return self

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.delay:
            await asyncio.sleep(self.delay)  # simulate network latency without blocking the loop
        if not self.responses:
            raise AssertionError(f"Unexpected OpenAI call in {self.name}")
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=r))])


class FakeClient:
    def __init__(self, name):
        self.chat = SimpleNamespace(completions=FakeCompletions(name))

    @property
    def completions(self):
        return self.chat.completions


@pytest.fixture(autouse=True)
def fake_openai(monkeypatch):
    """Map of short service name -> FakeCompletions, e.g. fake_openai["pda_service"]."""
    import importlib

    fakes = {}
    for mod_name in SERVICES_WITH_CLIENT:
        mod = importlib.import_module(mod_name)
        fake = FakeClient(mod_name)
        monkeypatch.setattr(mod, "client", fake)
        fakes[mod_name.split(".")[-1]] = fake.completions
    return fakes


@pytest.fixture(autouse=True)
def default_models(monkeypatch):
    """Ignore MODEL_* / TM_MODEL from the developer's shell or .env: tests see the defaults."""
    from services import models_config

    for var in [*models_config.ENV_VARS.values(), *models_config.LEGACY_ENV_VARS.values()]:
        monkeypatch.delenv(var, raising=False)


@pytest.fixture(autouse=True)
def reset_in_memory_state():
    from services import module_service, rate_limit

    rate_limit.RATE_LIMIT.clear()
    module_service.MODULE_SUMMARY_CACHE.clear()
    yield
    rate_limit.RATE_LIMIT.clear()
    module_service.MODULE_SUMMARY_CACHE.clear()


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from main import app

    return TestClient(app)


# ---------- reusable automata ----------

@pytest.fixture
def anbn_pda():
    """Normalized NPDA for { a^n b^n | n >= 0 }, accept by final state."""
    return {
        "type": "PDA",
        "input_alphabet": ["a", "b"],
        "stack_alphabet": ["Z", "A"],
        "states": ["q0", "q1", "q2"],
        "start_state": "q0",
        "accept_states": ["q2"],
        "initial_stack_symbol": "Z",
        "transitions": [
            {"from": "q0", "to": "q0", "read": "a", "pop": "", "push": ["A"], "_index": 0},
            {"from": "q0", "to": "q1", "read": "", "pop": "", "push": [], "_index": 1},
            {"from": "q1", "to": "q1", "read": "b", "pop": "A", "push": [], "_index": 2},
            {"from": "q1", "to": "q2", "read": "", "pop": "Z", "push": ["Z"], "_index": 3},
        ],
    }


@pytest.fixture
def ends_with_1_dfa():
    return {
        "type": "DFA",
        "alphabet": ["0", "1"],
        "states": ["q0", "q1"],
        "start_state": "q0",
        "accept_states": ["q1"],
        "transitions": {"q0": {"0": "q0", "1": "q1"}, "q1": {"0": "q0", "1": "q1"}},
    }
