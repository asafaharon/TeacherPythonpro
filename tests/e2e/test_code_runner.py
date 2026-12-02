"""
Student code runs in the browser (Pyodide in a Web Worker). Needs the Pyodide CDN;
skipped with a reason when it is unreachable. One page is reused so Pyodide loads once
(the infinite-loop case runs last because it terminates the worker).
"""
import json

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e

LOAD_TIMEOUT = 120_000  # first Pyodide download


def run_code(page, code, program_input="", timeout=LOAD_TIMEOUT):
    page.evaluate(f"ace.edit('editor').setValue({json.dumps(code)}, 1)")
    page.locator("#program-input").fill(program_input)
    page.locator("#run-code").click()
    # finished when the run button is enabled again
    expect(page.locator("#run-code")).to_be_enabled(timeout=timeout)
    return page.locator("#output").inner_text()


@pytest.fixture
def playground(page, server, pyodide_online, console_errors):
    page.goto(f"{server}/module/3")
    page.locator('.tp-tab[data-tab="exercises"]').click()
    expect(page.locator("#editor")).to_be_visible()
    yield page
    assert console_errors == []


def test_browser_python_runner(playground):
    page = playground

    # print, including Hebrew
    out = run_code(page, 'print("שלום", 2 + 3)')
    assert out.strip() == "שלום 5"

    # input(): one line per call, echoed like a terminal
    out = run_code(page, 'name = input("שם: ")\nage = int(input("גיל: "))\nprint(f"{name} {age + 1}")', "דנה\n14")
    assert out.splitlines() == ["שם: דנה", "גיל: 14", "דנה 15"]

    # missing input lines -> Hebrew message
    out = run_code(page, 'a = input("א: ")\nb = input("ב: ")', "רק אחת")
    assert "אין עוד שורות" in out and "קלט לתוכנית" in out

    # runtime error -> Hebrew message with line number
    out = run_code(page, 'x = 1\nprint(x / 0)')
    assert "חלוקה באפס בשורה 2 (ZeroDivisionError)" in out

    # syntax error
    out = run_code(page, 'print("x"')
    assert "שגיאת תחביר בשורה 1" in out

    # the server is not involved any more
    assert page.request.post(page.url.split("/module")[0] + "/run", data={"code": "print(1)"}).status == 410

    # stop button
    page.evaluate("ace.edit('editor').setValue('while True:\\n    pass', 1)")
    page.locator("#run-code").click()
    expect(page.locator("#stop-code")).to_be_enabled()
    expect(page.locator("#run-status")).to_contain_text("רץ", timeout=LOAD_TIMEOUT)
    expect(page.locator("#run-status")).to_have_class("tp-run-status is-running")  # styled chip with spinner
    page.locator("#stop-code").click()
    expect(page.locator("#output")).to_contain_text("ההרצה נעצרה")

    # infinite loop is stopped by the 10 s timeout (a fresh worker reloads Pyodide first)
    out = run_code(page, "while True:\n    pass", timeout=LOAD_TIMEOUT + 15_000)
    assert "יותר מ-10 שניות" in out and "לולאה אינסופית" in out

    # the runner still works afterwards
    out = run_code(page, "print('אחרי')")
    assert out.strip() == "אחרי"


def test_leaving_exercises_tab_removes_editor(page, server):
    page.goto(f"{server}/module/3")
    page.locator('.tp-tab[data-tab="exercises"]').click()
    expect(page.locator("#playground")).to_have_count(1)
    page.locator('.tp-tab[data-tab="theory"]').click()
    expect(page.locator("#playground")).to_have_count(0)
