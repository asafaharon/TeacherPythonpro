"""services/models_config.py: defaults, environment overrides, and no model names anywhere else."""
import asyncio
import re
from pathlib import Path

import pytest

from services.models_config import DEFAULT_MODELS, ENV_VARS, model_for

ROOT = Path(__file__).resolve().parent.parent
USES = ["regularity_check", "language_spec", "dfa_build", "pda_build", "tm_build", "ai_chat"]

# A quoted string that starts like an OpenAI model id: "gpt-4.1", 'o3-mini', "o1", "chatgpt-4o-latest", ...
MODEL_LITERAL = re.compile(r"""["'](?:gpt-|chatgpt-|o\d+(?:-[\w.-]*)?["']|text-davinci|davinci|babbage)""")

SCANNED = (
    sorted((ROOT / "services").glob("*.py"))
    + sorted((ROOT / "routers").glob("*.py"))
    + [ROOT / "main.py"]
    + sorted((ROOT / "templates").glob("*.html"))
    + sorted((ROOT / "static" / "js").glob("*.js"))
)


def test_every_use_has_a_default_and_an_env_var():
    assert set(DEFAULT_MODELS) == set(ENV_VARS) == set(USES)
    assert all(v.startswith("MODEL_") for v in ENV_VARS.values())
    assert ENV_VARS["regularity_check"] == "MODEL_REGULARITY"


@pytest.mark.parametrize("use", USES)
def test_default_and_override(use, monkeypatch):
    assert model_for(use) == DEFAULT_MODELS[use]
    monkeypatch.setenv(ENV_VARS[use], "  my-model  ")
    assert model_for(use) == "my-model"
    monkeypatch.setenv(ENV_VARS[use], "")
    assert model_for(use) == DEFAULT_MODELS[use]  # empty value = not set


def test_legacy_tm_model_still_works(monkeypatch):
    monkeypatch.setenv("TM_MODEL", "legacy-tm")
    assert model_for("tm_build") == "legacy-tm"
    monkeypatch.setenv("MODEL_TM", "new-tm")
    assert model_for("tm_build") == "new-tm"  # the new name wins


def test_unknown_use():
    with pytest.raises(KeyError):
        model_for("nope")


def test_pattern_finds_model_literals():
    for s in ['model="gpt-4.1"', "m = 'o3-mini'", '"o1"', '"chatgpt-4o-latest"']:
        assert MODEL_LITERAL.search(s), s
    for s in ['"o"', '"options"', '"gpt"', 'id="modelStatus"', '"output"']:
        assert not MODEL_LITERAL.search(s), s


@pytest.mark.parametrize("path", SCANNED, ids=lambda p: str(p.relative_to(ROOT)))
def test_no_hard_coded_model_outside_config(path):
    if path.name == "models_config.py":
        return
    hits = [
        f"{path.name}:{n}: {line.strip()}"
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if MODEL_LITERAL.search(line)
    ]
    assert not hits, "model names belong in services/models_config.py:\n" + "\n".join(hits)


# ---------- each service asks the config ----------

def _run_each_service(fake_openai):
    from services import automaton_service, language_spec_service, pda_service, tm_service
    from services.tm_language_library import get_language

    fake_openai["language_spec_service"].queue({"is_regular": True, "reason": ""}, {"alphabet": ["0"]})
    asyncio.run(language_spec_service.check_language_regularity("x"))
    asyncio.run(language_spec_service.build_language_spec("x"))
    fake_openai["automaton_service"].queue({"type": "DFA"}, {"type": "DFA"})
    asyncio.run(automaton_service.build_dfa_from_spec({}))
    asyncio.run(automaton_service.repair_dfa("x", {}, {}, []))
    fake_openai["pda_service"].queue({"type": "none"})
    asyncio.run(pda_service.generate_pda("x"))
    fake_openai["tm_service"].queue(dict(get_language("astar").spec))
    asyncio.run(tm_service.generate_tm_from_nl("a*"))
    return {name: [c["model"] for c in fake.calls] for name, fake in fake_openai.items() if fake.calls}


def test_services_use_configured_models(fake_openai, monkeypatch, client):
    for use, var in ENV_VARS.items():
        monkeypatch.setenv(var, f"cfg-{use}")
    fake_openai["ai_service"].queue("x")
    client.post("/ask_ai", json={"question": "q", "module_id": 1})
    fake_openai["nfa_ai_service"].queue("{}")
    client.post("/nfa/generate", json={"description": "x"})
    models = _run_each_service(fake_openai)
    assert models == {
        "ai_service": ["cfg-ai_chat"],
        "language_spec_service": ["cfg-regularity_check", "cfg-language_spec"],
        "automaton_service": ["cfg-dfa_build", "cfg-dfa_build"],
        "pda_service": ["cfg-pda_build"],
        "tm_service": ["cfg-tm_build"],
        "nfa_ai_service": ["cfg-ai_chat"],  # the NFA lab uses the gpt-4o-mini entry of ai_chat
    }
