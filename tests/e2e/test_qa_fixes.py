"""
Browser regression tests for the QA findings of 22.12.2026 (Phase A): the Hebrew 404 page, the
four-lab copy and the footer. The lab findings (TM input change without Reset, the step cap and
the AI checks, the empty word in every lab, stale results) moved to tests/e2e/test_labs.py and
tests/e2e/test_nfa_lab.py with the unified labs.
"""
from datetime import date

import pytest
from playwright.sync_api import expect

from tests.e2e.conftest import start_server, stop_server

pytestmark = pytest.mark.e2e


@pytest.fixture(scope="module")
def server(browser_name):
    """One server per browser: the AI routes' rate limits are not shared by the three engines."""
    proc, url = start_server()
    yield url
    stop_server(proc)


# ---------------- 7. Hebrew 404 ----------------

@pytest.mark.parametrize("path, message", [
    ("/no-such-page", "הכתובת שביקשת לא קיימת באתר"),
    ("/module/999", "אין מודול פייתון מספר 999"),
    ("/automata/module/999", "אין יחידה מספר 999"),
])
def test_unknown_page_shows_the_hebrew_404(page, server, console_errors, path, message):
    response = page.goto(server + path)
    assert response.status == 404
    expect(page).to_have_title("TeacherPython • הדף לא נמצא")
    expect(page.locator("h1")).to_have_text("הדף לא נמצא (404)")
    expect(page.locator("main")).to_contain_text(message)
    assert page.locator("html").get_attribute("dir") == "rtl"
    expect(page.locator("main button, main input, main select")).to_have_count(0)
    page.locator('main a[href="/modules"]').click()
    expect(page).to_have_url(server + "/modules")
    # the 404 of the document itself is the expected outcome here
    assert [e for e in console_errors if "404" not in e] == []


def test_api_404_stays_json(page, server):
    page.goto(server + "/about")  # same origin; fetch() sends Accept: */*, like the pages' API calls
    body = page.evaluate("async () => { const r = await fetch('/no-such-page'); return [r.status, await r.json()]; }")
    assert body == [404, {"detail": "Not Found"}]


# ---------------- 1 + 3. copy and footer ----------------

def test_home_and_about_count_four_labs_and_show_the_year(page, server, console_errors):
    page.goto(server + "/")
    expect(page.locator("#track-automata .tp-track-count")).to_contain_text("· 4 מעבדות")
    expect(page.locator("#track-automata")).to_contain_text("NFA")
    expect(page.locator(".tp-footer")).to_contain_text(f"© {date.today().year} TeacherPython")
    page.goto(server + "/about")
    expect(page.locator("main")).to_contain_text("ארבע מעבדות: DFA, NFA, אוטומט מחסנית (PDA) ומכונת טיורינג")
    for path in ("/nfa", "/tm", "/module/1"):
        page.goto(server + path)
        expect(page.locator(".tp-footer")).to_have_count(1)
    assert console_errors == []
