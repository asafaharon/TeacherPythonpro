"""
Deterministic, offline stand-in for AsyncOpenAI, used ONLY when E2E_FAKE_OPENAI=1
(see services/openai_client.py). It recognises which service is calling from the
prompt text and returns a fixed, valid answer, so browser tests can exercise the
whole UI without network access or an API key.
"""
import asyncio
import copy
import json
import os
from types import SimpleNamespace

import httpx
import openai

from services.tm_language_library import get_language

# Description keywords that select scenarios in the browser tests
NON_REGULAR_HINTS = ("a^n b^n", "anbn", "אותו מספר")
PALINDROME_HINTS = ("פלינדרום", "wwr", "ww^r")
XSS_HINT = "xss"
INVALID_NFA_HINT = "e2e-invalid-nfa"    # the NFA lab gets an automaton that fails validation
NOT_JSON_HINT = "e2e-not-json"          # the NFA lab gets text that is not JSON
TM_LOOPS_HINT = "e2e-tm-loops"          # the TM lab gets a machine that never halts on a non-empty word
NFA_ORPHAN_HINT = "e2e-nfa-orphan"      # the NFA lab gets a valid NFA with an unreachable state
MODEL_MISSING_HINT = "e2e-model-missing"  # any call whose prompt contains it fails like a retired model

XSS_ANSWER = (
    'תשובה עם קוד זדוני: <script>window.__xss = 1</script>'
    '<img src=x onerror="window.__xss = 2"> סוף.'
)
CHAT_ANSWER = "print מדפיס טקסט למסך.\n```python\nprint('שלום')\n```\nבהצלחה!"

ENDS_WITH_1_DFA = {
    "type": "DFA",
    "alphabet": ["0", "1"],
    "states": ["q0", "q1"],
    "start_state": "q0",
    "accept_states": ["q1"],
    "transitions": {"q0": {"0": "q0", "1": "q1"}, "q1": {"0": "q0", "1": "q1"}},
    "explanation": "האוטומט מקבל מילים שמסתיימות ב-1.",
    "logic": "q1 מציין שהתו האחרון שנקרא הוא 1.",
}

ENDS_WITH_1_SPEC = {
    "alphabet": ["0", "1"],
    "description_clean": "מילים מעל {0,1} שמסתיימות ב-1",
    "formal_rules": ["כלל 1: התו האחרון הוא 1"],
    "state_logic": ["q0 = התו האחרון אינו 1", "q1 = התו האחרון הוא 1"],
    "accepted_examples": ["1", "01", "11"],
    "rejected_examples": ["", "0", "10"],
}


# NFA lab: "ends with 01", with an ε move from a separate start state
ENDS_01_NFA = {
    "is_regular": True,
    "alphabet": ["0", "1"],
    "states": ["s", "p", "q", "r"],
    "start_state": "s",
    "accept_states": ["r"],
    "transitions": {"s": {"eps": ["p"]}, "p": {"0": ["p", "q"], "1": ["p"]}, "q": {"1": ["r"]}},
    "explanation": "p קורא כל תחילית, ועל 0 מנחשים שזה ה-0 שלפני ה-1 האחרון.",
    "accepted_examples": ["01", "1101"],
    "rejected_examples": ["", "10"],
}

INVALID_NFA = dict(ENDS_01_NFA, transitions={"s": {"0": ["nowhere"]}})
ORPHAN_NFA = dict(ENDS_01_NFA, states=["s", "p", "q", "r", "orphan"])

# "even number of a" done wrong: on a it toggles q0 <-> q1 without moving the head, forever
LOOPING_TM = {
    "type": "TM", "states": ["q0", "q1", "qa", "qr"], "input_alphabet": ["a"], "tape_alphabet": ["a", "_"],
    "blank": "_", "start_state": "q0", "accept_states": ["qa"], "reject_states": ["qr"],
    "transitions": [{"from": "q0", "read": "a", "to": "q1", "write": "a", "move": "S"},
                    {"from": "q1", "read": "a", "to": "q0", "write": "a", "move": "S"},
                    {"from": "q0", "read": "_", "to": "qa", "write": "_", "move": "S"}],
    "explanation_he": "מספר זוגי של a.",
    "examples": {"accepted": ["", "aa"], "rejected": ["a"]},
}


def _pda(transitions, explanation, examples):
    return {
        "type": "PDA", "input_alphabet": ["a", "b"], "stack_alphabet": ["Z", "A", "B"],
        "states": ["q0", "q1", "q2"], "start_state": "q0", "accept_states": ["q2"],
        "initial_stack_symbol": "Z", "transitions": transitions,
        "explanation": explanation, "logic": "דוחפים בחצי הראשון ושולפים בחצי השני.",
        "simulation_examples": examples,
        "source": "model", "accuracy": 100,
    }


ANBN_PDA = _pda([
    {"from": "q0", "to": "q0", "read": "a", "pop": "", "push": ["A"]},
    {"from": "q0", "to": "q1", "read": "", "pop": "", "push": []},
    {"from": "q1", "to": "q1", "read": "b", "pop": "A", "push": []},
    {"from": "q1", "to": "q2", "read": "", "pop": "Z", "push": ["Z"]},
], "השפה aⁿbⁿ.", {"accepted": ["", "ab", "aabb"], "rejected": ["a", "ba", "aab"]})

# { w wᴿ }: the ε "guess the middle" move is listed last, so the first-choice path gets stuck
PALINDROME_PDA = _pda([
    {"from": "q0", "to": "q0", "read": "a", "pop": "", "push": ["A"]},
    {"from": "q0", "to": "q0", "read": "b", "pop": "", "push": ["B"]},
    {"from": "q0", "to": "q1", "read": "", "pop": "", "push": []},
    {"from": "q1", "to": "q1", "read": "a", "pop": "A", "push": []},
    {"from": "q1", "to": "q1", "read": "b", "pop": "B", "push": []},
    {"from": "q1", "to": "q2", "read": "", "pop": "Z", "push": ["Z"]},
], "פלינדרומים זוגיים wwᴿ.", {"accepted": ["", "aa", "abba"], "rejected": ["ab", "aba"]})


def _text(messages):
    return "\n".join(str(m.get("content", "")) for m in messages)


def respond(messages) -> str:
    """Return the fake model's message content for a chat.completions call."""
    text = _text(messages)
    low = text.lower()
    user = str(messages[-1].get("content", "")) if messages else ""

    if "עוזר בלמידת פייתון" in text:
        question = user.split("\n\n")[0].lower()
        return XSS_ANSWER if XSS_HINT in question else CHAT_ANSWER

    if "determine whether the described language is regular" in low:
        regular = not any(h in user.lower() for h in NON_REGULAR_HINTS)
        return json.dumps({"is_regular": regular, "reason": "fake: בדיקת רגולריות"}, ensure_ascii=False)

    if "precise spec used to build a dfa" in low:
        return json.dumps(ENDS_WITH_1_SPEC, ensure_ascii=False)

    if "build a dfa according to the following spec" in low or "repairing incorrect dfas" in low:
        return json.dumps(ENDS_WITH_1_DFA, ensure_ascii=False)

    if "nondeterministic finite automaton (nfa)" in low:
        desc = user.lower()
        if NOT_JSON_HINT in desc:
            return "סליחה, הנה האוטומט: s -> p"
        if INVALID_NFA_HINT in desc:
            return json.dumps(INVALID_NFA, ensure_ascii=False)
        if NFA_ORPHAN_HINT in desc:
            return json.dumps(ORPHAN_NFA, ensure_ascii=False)
        if any(h in desc for h in NON_REGULAR_HINTS):
            return json.dumps({"is_regular": False, "reason": "צריך לספור בלי חסם."}, ensure_ascii=False)
        return json.dumps(ENDS_01_NFA, ensure_ascii=False)

    if "pushdown automata" in low:
        pda = PALINDROME_PDA if any(h in user.lower() for h in PALINDROME_HINTS) else ANBN_PDA
        return json.dumps(pda, ensure_ascii=False)

    if "turing machines" in low:
        desc = user.lower()
        if TM_LOOPS_HINT in desc:
            return json.dumps(LOOPING_TM, ensure_ascii=False)
        lang_id = "anbncn" if "c^n" in desc else "anbn" if "b^n" in desc else "astar"
        lang = get_language(lang_id)
        spec = copy.deepcopy(lang.spec)
        spec["explanation_he"] = lang.description
        spec["examples"] = {"accepted": lang.examples_accept, "rejected": lang.examples_reject}
        return json.dumps(spec, ensure_ascii=False)

    raise ValueError("e2e fake: unrecognised prompt")


def model_not_found(model) -> openai.NotFoundError:
    """The error OpenAI returns for a retired or unknown model."""
    request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    body = {"message": f"The model `{model}` does not exist", "code": "model_not_found"}
    return openai.NotFoundError(f"Error code: 404 - {body}", response=httpx.Response(404, request=request), body=body)


class _Completions:
    async def create(self, **kwargs):
        delay = float(os.getenv("E2E_FAKE_DELAY", "0") or 0)
        if delay:
            await asyncio.sleep(delay)
        messages = kwargs.get("messages", [])
        if MODEL_MISSING_HINT in _text(messages):
            raise model_not_found(kwargs.get("model"))
        content = respond(messages)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


class FakeAsyncOpenAI:
    def __init__(self):
        self.chat = SimpleNamespace(completions=_Completions())
