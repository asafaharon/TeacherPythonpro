"""
Regression tests for the QA findings of 22.12.2026 (Phase A):
lab-count copy, no accuracy claim, dynamic footer year, the Hebrew 404 page, the empty word
in every lab, TM machines checked on their own examples, NFA structural problems.
"""
import asyncio
import copy
import json
import re
from datetime import date
from pathlib import Path

import pytest

from services.nfa_lab import PRESETS, structure_problems, validate_nfa
from services.tm_checks import check_tm_examples
from services.tm_language_library import get_language

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "templates"
HTML = {"accept": "text/html,application/xhtml+xml"}
PAGES = ["/", "/about", "/modules", "/module/1", "/automata", "/automata/exercises", "/automata/module/1",
         "/automaton", "/nfa", "/pda", "/tm"]


# ---------------- 1. four labs everywhere ----------------

def test_no_stale_three_labs_copy_anywhere():
    stale = re.compile(r"3 מעבדות|שלוש(?:ת)? (?:ה)?מעבדות|three labs|3 labs", re.I)
    files = [*TEMPLATES.glob("*.html"), *(ROOT / "static" / "js").glob("*.js"), ROOT / "README.md"]
    hits = [f.name for f in files if stale.search(f.read_text(encoding="utf-8"))]
    assert not hits, hits


@pytest.mark.parametrize("path", ["/", "/about"])
def test_home_and_about_describe_all_four_labs(client, path):
    html = client.get(path).text
    for lab in ("DFA", "NFA", "PDA", "טיורינג"):
        assert lab in html, lab
    assert "ארבע מעבדות" in html


def test_home_lab_count_is_derived_from_the_lab_links():
    js = (ROOT / "static" / "js" / "home.js").read_text(encoding="utf-8")
    assert "· ${labs} מעבדות" in js and ".tp-track__labs li" in js


def test_home_lists_four_lab_links(client):
    html = client.get("/").text
    labs = html[html.index('class="tp-track__labs"'):]
    labs = labs[:labs.index("</ul>")]
    assert re.findall(r'href="(/[a-z]+)"', labs) == ["/automaton", "/nfa", "/pda", "/tm"]


# ---------------- 2. no unverifiable accuracy claim ----------------

JS = ROOT / "static" / "js"


def test_dfa_lab_has_no_accuracy_percentage(client):
    html = client.get("/automaton").text
    assert "דיוק" not in html and "accuracyText" not in html
    assert "דיוק" not in (JS / "lab-dfa.js").read_text(encoding="utf-8")
    assert "זו לא הוכחה" in (JS / "lab-kit.js").read_text(encoding="utf-8")  # the shared AI notice


# ---------------- 3. footer year ----------------

@pytest.mark.parametrize("path", PAGES)
def test_every_page_has_one_footer_with_the_current_year(client, path):
    html = client.get(path).text
    assert html.count('class="tp-footer"') == 1
    assert f"© {date.today().year} TeacherPython" in html


def test_no_hard_coded_copyright_year_in_templates():
    hits = [f.name for f in TEMPLATES.glob("*.html") if re.search(r"©\s*20\d\d", f.read_text(encoding="utf-8"))]
    assert not hits, hits


# ---------------- 6. the empty word in every lab ----------------

@pytest.mark.parametrize("template", ["automaton.html", "nfa.html", "pda.html", "tm.html"])
def test_every_lab_uses_the_shared_word_rule(template):
    html = (TEMPLATES / template).read_text(encoding="utf-8")
    assert '<script src="/static/js/word-input.js"></script>' in html


def test_labs_do_not_block_the_empty_word():
    # one word field for every lab (lab-kit.js): no `required`, empty / ε is the empty word
    kit = (JS / "lab-kit.js").read_text(encoding="utf-8")
    assert "required" not in kit and "W.normalizeWord" in kit and "lk-epsilon" in kit
    for name in ("automaton.html", "nfa.html", "pda.html", "tm.html"):
        html = (TEMPLATES / name).read_text(encoding="utf-8")
        assert "לא הוזנה מילה לסימולציה" not in html and "אנא הזן מחרוזת לבדיקה" not in html
        assert not re.search(r"<input[^>]*required", html), name


@pytest.mark.parametrize("url", ["/pda/simulate", "/pda/simulate/first-choice", "/pda/simulate/tree"])
def test_pda_server_answers_the_empty_word(client, anbn_pda, url):
    r = client.post(url, json={"pda": anbn_pda, "word": ""})
    assert r.status_code == 200 and r.json()["accepted"] is True  # aⁿbⁿ with n = 0


# ---------------- 7. Hebrew 404 for pages, JSON for APIs ----------------

@pytest.mark.parametrize("path", ["/no-such-page", "/module/999", "/module/abc", "/automata/module/999", "/labs/x"])
def test_unknown_page_is_the_hebrew_404_page(client, path):
    r = client.get(path, headers=HTML)
    assert r.status_code == 404 and r.headers["content-type"].startswith("text/html")
    html = r.text
    assert "<title>TeacherPython • הדף לא נמצא</title>" in html
    assert '<html lang="he" dir="rtl">' in html
    for href in ('href="/"', 'href="/modules"', 'href="/automata"'):
        assert href in html
    assert "<button" not in html and "<input" not in html and "<form" not in html  # no dead controls


def test_unknown_module_says_which_module(client):
    assert "אין מודול פייתון מספר 999" in client.get("/module/999", headers=HTML).text
    assert "אין יחידה מספר 999" in client.get("/automata/module/999", headers=HTML).text


@pytest.mark.parametrize("method, path", [("get", "/no-such-page"), ("post", "/no-such-page"), ("post", "/nfa/nothing")])
def test_api_style_requests_keep_json(client, method, path):
    r = getattr(client, method)(path)  # no Accept: text/html, like fetch()
    assert r.status_code == 404 and r.json() == {"detail": "Not Found"}


def test_existing_pages_still_work(client):
    for path in ("/module/1", "/module/19", "/automata/module/2"):
        assert client.get(path, headers=HTML).status_code == 200


def test_json_api_404_bodies_are_unchanged(client):
    r = client.get("/tm/languages/zzz", headers=HTML)
    assert r.status_code == 404 and r.json()["ok"] is False


# ---------------- 5. TM: generated machines are checked on their own examples ----------------

def _astar(**examples):
    spec = copy.deepcopy(get_language("astar").spec)
    spec["examples"] = examples
    return spec


def test_correct_machine_is_verified():
    out = check_tm_examples(_astar(accepted=["", "a", "aa"], rejected=["b", "ab"]))
    assert out == {"verified": True, "warnings": []}


def test_machine_that_never_halts_is_reported():
    # "even number of a": on a it toggles between two states without moving
    spec = {"type": "TM", "states": ["q0", "q1", "qa", "qr"], "input_alphabet": ["a"], "tape_alphabet": ["a", "_"],
            "blank": "_", "start_state": "q0", "accept_states": ["qa"], "reject_states": ["qr"],
            "transitions": [{"from": "q0", "read": "a", "to": "q1", "write": "a", "move": "S"},
                            {"from": "q1", "read": "a", "to": "q0", "write": "a", "move": "S"},
                            {"from": "q0", "read": "_", "to": "qa", "write": "_", "move": "S"}],
            "examples": {"accepted": ["", "aa"], "rejected": ["a"]}}
    out = check_tm_examples(spec, max_steps=300)
    assert out["verified"] is False
    assert out["warnings"] == ["על המילה aa המכונה לא עצרה תוך 300 צעדים. ייתכן שהיא לא עוצרת לעולם.",
                               "על המילה a המכונה לא עצרה תוך 300 צעדים. ייתכן שהיא לא עוצרת לעולם."]


def test_wrong_verdicts_and_missing_examples_are_reported():
    out = check_tm_examples(_astar(accepted=["b"], rejected=["aa", ""]))
    assert out["warnings"] == ["המילה b הייתה אמורה להתקבל, אבל המכונה דוחה אותה.",
                               "המילה aa הייתה אמורה להידחות, אבל המכונה מקבלת אותה.",
                               "המילה ε (המילה הריקה) הייתה אמורה להידחות, אבל המכונה מקבלת אותה."]
    assert check_tm_examples(_astar())["warnings"] == ["לא התקבלו מילות דוגמה, ולכן לא ניתן היה לבדוק את המכונה."]


def test_tm_generate_returns_the_check(client, fake_openai):
    bad = _astar(accepted=["b"], rejected=[])
    bad["explanation_he"] = "a*"
    fake_openai["tm_service"].queue(bad)
    data = client.post("/tm/generate", json={"language_description": "רק a-ים"}).json()
    assert data["ok"] and data["verified"] is False
    assert data["warnings"] == ["המילה b הייתה אמורה להתקבל, אבל המכונה דוחה אותה."]


def test_tm_page_never_claims_success_unconditionally():
    js = (JS / "lab-tm.js").read_text(encoding="utf-8")
    assert "מודל נוצר בהצלחה" not in js
    assert "feminine: true" in js and "K.aiCheck(" in js  # "נוצרה מכונת טיורינג, אבל היא דורשת בדיקה"
    assert "היא דורשת בדיקה" in (JS / "lab-kit.js").read_text(encoding="utf-8")
    assert "לא עצרה תוך" in js and "Stopped (max steps)" not in js


def test_tm_run_reports_a_machine_that_does_not_halt(client):
    spec = {"type": "TM", "states": ["q0", "qa"], "input_alphabet": ["a"], "tape_alphabet": ["a", "_"],
            "blank": "_", "start_state": "q0", "accept_states": ["qa"], "reject_states": [],
            "transitions": [{"from": "q0", "read": "a", "to": "q0", "write": "a", "move": "S"}]}
    data = client.post("/tm/run", json={"spec": spec, "input_str": "a", "max_steps": 50, "window_radius": 3}).json()
    assert data["ok"] and data["halted"] is False and data["reason"] == "max_steps_reached"


# ---------------- 5. NFA: structural problems of a generated NFA ----------------

def _nfa(**over):
    base = {"alphabet": ["a", "b"], "states": ["p", "q", "r"], "start_state": "p", "accept_states": ["q"],
            "transitions": {"p": {"a": ["p", "q"], "b": ["p"]}, "q": {}}}
    return validate_nfa({**base, **over})


def test_presets_have_no_structural_problems():
    assert all(structure_problems(validate_nfa(p["automaton"])) == [] for p in PRESETS)


def test_orphan_state():
    assert structure_problems(_nfa()) == ["אי אפשר להגיע ממצב ההתחלה למצבים: r."]


def test_no_accepting_state():
    problems = structure_problems(_nfa(states=["p", "q"], accept_states=[]))
    assert problems == ["אין אף מצב מקבל, ולכן ה-NFA לא מקבל אף מילה."]


def test_dead_state_and_unused_symbol():
    nfa = _nfa(states=["p", "q", "d"], transitions={"p": {"a": ["q", "d"]}, "d": {"a": ["d"]}})
    assert structure_problems(nfa) == [
        "מהמצבים d אי אפשר להגיע למצב מקבל, ולכן כל ריצה שמגיעה אליהם נכשלת.",
        "אף מעבר לא קורא את התו b, ולכן כל מילה שיש בה את התו הזה נדחית.",
    ]


def test_ai_nfa_with_an_orphan_state_is_not_verified(client, fake_openai):
    answer = {"is_regular": True, "alphabet": ["a", "b"], "states": ["p", "q", "r", "orphan"], "start_state": "p",
              "accept_states": ["r"], "transitions": {"p": {"a": ["p", "q"], "b": ["p"]}, "q": {"a": ["r"], "b": ["r"]}},
              "explanation": "x", "accepted_examples": ["aa"], "rejected_examples": ["b"]}
    fake_openai["nfa_ai_service"].queue(answer)
    data = client.post("/nfa/generate", json={"description": "האות השנייה מהסוף היא a"}).json()
    assert data["ok"] and data["verified"] is False
    assert data["warnings"] == ["אי אפשר להגיע ממצב ההתחלה למצבים: orphan."]


def test_ai_nfa_without_problems_is_verified(client, fake_openai):
    answer = {"is_regular": True, "alphabet": ["a", "b"], "states": ["x", "y"], "start_state": "x",
              "accept_states": ["y"], "transitions": {"x": {"a": ["x"], "ε": ["y"]}, "y": {"b": ["y"]}},
              "accepted_examples": ["", "ab"], "rejected_examples": ["ba"]}
    fake_openai["nfa_ai_service"].queue(answer)
    data = client.post("/nfa/generate", json={"description": "a* b*"}).json()
    assert data["verified"] is True and data["warnings"] == []
