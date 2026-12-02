"""A retired / missing model shows a clear Hebrew message on the automata pages (no 500)."""
import pytest
from playwright.sync_api import expect

from services.ai_errors import MODEL_UNAVAILABLE
from services.e2e_fake_openai import MODEL_MISSING_HINT

pytestmark = pytest.mark.e2e


def expected_503_only(console_errors):
    """The browser logs every failed response; the 503 here is the one the test asked for."""
    return [e for e in console_errors if "status of 503" not in e]


def test_dfa_page_shows_model_unavailable(page, server, console_errors):
    page.goto(server + "/automaton")
    page.locator("#description").fill(f"מילים שמסתיימות ב-1 {MODEL_MISSING_HINT}")
    with page.expect_response("**/generate_automaton") as resp:
        page.locator("#automatonForm button[type=submit]").click()
    assert resp.value.status == 503
    expect(page.locator("#errorBox")).to_be_visible()
    expect(page.locator("#errorBox")).to_have_text(MODEL_UNAVAILABLE)
    expect(page.locator("#loading")).to_be_hidden()
    expect(page.locator("#result")).to_be_hidden()
    assert expected_503_only(console_errors) == []


def test_pda_page_shows_model_unavailable(page, server, console_errors):
    page.goto(server + "/pda")
    page.locator("#description").fill(f"aⁿbⁿ {MODEL_MISSING_HINT}")
    page.locator("#pdaForm button[type=submit]").click()
    expect(page.locator("#cy")).to_contain_text(MODEL_UNAVAILABLE)
    assert expected_503_only(console_errors) == []


def test_tm_page_shows_model_unavailable(page, server, console_errors):
    page.goto(server + "/tm")
    page.locator("#langDesc").fill(f"aⁿbⁿ {MODEL_MISSING_HINT}")
    page.locator("#generateBtn").click()
    expect(page.locator("#errorBox")).to_have_text(MODEL_UNAVAILABLE)
    expect(page.locator("#modelStatus")).to_have_text("לא ניתן לייצר מודל.")
    assert expected_503_only(console_errors) == []
