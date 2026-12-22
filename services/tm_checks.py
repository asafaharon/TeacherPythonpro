"""
Self-check of an AI-generated Turing machine before the page presents it.

The model returns example words with its machine (spec["examples"]: accepted / rejected).
Each one is run with a step cap. Every problem becomes a Hebrew warning:
  - the machine did not halt within the cap on a word (it may loop forever),
  - it accepts a word that should be rejected, or rejects one that should be accepted,
  - there were no example words at all, so nothing could be confirmed.
verified is True only when there were examples and every one of them behaved as stated.
That is still not a proof that the machine is right; the page says so.
"""
from typing import Any, Dict, List

from services.tm_simulator import run_tm

CHECK_MAX_STEPS = 2000
MAX_EXAMPLES = 12


def _show(word: str) -> str:
    return "ε (המילה הריקה)" if word == "" else word


def _words(examples: Any, key: str) -> List[str]:
    words = examples.get(key) if isinstance(examples, dict) else None
    if not isinstance(words, list):
        return []
    return [w for w in words if isinstance(w, str)][:MAX_EXAMPLES]


def check_tm_examples(spec: Dict[str, Any], max_steps: int = CHECK_MAX_STEPS) -> Dict[str, Any]:
    examples = spec.get("examples") or {}
    accepted, rejected = _words(examples, "accepted"), _words(examples, "rejected")
    warnings: List[str] = []
    if not accepted and not rejected:
        warnings.append("לא התקבלו מילות דוגמה, ולכן לא ניתן היה לבדוק את המכונה.")
    for word, should_accept in [(w, True) for w in accepted] + [(w, False) for w in rejected]:
        res = run_tm(spec, word, max_steps=max_steps)
        if not res["halted"]:
            warnings.append(f"על המילה {_show(word)} המכונה לא עצרה תוך {max_steps} צעדים. ייתכן שהיא לא עוצרת לעולם.")
        elif bool(res["accepted"]) != should_accept:
            expected, got = ("להתקבל", "דוחה") if should_accept else ("להידחות", "מקבלת")
            warnings.append(f"המילה {_show(word)} הייתה אמורה {expected}, אבל המכונה {got} אותה.")
    return {"verified": not warnings, "warnings": warnings}


# ---------------- Hebrew messages for invalid TM specs (manual editing, init/step/run) ----------------

import re  # noqa: E402  (kept next to the table it serves)

_SPEC_ERRORS_HE = [
    (r"spec\.type must be 'TM'", "המפרט אינו מכונת טיורינג."),
    (r"spec\.states must be non-empty", "צריך להגדיר לפחות מצב אחד."),
    (r"start_state must be in states", "מצב ההתחלה חייב להיות אחד מהמצבים."),
    (r"blank must be a single character", "סימן הרווח (blank) צריך להיות תו יחיד, למשל _."),
    (r"blank must appear in tape_alphabet", "סימן הרווח (blank) חייב להופיע באלפבית הסרט."),
    (r"input_alphabet must be subset of tape_alphabet", "כל תו של אלפבית הקלט חייב להופיע גם באלפבית הסרט."),
    (r"transitions must be a list", "טבלת המעברים לא בפורמט תקין."),
    (r"transition\.from '(.*)' not in states", "מעבר יוצא ממצב שלא הוגדר: {0}."),
    (r"transition\.to '(.*)' not in states", "מעבר למצב שלא הוגדר: {0}."),
    (r"transition\.read must be 1 char, got '(.*)'", "בעמודת \"קורא\" צריך תו יחיד (התקבל: {0})."),
    (r"transition\.write must be 1 char, got '(.*)'", "בעמודת \"כותב\" צריך תו יחיד (התקבל: {0})."),
    (r"transition\.read '(.*)' not in tape_alphabet", "התו {0} בעמודת \"קורא\" לא נמצא באלפבית הסרט."),
    (r"transition\.write '(.*)' not in tape_alphabet", "התו {0} בעמודת \"כותב\" לא נמצא באלפבית הסרט."),
    (r"transition\.move must be one of", "התזוזה צריכה להיות L (שמאלה), R (ימינה) או S (במקום)."),
    (r"non-deterministic transition found for \((.*), (.*)\)", "יש שני מעברים מהמצב {0} עם התו {1}. במכונת טיורינג דטרמיניסטית מותר רק אחד."),
    (r"accept_states must be subset of states", "כל מצב מקבל חייב להיות אחד מהמצבים."),
    (r"reject_states must be subset of states", "כל מצב דוחה חייב להיות אחד מהמצבים."),
]


def hebrew_spec_error(message: str) -> str:
    """The simulator's (English) TMSpecError text -> a Hebrew message for the page."""
    for pattern, hebrew in _SPEC_ERRORS_HE:
        m = re.search(pattern, message or "")
        if m:
            return hebrew.format(*m.groups())
    return "המפרט של המכונה לא תקין."
