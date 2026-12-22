"""
Browser regression tests for the QA findings of 22.12.2026 (Phase A): TM input change without
Reset, the step cap and the generation check, the empty word (empty field and ε) in all four
labs, the NFA AI warnings and the stale word, the Hebrew 404 page, the four-lab copy and the
footer. The server runs with the deterministic fake model (E2E_FAKE_OPENAI=1).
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


# ---------------- 4. TM: a new input never reuses the old tape ----------------

def load_tm_example(page, server, lang_id="astar"):
    page.goto(server + "/tm")
    page.locator(f'#exampleSelect option[value="{lang_id}"]').wait_for(state="attached")
    page.locator("#exampleSelect").select_option(lang_id)
    page.locator("#loadExampleBtn").click()
    expect(page.locator("#curStatus")).to_have_text("Ready")
    page.locator("#delay").fill("0")


def test_tm_changing_the_input_without_reset_gives_the_right_verdict(page, server, console_errors):
    load_tm_example(page, server)  # a*
    page.locator("#inputStr").fill("")
    page.locator("#runBtn").click()
    expect(page.locator("#curStatus")).to_have_text("ACCEPT ✅")  # ε is in a*
    # the QA repro: change the input to b and press Run without Reset
    page.locator("#inputStr").fill("b")
    expect(page.locator("#curStatus")).to_have_text("")  # the old verdict is gone at once
    page.locator("#runBtn").click()
    expect(page.locator("#curStatus")).to_have_text("REJECT ❌")
    # and back: Step (not only Run) also starts from the new input
    page.locator("#inputStr").fill("ε")
    page.locator("#stepBtn").click()
    expect(page.locator("#curStatus")).to_have_text("ACCEPT ✅")
    # Run again after a halt answers for the field, not for the previous tape
    page.locator("#inputStr").fill("aab")
    page.locator("#runBtn").click()
    expect(page.locator("#curStatus")).to_have_text("REJECT ❌")
    page.locator("#runBtn").click()
    expect(page.locator("#curStatus")).to_have_text("REJECT ❌")
    assert console_errors == []


def test_tm_loading_another_example_resets_the_run(page, server, console_errors):
    load_tm_example(page, server)
    page.locator("#inputStr").fill("aa")
    page.locator("#runBtn").click()
    expect(page.locator("#curStatus")).to_have_text("ACCEPT ✅")
    page.locator("#exampleSelect").select_option("anbn")
    page.locator("#loadExampleBtn").click()
    expect(page.locator("#curStatus")).to_have_text("Ready")
    expect(page.locator("#curStep")).to_have_text("0")
    expect(page.locator("#traceBox")).to_have_text("")
    assert console_errors == []


def test_tm_generated_machine_that_never_halts(page, server, console_errors):
    page.goto(server + "/tm")
    page.locator("#langDesc").fill("מספר זוגי של a e2e-tm-loops")
    page.locator("#generateBtn").click()
    # created, but not presented as verified
    expect(page.locator("#modelStatus")).to_have_text("⚠️ נוצרה מכונה, אבל היא דורשת בדיקה: הבדיקה לא אישרה אותה.")
    expect(page.locator("#genCheck")).to_be_visible()
    expect(page.locator("#genWarnings li").first).to_have_text(
        "על המילה aa המכונה לא עצרה תוך 2000 צעדים. ייתכן שהיא לא עוצרת לעולם.")
    page.locator("#delay").fill("200")
    page.locator("#inputStr").fill("aa")
    page.locator("#runBtn").click()
    # a clear Hebrew message right away, not "Running..." until Stop
    expect(page.locator("#curStatus")).to_have_text("לא עצרה ⏹", timeout=5_000)
    expect(page.locator("#errorBox")).to_have_text(
        "⏹ המכונה לא עצרה תוך 600 צעדים על הקלט הזה. ייתכן שהיא לא עוצרת לעולם – בדקו את המעברים.")
    page.locator("#inputStr").fill("")
    page.locator("#runBtn").click()
    expect(page.locator("#curStatus")).to_have_text("ACCEPT ✅")
    expect(page.locator("#errorBox")).to_have_text("")
    assert console_errors == []


# ---------------- 6. the empty word in DFA and PDA (NFA and TM above / below) ----------------

@pytest.mark.parametrize("typed", ["", "ε", "  "])
def test_dfa_empty_word(page, server, console_errors, typed):
    page.goto(server + "/automaton")
    page.locator("#description").fill("מילים מעל {0,1} שמסתיימות ב-1")
    page.locator("#automatonForm button[type=submit]").click()
    page.locator("#result").wait_for()
    page.locator("#simInput").fill(typed)
    page.get_by_role("button", name="סימולציה מהירה").click()
    trace = page.locator("#trace")
    expect(trace).to_contain_text("מילה: ε (המילה הריקה)")
    expect(trace).to_contain_text("Final state: q0")
    expect(trace).to_contain_text("❌ המילה נדחית!")  # ε does not end with 1
    page.get_by_role("button", name="צעד־אחר־צעד").click()
    expect(trace).to_contain_text("❌ המילה נדחית!")
    assert console_errors == []


@pytest.mark.parametrize("typed", ["", "ε"])
def test_pda_empty_word(page, server, console_errors, typed):
    page.goto(server + "/pda")
    page.locator("#description").fill("aⁿbⁿ")
    page.locator("#pdaForm button[type=submit]").click()
    page.locator("#result").wait_for()
    assert page.locator("#wordInput").get_attribute("required") is None
    page.locator("#wordInput").fill(typed)
    page.locator("#simulateForm button[type=submit]").click()
    expect(page.locator("#simulateResult")).to_have_text("✅ המחרוזת התקבלה על ידי ה-NPDA.")  # n = 0
    assert console_errors == []


def test_nfa_epsilon_typed_is_the_empty_word(page, server, console_errors):
    page.goto(server + "/nfa?preset=a-star-b-star")
    page.wait_for_function("() => document.getElementById('nfaGraph')?.tpGraph", timeout=30_000)
    page.locator("#wordInput").fill("ε")
    page.locator("#runBtn").click()
    expect(page.locator("#runStatus")).to_contain_text("המילה מתקבלת ✔")
    page.locator("#wordInput").fill("ba")
    page.locator("#runBtn").click()
    expect(page.locator("#runStatus")).to_contain_text("נדחית")
    assert console_errors == []


# ---------------- 5. NFA: an AI result with problems is not shown as working ----------------

def test_nfa_ai_result_with_an_orphan_state_needs_checking(page, server, console_errors):
    page.goto(server + "/nfa")
    page.wait_for_function("() => document.getElementById('nfaGraph')?.tpGraph", timeout=30_000)
    page.locator("#runBtn").click()  # an old word, run and verdict on the page
    expect(page.locator("#runStatus")).to_contain_text("המילה מתקבלת ✔")
    page.locator("#description").fill("האות השלישית מהסוף היא a e2e-nfa-orphan")
    page.locator("#aiButton").click()
    status = page.locator("#aiStatus")
    expect(status).to_contain_text("⚠️ נוצר NFA ונטען לעורך, אבל הוא דורש בדיקה")
    assert "✔" not in status.inner_text()
    expect(page.locator("#aiWarnings")).to_be_visible()
    expect(page.locator("#aiWarningsList li")).to_have_text(["אי אפשר להגיע ממצב ההתחלה למצבים: orphan."])
    # nothing stale is left from the previous machine
    expect(page.locator("#wordInput")).to_have_value("")
    expect(page.locator("#runStatus")).to_have_text("")
    expect(page.locator("#stepsBody tr")).to_have_count(0)
    # loading an example removes the warning box again
    page.locator("#loadPreset").click()
    expect(page.locator("#aiWarnings")).to_be_hidden()
    assert console_errors == []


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
