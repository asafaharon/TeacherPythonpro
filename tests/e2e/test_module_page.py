import html
import json
import re
from pathlib import Path

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e

def tab_to(page, browser_name, target):
    """Move keyboard focus to the next link with Tab. Safari (WebKit) skips links on Tab by
    default (only buttons and fields are reached; on a Mac Option+Tab reaches links, which
    the Windows WebKit build has no equivalent of), so there the link is focused directly."""
    if browser_name == "webkit":
        target.focus()
    else:
        page.keyboard.press("Tab")


ROOT = Path(__file__).resolve().parents[2]
MODULES = [1, 11, 19]
TABS = ["theory", "examples", "exercises", "quiz", "ai"]


def module_json(i):
    return json.loads((ROOT / "static" / "content" / f"module-{i}" / "module.json").read_text(encoding="utf-8"))


def open_tab(page, tab):
    page.locator(f'.tp-tab[data-tab="{tab}"]').click()
    expect(page.locator(f'.tp-tab[data-tab="{tab}"]')).to_have_attribute("aria-selected", "true")


@pytest.mark.parametrize("mid", MODULES)
def test_theory_is_shown_on_load(page, server, console_errors, mid):
    page.goto(f"{server}/module/{mid}")
    data = module_json(mid)
    expect(page.locator("#module-title")).to_have_text(data["title"])
    expect(page.locator("#module-id")).to_have_text(f"#{mid}")
    expect(page.locator('.tp-tab[data-tab="theory"]')).to_have_attribute("aria-selected", "true")
    expect(page.locator("#tab-content h2").first).to_be_visible()
    expect(page.locator("#tab-content")).not_to_contain_text("בחרו כרטיסייה")
    assert console_errors == []


@pytest.mark.parametrize("mid", MODULES)
def test_all_five_tabs_render(page, server, console_errors, mid):
    page.goto(f"{server}/module/{mid}")
    content = page.locator("#tab-content")
    for tab in TABS:
        open_tab(page, tab)
        expect(content).not_to_be_empty()
        text = content.inner_text()
        assert "[object Object]" not in text and "לא נמצא תוכן" not in text, tab
        # the code editor belongs to the exercises tab only
        expect(page.locator("#playground")).to_have_count(1 if tab == "exercises" else 0)
    assert console_errors == []


@pytest.mark.parametrize("mid", MODULES)
def test_examples_render_code_and_headings(page, server, mid):
    page.goto(f"{server}/module/{mid}")
    open_tab(page, "examples")
    data = module_json(mid)
    headings = [e for e in data["examples"] if e.startswith("#")]
    expect(page.locator("#tab-content .tp-example pre")).to_have_count(len(data["examples"]) - len(headings))
    expect(page.locator("#tab-content h2.tp-md-h3")).to_have_count(len(headings))
    assert "###" not in page.locator("#tab-content").inner_text()


@pytest.mark.parametrize("mid", MODULES)
def test_show_solution(page, server, mid):
    page.goto(f"{server}/module/{mid}")
    open_tab(page, "exercises")
    data = module_json(mid)
    expect(page.locator(".tp-exercise")).to_have_count(len(data["exercises"]))
    solution = page.locator("#solution-0")
    expect(solution).to_be_hidden()
    page.locator('.show-solution[data-ex="0"]').click()
    expect(solution).to_be_visible()
    expect(solution).to_have_text(data["exercises"][0]["solution"])


@pytest.mark.parametrize("mid", MODULES)
def test_quiz_scoring_and_feedback(page, server, console_errors, mid):
    page.goto(f"{server}/module/{mid}")
    open_tab(page, "quiz")
    quiz = module_json(mid)["quizzes"][0]
    n = len(quiz["questions"])
    expect(page.locator(".tp-question")).to_have_count(n)

    # all correct except question 0 (wrong answer) and question 1 (left empty)
    for i, q in enumerate(quiz["questions"]):
        if i == 1:
            continue
        choice = (q["answer"] + 1) % len(q["options"]) if i == 0 else q["answer"]
        page.locator(f'input[name="q{i}"][value="{choice}"]').check()
    page.locator("#finish-quiz").click()

    expect(page.locator("#quiz-result")).to_have_text(f"ענית נכון על {n - 2} מתוך {n} שאלות.")
    expect(page.locator("#feedback-0")).to_contain_text("לא נכון")
    expect(page.locator("#feedback-0")).to_contain_text(quiz["questions"][0]["options"][quiz["questions"][0]["answer"]])
    expect(page.locator("#feedback-1")).to_contain_text("לא נבחרה תשובה")
    expect(page.locator("#feedback-2")).to_contain_text("נכון")

    # progress: the module list shows the last score
    page.goto(server + "/modules")
    badge = page.locator(f'#modules-list a[href="/module/{mid}"] .tp-progress-badge')
    expect(badge).to_contain_text(f"{n - 2}/{n}")
    assert console_errors == []


def test_last_tab_is_restored(page, server):
    page.goto(f"{server}/module/11")
    open_tab(page, "quiz")
    page.reload()
    expect(page.locator('.tp-tab[data-tab="quiz"]')).to_have_attribute("aria-selected", "true")
    expect(page.locator(".tp-question").first).to_be_visible()


def test_opened_module_is_marked_in_list(page, server):
    page.goto(server + "/modules")
    expect(page.locator('#modules-list a[href="/module/7"] .tp-progress-badge')).to_have_count(0)
    page.goto(f"{server}/module/7")
    expect(page.locator("#tab-content h2").first).to_be_visible()
    page.goto(server + "/modules")
    expect(page.locator('#modules-list a[href="/module/7"] .tp-progress-badge')).to_have_text("✓")


def test_prev_next_navigation(page, server):
    page.goto(f"{server}/module/1")
    expect(page.locator("#go-prev")).to_be_hidden()
    page.locator("#go-next").click()
    expect(page).to_have_url(f"{server}/module/2")
    page.goto(f"{server}/module/19")
    expect(page.locator("#go-next")).to_be_hidden()
    page.locator("#go-prev").click()
    expect(page).to_have_url(f"{server}/module/18")


def test_breadcrumbs_skip_link_and_mobile_header(page, server, console_errors, browser_name):
    page.goto(server + "/automata/module/2")
    crumbs = page.get_by_role("navigation", name="פירורי לחם")
    expect(crumbs.locator('[aria-current="page"]')).to_have_text("אוטומט לא-דטרמיניסטי (NFA) ומעברי ε")
    expect(crumbs.get_by_role("link")).to_have_text(["דף הבית", "מסלול האוטומטים"])
    expect(page.get_by_role("navigation", name="ניווט באתר").locator('[aria-current="page"]')).to_have_text("📚 אוטומטים")
    # the skip link is the first stop of the keyboard and moves focus past the header
    tab_to(page, browser_name, page.locator(".tp-skip"))
    skip = page.locator(".tp-skip")
    expect(skip).to_be_focused()
    page.wait_for_function("() => document.querySelector('.tp-skip').getBoundingClientRect().top >= 0")  # visible
    page.keyboard.press("Enter")
    expect(page).to_have_url(server + "/automata/module/2#main")
    # phone width: nothing wider than the screen, the site nav scrolls inside itself
    page.set_viewport_size({"width": 375, "height": 800})
    assert page.evaluate("document.documentElement.scrollWidth") <= 375
    crumbs.get_by_role("link", name="מסלול האוטומטים").click()
    expect(page).to_have_url(server + "/automata")
    assert console_errors == []


def test_python_code_is_highlighted_without_changing_text(page, server, console_errors):
    data = module_json(1)
    page.goto(server + "/module/1")
    page.locator('.tp-tab[data-tab="examples"]').click()
    code = page.locator("#tab-content pre > code").first
    expect(code.locator(".tp-tok-builtin").first).to_have_text("print")
    expect(code.locator(".tp-tok-comment").first).to_be_visible()
    # the text of every block is exactly the course's
    texts = page.locator("#tab-content pre > code").all_text_contents()
    expected = re.findall(r"<pre[^>]*><code>(.*?)</code></pre>", "".join(data["examples"]), re.S)
    assert expected
    assert texts == [html.unescape(t) for t in expected]
    color = code.locator(".tp-tok-builtin").first.evaluate("el => getComputedStyle(el).color")
    assert color == "rgb(125, 211, 252)"  # --tok-builtin
    assert console_errors == []


def test_quiz_question_code_is_a_highlighted_block(page, server, console_errors):
    data = module_json(11)
    q = data["quizzes"][0]["questions"][2]
    assert "code" in q
    page.goto(server + "/module/11")
    page.locator('.tp-tab[data-tab="quiz"]').click()
    question = page.locator(".tp-question").nth(2)
    block = question.locator("pre.tp-quiz-code code")
    expect(block).to_have_text(q["code"])  # multi-line, exactly the course's code
    expect(block.locator(".tp-tok-keyword").first).to_have_text("def")
    assert block.evaluate("el => getComputedStyle(el.parentNode).direction") == "ltr"
    question.locator(f'input[value="{q["answer"]}"]').check()
    page.locator("#finish-quiz").click()
    expect(question.locator(".tp-feedback")).to_have_text("נכון ✅")
    # questions without code have no block
    assert page.locator(".tp-question").nth(0).locator("pre").count() == ("code" in data["quizzes"][0]["questions"][0])
    assert console_errors == []
