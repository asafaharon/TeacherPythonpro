"""
Single place that creates the OpenAI client for every service.

Production: AsyncOpenAI with OPENAI_API_KEY.
No key at all (OPENAI_API_KEY missing or empty): a stand-in whose every call fails like a
rejected key (openai.AuthenticationError). AsyncOpenAI itself raises already when it is
created without a key, and the services create their client at import time, so without
this the whole server would not start; now it starts, every AI route answers with its
usual Hebrew "שירות ה-AI לא זמין כרגע" (services/ai_errors.py), and the pages that do not
need AI (the units, the NFA lab's editor, run and subset construction) work as usual.
End-to-end tests only: when E2E_FAKE_OPENAI=1 the services get a deterministic,
offline fake (services/e2e_fake_openai.py) instead. Nothing else changes.
"""
import os
from types import SimpleNamespace

import httpx
import openai
from openai import AsyncOpenAI


def fake_enabled() -> bool:
    return os.getenv("E2E_FAKE_OPENAI") == "1"


def missing_key_error() -> openai.AuthenticationError:
    request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    body = {"message": "OPENAI_API_KEY is not set", "code": "missing_api_key"}
    return openai.AuthenticationError("OPENAI_API_KEY is not set", response=httpx.Response(401, request=request),
                                      body=body)


class _NoKeyCompletions:
    async def create(self, **kwargs):
        raise missing_key_error()


class NoKeyClient:
    """Stand-in for AsyncOpenAI when there is no API key: every call is an AuthenticationError."""

    def __init__(self):
        self.chat = SimpleNamespace(completions=_NoKeyCompletions())


def make_openai_client():
    if fake_enabled():
        from services.e2e_fake_openai import FakeAsyncOpenAI
        return FakeAsyncOpenAI()
    key = (os.getenv("OPENAI_API_KEY") or "").strip()
    if not key:
        return NoKeyClient()
    return AsyncOpenAI(api_key=key)
