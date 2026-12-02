"""
Light load test, no external network: the OpenAI fake answers locally with an
artificial 0.3 s latency per call (E2E_FAKE_DELAY).

1. Against a real uvicorn server: 20 concurrent requests from one IP overlap in time
   (the event loop is not blocked), other requests are still served during the burst,
   and the per-IP limit lets exactly 10 through.
2. In-process with several client IPs: the limit is applied per IP.
"""
import asyncio
import importlib
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest

from services.e2e_fake_openai import FakeAsyncOpenAI
from services.rate_limit import MAX_REQS

from .conftest import start_server, stop_server

pytestmark = pytest.mark.e2e

DELAY = 0.3
BURST = 20


@pytest.fixture(scope="module")
def slow_server():
    proc, url = start_server({"E2E_FAKE_DELAY": str(DELAY)})
    yield url
    stop_server(proc)


def run_async(coro_factory):
    """asyncio.run in a worker thread: pytest-playwright keeps an event loop running
    in the main thread, where asyncio.run is not allowed."""
    with ThreadPoolExecutor(1) as pool:
        return pool.submit(lambda: asyncio.run(coro_factory())).result()


def _request(path):
    if path == "/ask_ai":
        return {"json": {"question": "שאלה", "module_id": 1}}
    return {"data": {"description": "מילים שמסתיימות ב-1"}}


async def _burst(url, path):
    async with httpx.AsyncClient(base_url=url, timeout=30) as ac:
        start = time.perf_counter()
        burst = asyncio.gather(*(ac.post(path, **_request(path)) for _ in range(BURST)))
        # while the burst is in flight, a page request must still be answered quickly
        await asyncio.sleep(0.05)
        t0 = time.perf_counter()
        page = await ac.get("/")
        page_latency = time.perf_counter() - t0
        responses = await burst
        return time.perf_counter() - start, page.status_code, page_latency, Counter(r.status_code for r in responses)


@pytest.mark.parametrize("path, llm_calls", [("/ask_ai", 1), ("/generate_automaton", 3)])
def test_burst_against_real_server(slow_server, path, llm_calls):
    elapsed, page_status, page_latency, statuses = run_async(lambda: _burst(slow_server, path))

    assert statuses == {200: MAX_REQS, 429: BURST - MAX_REQS}
    # sequential handling would need MAX_REQS * llm_calls * DELAY seconds
    sequential = MAX_REQS * llm_calls * DELAY
    assert elapsed < sequential * 0.6, f"{elapsed:.2f}s vs sequential {sequential:.2f}s"
    assert page_status == 200 and page_latency < 1.0, f"page took {page_latency:.2f}s during the burst"


# ---------- per-IP limits (in-process, distinct client addresses) ----------

@pytest.fixture
def fake_llm_everywhere(monkeypatch):
    monkeypatch.setenv("E2E_FAKE_DELAY", "0.05")
    for name in ("ai_service", "language_spec_service", "automaton_service"):
        monkeypatch.setattr(importlib.import_module(f"services.{name}"), "client", FakeAsyncOpenAI())


@pytest.mark.parametrize("path", ["/ask_ai", "/generate_automaton"])
def test_limit_is_per_ip(fake_llm_everywhere, path):
    from main import app

    ips = ["10.0.0.1", "10.0.0.2", "10.0.0.3", "10.0.0.4"]

    async def from_ip(ip):
        transport = httpx.ASGITransport(app=app, client=(ip, 5000))
        async with httpx.AsyncClient(transport=transport, base_url="http://test", timeout=30) as ac:
            rs = await asyncio.gather(*(ac.post(path, **_request(path)) for _ in range(MAX_REQS + 2)))
            return Counter(r.status_code for r in rs)

    async def scenario():
        return await asyncio.gather(*(from_ip(ip) for ip in ips))

    for ip, statuses in zip(ips, run_async(scenario)):
        assert statuses == {200: MAX_REQS, 429: 2}, (ip, statuses)
