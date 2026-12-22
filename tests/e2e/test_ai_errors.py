"""A retired / missing model shows a clear Hebrew message on the automata pages (no 500)."""
import pytest
from playwright.sync_api import expect

from services.ai_errors import MODEL_UNAVAILABLE
from services.e2e_fake_openai import MODEL_MISSING_HINT

pytestmark = pytest.mark.e2e


def expected_503_only(console_errors):
    """The browser logs every failed response; the 503 here is the one the test asked for."""
    return [e for e in console_errors if "status of 503" not in e]


@pytest.mark.parametrize("path, description", [
    ("/automaton", "מילים שמסתיימות ב-1"), ("/nfa", "מסתיימות ב-01"), ("/pda", "aⁿbⁿ"), ("/tm", "aⁿbⁿ cⁿ"),
])
def test_every_lab_shows_model_unavailable(page, server, console_errors, path, description):
    # the same place and the same message in all four labs (the shared AI tab)
    page.goto(server + path)
    page.locator("#description").fill(f"{description} {MODEL_MISSING_HINT}")
    page.locator("#aiButton").click()
    expect(page.locator("#aiStatus")).to_have_text("⚠️ " + MODEL_UNAVAILABLE)
    expect(page.locator("#aiCheck")).to_be_hidden()
    expect(page.locator("#aiButton")).to_be_enabled()
    assert expected_503_only(console_errors) == []
