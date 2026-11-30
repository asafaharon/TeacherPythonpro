"""
Single place that creates the OpenAI client for every service.

Production: AsyncOpenAI with OPENAI_API_KEY.
End-to-end tests only: when E2E_FAKE_OPENAI=1 the services get a deterministic,
offline fake (services/e2e_fake_openai.py) instead. Nothing else changes.
"""
import os

from openai import AsyncOpenAI


def fake_enabled() -> bool:
    return os.getenv("E2E_FAKE_OPENAI") == "1"


def make_openai_client():
    if fake_enabled():
        from services.e2e_fake_openai import FakeAsyncOpenAI
        return FakeAsyncOpenAI()
    return AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
