"""
The only place that names OpenAI models. Every service asks model_for(<use>).

Each use has a default and an environment variable that overrides it, read on every
call (no restart of the code path needed, but the server reads .env only at start-up):

    MODEL_REGULARITY=<model name>   # in .env, or in the shell before starting the server

A test (tests/test_models_config.py) fails if a model name appears in any other file
under services/, routers/, templates/ or static/js/.
"""
import os

DEFAULT_MODELS = {
    "regularity_check": "gpt-4.1",
    "language_spec": "gpt-4.1",
    "dfa_build": "gpt-4.1",
    "pda_build": "gpt-4.1",
    "tm_build": "gpt-4o-mini",
    "ai_chat": "gpt-4o-mini",
}

ENV_VARS = {
    "regularity_check": "MODEL_REGULARITY",
    "language_spec": "MODEL_LANGUAGE_SPEC",
    "dfa_build": "MODEL_DFA",
    "pda_build": "MODEL_PDA",
    "tm_build": "MODEL_TM",
    "ai_chat": "MODEL_AI_CHAT",
}

# Older variable names that still work (checked after the MODEL_* name)
LEGACY_ENV_VARS = {
    "tm_build": "TM_MODEL",
}


def model_for(use: str) -> str:
    """Model name for one use; raises KeyError for an unknown use."""
    default = DEFAULT_MODELS[use]
    for var in (ENV_VARS[use], LEGACY_ENV_VARS.get(use)):
        value = (os.getenv(var) or "").strip() if var else ""
        if value:
            return value
    return default
