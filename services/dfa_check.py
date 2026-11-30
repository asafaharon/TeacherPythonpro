"""
Checks a student's DFA against an exercise's automaton_check (automata learning track).

The student's machine is compared with the reference on every word up to
`exhaustive_up_to` symbols, in shortlex order, so the first difference is also the
shortest counterexample. A transition the student did not define means "reject"
(an implicit trap state), which is friendlier for beginners than forcing a total DFA.
"""
import itertools
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

AUTOMATA_DIR = Path(__file__).resolve().parent.parent / "static" / "content" / "automata"

MAX_STATES = 20
MAX_NAME_LEN = 20
MAX_CHECK_LEN = 12


class DfaCheckError(ValueError):
    """Problem in the student's DFA, with a Hebrew message for the UI."""


def accepts(dfa: Dict[str, Any], word: str) -> bool:
    state = dfa["start_state"]
    accept = set(dfa.get("accept_states") or [])
    transitions = dfa.get("transitions") or {}
    for sym in word:
        state = (transitions.get(state) or {}).get(sym)
        if state is None:
            return False  # undefined transition -> implicit trap
    return state in accept


def validate_student_dfa(dfa: Any, alphabet: List[str]) -> Dict[str, Any]:
    """Return a cleaned copy of the student's DFA or raise DfaCheckError."""
    if not isinstance(dfa, dict):
        raise DfaCheckError("האוטומט לא נשלח בפורמט תקין.")

    states = dfa.get("states")
    if not isinstance(states, list) or not states:
        raise DfaCheckError("צריך להגדיר לפחות מצב אחד.")
    if len(states) > MAX_STATES:
        raise DfaCheckError(f"אפשר להגדיר עד {MAX_STATES} מצבים.")
    for s in states:
        if not isinstance(s, str) or not s.strip() or len(s) > MAX_NAME_LEN:
            raise DfaCheckError(f"שם מצב לא תקין: צריך טקסט באורך 1 עד {MAX_NAME_LEN} תווים.")
    if len(set(states)) != len(states):
        raise DfaCheckError("יש שני מצבים עם אותו שם.")

    start = dfa.get("start_state")
    if start not in states:
        raise DfaCheckError("צריך לבחור מצב התחלה מתוך המצבים.")

    accept = dfa.get("accept_states") or []
    if not isinstance(accept, list) or any(s not in states for s in accept):
        raise DfaCheckError("מצב מקבל חייב להיות אחד מהמצבים שהוגדרו.")

    raw = dfa.get("transitions") or {}
    if not isinstance(raw, dict):
        raise DfaCheckError("טבלת המעברים לא בפורמט תקין.")
    transitions: Dict[str, Dict[str, str]] = {}
    for src, row in raw.items():
        if src not in states:
            raise DfaCheckError(f"מעבר יוצא ממצב שלא הוגדר: {src}")
        if not isinstance(row, dict):
            raise DfaCheckError("טבלת המעברים לא בפורמט תקין.")
        for sym, dst in row.items():
            if sym not in alphabet:
                raise DfaCheckError(f"הסימן {sym} לא שייך לאלפבית של התרגיל.")
            if dst in (None, ""):
                continue  # left empty in the editor
            if dst not in states:
                raise DfaCheckError(f"מעבר למצב שלא הוגדר: {dst}")
            transitions.setdefault(src, {})[sym] = dst

    return {"states": states, "start_state": start, "accept_states": list(dict.fromkeys(accept)),
            "transitions": transitions}


def words_up_to(alphabet: List[str], max_len: int):
    for n in range(max_len + 1):
        for letters in itertools.product(alphabet, repeat=n):
            yield "".join(letters)


def first_difference(student: Dict[str, Any], reference: Dict[str, Any],
                     alphabet: List[str], max_len: int) -> Optional[Dict[str, Any]]:
    for word in words_up_to(alphabet, max_len):
        expected = accepts(reference, word)
        if accepts(student, word) != expected:
            return {"word": word, "expected": "accept" if expected else "reject"}
    return None


def load_check(module_id: int, exercise_index: int) -> Dict[str, Any]:
    path = AUTOMATA_DIR / f"module-{module_id}" / "module.json"
    if not path.exists():
        raise LookupError("המודול לא נמצא.")
    exercises = json.loads(path.read_text(encoding="utf-8")).get("exercises", [])
    if not 0 <= exercise_index < len(exercises) or "automaton_check" not in exercises[exercise_index]:
        raise LookupError("לתרגיל הזה אין בדיקת אוטומט.")
    return exercises[exercise_index]["automaton_check"]


def check_exercise(module_id: int, exercise_index: int, dfa: Any) -> Dict[str, Any]:
    check = load_check(module_id, exercise_index)
    alphabet = check["alphabet"]
    max_len = min(int(check.get("exhaustive_up_to", 8)), MAX_CHECK_LEN)
    student = validate_student_dfa(dfa, alphabet)
    diff = first_difference(student, check["reference"], alphabet, max_len)
    return {"correct": diff is None, "checked_up_to": max_len, "counterexample": diff}
