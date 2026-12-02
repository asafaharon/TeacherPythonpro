"""AI chat on the module page, against the deterministic fake (no network)."""
import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e


def ask(page, question):
    before = page.locator("#ai-messages .tp-msg--ai").count()
    page.locator("#ai-question").fill(question)
    page.locator("#ai-send").click()
    expect(page.locator("#ai-messages .tp-msg--ai")).to_have_count(before + 1)
    return page.locator("#ai-messages .tp-msg--ai").last


@pytest.fixture
def chat(page, server, console_errors):
    page.goto(f"{server}/module/1")
    page.locator('.tp-tab[data-tab="ai"]').click()
    expect(page.locator("#ai-question")).to_be_visible()
    yield page
    assert console_errors == []


def test_ask_and_get_answer_with_code_block(chat):
    reply = ask(chat, "מה עושה print?")
    expect(chat.locator("#ai-messages .tp-msg--user").last).to_have_text("מה עושה print?")
    expect(reply).to_contain_text("print מדפיס טקסט למסך")
    expect(reply.locator("pre code")).to_have_text("print('שלום')")
    expect(chat.locator("#ai-send")).to_be_enabled()


def test_script_and_onerror_in_answer_are_shown_as_text(chat):
    reply = ask(chat, "xss")
    expect(reply).to_contain_text("<script>window.__xss = 1</script>")
    expect(reply).to_contain_text('<img src=x onerror="window.__xss = 2">')
    assert reply.locator("script, img").count() == 0
    chat.wait_for_timeout(300)  # give a would-be onerror a chance to fire
    assert chat.evaluate("window.__xss") is None


def test_rate_limit_message(chat, console_errors):
    # this module's server is shared by the tests above; keep asking until the limit hits
    for _ in range(12):
        reply = ask(chat, "עוד שאלה")
        if "חרגת מהמגבלה" in reply.inner_text():
            break
    expect(reply).to_contain_text("חרגת מהמגבלה (10 בקשות / 5 דקות)")
    # the browser logs every 4xx response; the 429 here is the expected one
    console_errors[:] = [e for e in console_errors if "status of 429" not in e]
