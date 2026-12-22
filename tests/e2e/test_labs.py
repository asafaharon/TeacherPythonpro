"""DFA / PDA / TM lab pages against the deterministic fake OpenAI."""
import pytest
from playwright.sync_api import expect

from services.tm_language_library import _LANGUAGES

pytestmark = pytest.mark.e2e


# ===================== DFA =====================

def generate_dfa(page, server, description):
    page.goto(server + "/automaton")
    page.locator("#description").fill(description)
    page.locator("#automatonForm button[type=submit]").click()


def test_dfa_generate_and_simulate(page, server, console_errors):
    generate_dfa(page, server, "מילים מעל {0,1} שמסתיימות ב-1")
    expect(page.locator("#result")).to_be_visible()
    expect(page.locator("#cy canvas").first).to_be_attached()
    expect(page.locator("#explanationText")).to_have_text("האוטומט מקבל מילים שמסתיימות ב-1.")
    # no unverifiable accuracy percentage; the page says the result must be checked
    expect(page.locator("#accuracyText")).to_have_count(0)
    expect(page.locator("#result")).not_to_contain_text("דיוק")
    expect(page.locator("#statusText")).to_have_text("כמעט כל מילות הדוגמה עברו")
    expect(page.locator("#checkNote")).to_contain_text("זו לא הוכחה")
    expect(page.locator("#qualityBox")).to_be_hidden()  # no warnings at 100%

    page.locator("#simInput").fill("1011")
    page.get_by_role("button", name="סימולציה מהירה").click()
    expect(page.locator("#trace")).to_contain_text("q0 --1--> q1")
    expect(page.locator("#trace")).to_contain_text("המילה מתקבלת")

    page.locator("#simInput").fill("110")
    page.get_by_role("button", name="צעד־אחר־צעד").click()
    expect(page.locator("#trace")).to_contain_text("Start at: q0")
    expect(page.locator("#trace")).not_to_contain_text("Final state")  # still stepping
    expect(page.locator("#trace")).to_contain_text("המילה נדחית", timeout=5000)
    assert console_errors == []


def test_dfa_non_regular_language(page, server, console_errors):
    generate_dfa(page, server, "a^n b^n: אותו מספר של a ושל b")
    expect(page.locator("#infoBox")).to_be_visible()
    expect(page.locator("#infoBox")).to_contain_text("אינה שפה רגולרית")
    expect(page.locator("#result")).to_be_hidden()
    assert console_errors == []


# ===================== PDA =====================

def generate_pda(page, server, description):
    page.goto(server + "/pda")
    page.locator("#description").fill(description)
    page.locator("#pdaForm button[type=submit]").click()
    expect(page.locator("#result")).to_be_visible()


def test_pda_generate_simulate_with_stack_and_tree(page, server, console_errors):
    generate_pda(page, server, "aⁿbⁿ")
    expect(page.locator("#transitionTableBody tr")).to_have_count(4)
    expect(page.locator("#explanationText")).to_have_text("השפה aⁿbⁿ.")

    page.locator("#wordInput").fill("aabb")
    page.locator("#simulateForm button[type=submit]").click()
    expect(page.locator("#simulateResult")).to_have_text("✅ המחרוזת התקבלה על ידי ה-NPDA.")
    expect(page.locator("#traceOutput")).to_contain_text("מחסנית (ראש→תחתית)")
    expect(page.locator("#stackView .stack-badge")).to_have_count(1)  # back to just Z
    expect(page.locator("#stackView .stack-badge-bottom")).to_have_text("Z")

    page.locator("#wordInput").fill("aab")
    page.locator("#simulateForm button[type=submit]").click()
    expect(page.locator("#simulateResult")).to_have_text("❌ המחרוזת נדחתה על ידי ה-NPDA.")

    page.locator("#tabBtnTree").click()
    page.locator("#treeWordInput").fill("ab")
    page.locator("#runTreeBtn").click()
    expect(page.locator("#treeResult")).to_have_text("✅ קיימת הרצה שמקבלת")
    expect(page.locator("#treeGraph canvas").first).to_be_attached()
    assert console_errors == []


def test_pda_nondeterminism_demo_palindrome(page, server, console_errors):
    generate_pda(page, server, "פלינדרום זוגי wwR")
    page.locator("#wordInput").fill("abba")
    page.locator("#tabBtnTree").click()
    page.locator("#whyNondetBtn").click()
    box = page.locator("#nondetExplain")
    expect(box).to_be_visible()
    expect(box).to_contain_text("מסלול דטרמיניסטי יחיד (תמיד המעבר הראשון) נכשל")
    expect(box).to_contain_text("נעצר במצב q1")
    expect(box).to_contain_text("בעץ החישוב יש ענף אחר שמגיע לקבלה")
    expect(page.locator("#treeResult")).to_have_text("✅ קיימת הרצה שמקבלת")
    assert console_errors == []


def test_pda_model_text_is_escaped(page, server, console_errors):
    """A model answer containing HTML is shown as text, both in the 'no PDA' box and in the table."""
    payload = '<img src=x onerror="window.__xss=1">'
    page.route("**/pda/generate", lambda route: route.fulfill(json={
        "type": "none", "explanation": f"לא CFL {payload}", "source": "model", "logic": "", "accuracy": 0,
    }))
    page.goto(server + "/pda")
    page.locator("#description").fill("x")
    page.locator("#pdaForm button[type=submit]").click()
    expect(page.locator("#cy")).to_contain_text(payload)
    assert page.locator("#cy img").count() == 0

    page.unroute("**/pda/generate")
    page.route("**/pda/generate", lambda route: route.fulfill(json={
        "type": "PDA", "states": [payload, "q1"], "start_state": payload, "accept_states": ["q1"],
        "initial_stack_symbol": "Z", "input_alphabet": ["a"], "stack_alphabet": ["Z"],
        "transitions": [{"from": payload, "to": "q1", "read": "a", "pop": "", "push": [], "_index": 0}],
        "explanation": "", "logic": "", "source": "model", "accuracy": 100,
    }))
    page.locator("#pdaForm button[type=submit]").click()
    expect(page.locator("#transitionTableBody tr")).to_have_count(1)
    expect(page.locator("#transitionTableBody")).to_contain_text(payload)
    assert page.locator("#transitionTableBody img").count() == 0
    page.wait_for_timeout(300)
    assert page.evaluate("window.__xss") is None
    assert console_errors == []


# ===================== TM =====================

def set_delay_zero(page):
    page.locator("#delay").fill("0")


def test_tm_generate_step_run_stop(page, server, console_errors):
    page.goto(server + "/tm")
    page.locator("#langDesc").fill("a^n b^n c^n")
    page.locator("#generateBtn").click()
    # created and checked on its own example words, but never called "verified" as a proof
    expect(page.locator("#modelStatus")).to_contain_text("נוצרה מכונה. היא עברה את מילות הדוגמה שלה")
    expect(page.locator("#genCheck")).to_be_hidden()
    set_delay_zero(page)

    page.locator("#inputStr").fill("aabbcc")
    page.locator("#resetBtn").click()
    expect(page.locator("#curStatus")).to_have_text("Ready")
    page.locator("#stepBtn").click()
    expect(page.locator("#curStep")).to_have_text("1")
    expect(page.locator("#lastTransition")).to_contain_text("δ(qS, a)")

    page.locator("#runBtn").click()
    expect(page.locator("#curStatus")).to_contain_text("ACCEPT", timeout=30_000)

    # Stop: slow run on a long word, then stop it
    page.locator("#delay").fill("300")
    page.locator("#inputStr").fill("aaaabbbbcccc")
    page.locator("#resetBtn").click()
    page.locator("#runBtn").click()
    expect(page.locator("#curStatus")).to_have_text("Running...")
    page.locator("#stopBtn").click()
    expect(page.locator("#curStatus")).to_have_text("Stopped")
    step = page.locator("#curStep").inner_text()
    page.wait_for_timeout(800)
    assert page.locator("#curStep").inner_text() == step  # really stopped
    assert console_errors == []


@pytest.mark.parametrize("lang", _LANGUAGES, ids=lambda l: l.id)
def test_tm_load_ready_made_example(page, server, console_errors, lang):
    page.goto(server + "/tm")
    page.locator("#exampleSelect").select_option(lang.id)
    page.locator("#loadExampleBtn").click()
    expect(page.locator("#modelStatus")).to_contain_text(lang.title)
    set_delay_zero(page)

    accept = next(w for w in lang.examples_accept if w)
    reject = next(w for w in lang.examples_reject if w)
    for word, status in ((accept, "ACCEPT"), (reject, "REJECT")):
        page.locator("#inputStr").fill(word)
        page.locator("#resetBtn").click()
        page.locator("#runBtn").click()
        expect(page.locator("#curStatus")).to_contain_text(status, timeout=30_000)

    # clickable example chips fill the input
    page.locator("#exampleWords button").filter(has_text=accept).first.click()
    expect(page.locator("#inputStr")).to_have_value(accept)
    assert console_errors == []
