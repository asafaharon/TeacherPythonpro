"""Automata track pilot (DFA module): listing, tabs, and building a DFA in the editor."""
import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e


def test_home_lists_automata_track(page, server, console_errors):
    page.goto(server + "/modules")
    item = page.locator("#automata-list .tp-list-item")
    expect(item).to_have_count(2)
    expect(item.first.locator("a")).to_have_attribute("href", "/automata/module/1")
    expect(item.first).to_contain_text("אוטומט סופי דטרמיניסטי (DFA)")
    expect(item.nth(1)).to_contain_text("NFA")
    expect(item.first).to_contain_text("תיכון + תואר ראשון")
    # the Python list and its filters are unaffected
    expect(page.locator("#modules-list .tp-list-item")).to_have_count(19)
    assert console_errors == []


def test_pilot_module_tabs(page, server, console_errors):
    page.goto(server + "/automata/module/1")
    expect(page.locator("#module-title")).to_have_text("אוטומט סופי דטרמיניסטי (DFA)")
    expect(page.locator(".tp-extension")).to_be_visible()  # university extension in theory
    expect(page.locator('.tp-tab[data-tab="ai"]')).to_be_hidden()

    page.locator('.tp-tab[data-tab="examples"]').click()
    expect(page.locator("#tab-content table.tp-dfa-table")).to_have_count(6)  # one per example graph
    expect(page.locator("#tab-content h2.tp-md-h3")).to_have_count(6)

    page.locator('.tp-tab[data-tab="exercises"]').click()
    expect(page.locator(".tp-exercise")).to_have_count(16)
    expect(page.locator(".tp-dfa-editor")).to_have_count(12)  # build, fix and complete_table
    expect(page.locator(".show-hint")).to_have_count(16)
    expect(page.locator("#playground")).to_have_count(0)  # no Python editor in this track
    expect(page.locator(".tp-ext-badge")).to_have_count(8)

    page.locator('.tp-tab[data-tab="quiz"]').click()
    expect(page.locator(".tp-question")).to_have_count(10)
    assert "[object Object]" not in page.locator("#tab-content").inner_text()
    assert console_errors == []


def set_transition(editor, frm, symbol, to):
    editor.locator(f'select.dfa-target[data-from="{frm}"][data-symbol="{symbol}"]').select_option(to)


def test_build_dfa_in_editor_and_check(page, server, console_errors):
    page.goto(server + "/automata/module/1")
    page.locator('.tp-tab[data-tab="exercises"]').click()
    editor = page.locator("#dfa-editor-a1-01")  # exercise 1: words that start with 1
    result = editor.locator(".tp-dfa-result")

    editor.locator(".dfa-states").fill("s, yes")
    editor.locator(".dfa-apply").click()
    expect(editor.locator("tbody tr")).to_have_count(2)
    editor.get_by_label("מצב התחלה: s").check()
    editor.get_by_label("מצב מקבל: yes").check()
    set_transition(editor, "s", "1", "yes")
    set_transition(editor, "yes", "0", "yes")
    # forgot yes --1--> yes: the checker finds the shortest word that shows it
    editor.locator(".dfa-check").click()
    expect(result).to_have_text('❌ עדיין לא: המילה "11" צריכה להתקבל, אבל האוטומט שלך דוחה אותה.')

    set_transition(editor, "yes", "1", "yes")
    editor.locator(".dfa-check").click()
    expect(result).to_have_text("✅ נכון! האוטומט שלך מקבל בדיוק את אותה שפה כמו הפתרון.")

    # adding a state keeps the existing choices; s->0 stays empty (= trap) and is still correct
    editor.locator(".dfa-states").fill("s, yes, dead")
    editor.locator(".dfa-apply").click()
    expect(editor.get_by_label("מצב מקבל: yes")).to_be_checked()
    editor.locator(".dfa-check").click()
    expect(result).to_contain_text("✅ נכון!")

    # marking the start state as accepting is caught on the empty word
    editor.get_by_label("מצב מקבל: s").check()
    editor.locator(".dfa-check").click()
    expect(result).to_contain_text("ε (המילה הריקה) צריכה להידחות")

    # the solution is available as text
    page.locator('.show-solution[data-ex="a1-01"]').click()
    expect(page.locator("#solution-a1-01")).to_contain_text("δ(s,0) = dead")
    assert console_errors == []


def test_state_names_are_not_html(page, server, console_errors):
    page.goto(server + "/automata/module/1")
    page.locator('.tp-tab[data-tab="exercises"]').click()
    editor = page.locator("#dfa-editor-a1-02")
    editor.locator(".dfa-states").fill("<img/src=x/onerror=window.__xss=1>")
    editor.locator(".dfa-apply").click()
    expect(editor.locator("tbody th")).to_have_text("<img/src=x/onerror=window.__xss=1>")
    assert editor.locator("img").count() == 0
    assert page.evaluate("window.__xss") is None
    assert console_errors == []


def test_progress_marker_for_automata_module(page, server):
    page.goto(server + "/automata/module/1")
    expect(page.locator("#tab-content h2").first).to_be_visible()
    page.goto(server + "/modules")
    expect(page.locator('#automata-list a[href="/automata/module/1"] .tp-progress-badge')).to_have_text("✓")
    # the Python module with the same number is not marked
    expect(page.locator('#modules-list a[href="/module/1"] .tp-progress-badge')).to_have_count(0)
