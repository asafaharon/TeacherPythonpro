"""
Checks a student's automaton against an exercise's automaton_check (automata learning track).

automaton_check.type is "DFA" (one target per state and symbol) or "NFA" (a list of
targets per state and symbol, plus "ε" moves when the exercise allows them). The
reference may be either kind; acceptance is computed the same way for both.

The check is a full language-equivalence test (separating_word): a breadth-first search
over pairs of states of the two machines, after determinising NFAs on the fly (subset
construction). It either proves the languages equal or returns the shortest separating
word – shortest first, then alphabetical. A transition the student did not define means
"reject" (an implicit trap state = the empty set of states), which is friendlier for
beginners than forcing a total DFA.
"""
import itertools
import json
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Optional

AUTOMATA_DIR = Path(__file__).resolve().parent.parent / "static" / "content" / "automata"

EPSILON = "ε"
MAX_STATES = 20
MAX_NAME_LEN = 20
MAX_PAIRS = 100_000  # pairs of (student, reference) state sets explored before giving up


class DfaCheckError(ValueError):
    """Problem in the student's automaton, with a Hebrew message for the UI."""


def _targets(row: Dict[str, Any], sym: str) -> List[str]:
    t = row.get(sym)
    if t is None or t == "":
        return []
    return [t] if isinstance(t, str) else list(t)


def epsilon_closure(automaton: Dict[str, Any], states) -> frozenset:
    transitions = automaton.get("transitions") or {}
    seen, stack = set(states), list(states)
    while stack:
        for nxt in _targets(transitions.get(stack.pop()) or {}, EPSILON):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return frozenset(seen)


def accepts(automaton: Dict[str, Any], word: str) -> bool:
    """Acceptance for a DFA (str targets) or an NFA (list targets, optional ε moves)."""
    transitions = automaton.get("transitions") or {}
    current = epsilon_closure(automaton, [automaton["start_state"]])
    for sym in word:
        step = {t for s in current for t in _targets(transitions.get(s) or {}, sym)}
        current = epsilon_closure(automaton, step)
        if not current:
            return False  # undefined transitions -> implicit trap
    return bool(current & set(automaton.get("accept_states") or []))


def _validate_states(automaton: Any) -> List[str]:
    if not isinstance(automaton, dict):
        raise DfaCheckError("האוטומט לא נשלח בפורמט תקין.")
    states = automaton.get("states")
    if not isinstance(states, list) or not states:
        raise DfaCheckError("צריך להגדיר לפחות מצב אחד.")
    if len(states) > MAX_STATES:
        raise DfaCheckError(f"אפשר להגדיר עד {MAX_STATES} מצבים.")
    for s in states:
        if not isinstance(s, str) or not s.strip() or len(s) > MAX_NAME_LEN:
            raise DfaCheckError(f"שם מצב לא תקין: צריך טקסט באורך 1 עד {MAX_NAME_LEN} תווים.")
    if len(set(states)) != len(states):
        raise DfaCheckError("יש שני מצבים עם אותו שם.")
    if automaton.get("start_state") not in states:
        raise DfaCheckError("צריך לבחור מצב התחלה מתוך המצבים.")
    accept = automaton.get("accept_states") or []
    if not isinstance(accept, list) or any(s not in states for s in accept):
        raise DfaCheckError("מצב מקבל חייב להיות אחד מהמצבים שהוגדרו.")
    return states


def validate_student_dfa(dfa: Any, alphabet: List[str]) -> Dict[str, Any]:
    """Return a cleaned copy of the student's DFA or raise DfaCheckError."""
    return validate_student(dfa, alphabet, "DFA")


def validate_student(automaton: Any, alphabet: List[str], kind: str = "DFA",
                     epsilon: bool = False) -> Dict[str, Any]:
    """Cleaned copy of the student's DFA/NFA, or DfaCheckError with a Hebrew message."""
    states = _validate_states(automaton)
    symbols = list(alphabet) + ([EPSILON] if kind == "NFA" and epsilon else [])
    raw = automaton.get("transitions") or {}
    if not isinstance(raw, dict):
        raise DfaCheckError("טבלת המעברים לא בפורמט תקין.")
    transitions: Dict[str, Dict[str, Any]] = {}
    for src, row in raw.items():
        if src not in states:
            raise DfaCheckError(f"מעבר יוצא ממצב שלא הוגדר: {src}")
        if not isinstance(row, dict):
            raise DfaCheckError("טבלת המעברים לא בפורמט תקין.")
        for sym, dst in row.items():
            if sym not in symbols:
                if sym == EPSILON:
                    raise DfaCheckError("בתרגיל הזה אין מעברי ε.")
                raise DfaCheckError(f"הסימן {sym} לא שייך לאלפבית של התרגיל.")
            if kind == "DFA":
                if dst in (None, ""):
                    continue  # left empty in the editor
                if not isinstance(dst, str):
                    raise DfaCheckError("ב-DFA יש לכל היותר מעבר אחד לכל מצב ותו.")
                targets = [dst]
            else:
                if dst in (None, ""):
                    continue
                targets = [dst] if isinstance(dst, str) else dst
                if not isinstance(targets, list) or not all(isinstance(t, str) for t in targets):
                    raise DfaCheckError("טבלת המעברים לא בפורמט תקין.")
            for t in targets:
                if t not in states:
                    raise DfaCheckError(f"מעבר למצב שלא הוגדר: {t}")
            if targets:
                transitions.setdefault(src, {})[sym] = targets[0] if kind == "DFA" else list(dict.fromkeys(targets))

    return {"states": states, "start_state": automaton["start_state"],
            "accept_states": list(dict.fromkeys(automaton.get("accept_states") or [])),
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


def _move(automaton: Dict[str, Any], states: frozenset, sym: str) -> frozenset:
    transitions = automaton.get("transitions") or {}
    return epsilon_closure(automaton, {t for s in states for t in _targets(transitions.get(s) or {}, sym)})


def separating_word(student: Dict[str, Any], reference: Dict[str, Any],
                    alphabet: List[str]) -> Optional[Dict[str, Any]]:
    """
    None if L(student) = L(reference); otherwise the shortlex-first word on which they
    disagree, with what the reference does on it.

    BFS over pairs (S, R) of state sets, one per machine, starting from the ε-closures of
    the start states and trying symbols in alphabet order. Every pair is reached first by
    its shortlex-least word, so the first pair dequeued whose acceptance differs gives the
    shortlex-least separating word. Finitely many pairs exist, so the search ends; when
    it ends without a difference, no word separates the machines.
    """
    accept_s = set(student.get("accept_states") or [])
    accept_r = set(reference.get("accept_states") or [])
    start = (epsilon_closure(student, [student["start_state"]]), epsilon_closure(reference, [reference["start_state"]]))
    parent: Dict[tuple, Optional[tuple]] = {start: None}
    queue = deque([start])
    while queue:
        pair = queue.popleft()
        s_set, r_set = pair
        expected = bool(r_set & accept_r)
        if bool(s_set & accept_s) != expected:
            letters = []
            node = pair
            while parent[node] is not None:
                node, sym = parent[node]
                letters.append(sym)
            return {"word": "".join(reversed(letters)), "expected": "accept" if expected else "reject"}
        for sym in alphabet:
            nxt = (_move(student, s_set, sym), _move(reference, r_set, sym))
            if nxt not in parent:
                parent[nxt] = (pair, sym)
                if len(parent) > MAX_PAIRS:
                    raise DfaCheckError("האוטומט גדול מדי לבדיקה. נסו אוטומט עם פחות מצבים או פחות מעברים.")
                queue.append(nxt)
    return None


def load_module(module_id: int) -> Dict[str, Any]:
    path = AUTOMATA_DIR / f"module-{module_id}" / "module.json"
    if not path.exists():
        raise LookupError("המודול לא נמצא.")
    return json.loads(path.read_text(encoding="utf-8"))


def load_check(module_id: int, exercise_id: str) -> Dict[str, Any]:
    for ex in load_module(module_id).get("exercises", []):
        if ex.get("id") == exercise_id:
            if "automaton_check" not in ex:
                break
            return ex["automaton_check"]
    raise LookupError("לתרגיל הזה אין בדיקת אוטומט.")


def check_exercise(module_id: int, exercise_id: str, automaton: Any) -> Dict[str, Any]:
    check = load_check(module_id, exercise_id)
    alphabet = check["alphabet"]
    student = validate_student(automaton, alphabet, check.get("type", "DFA"), bool(check.get("epsilon")))
    diff = separating_word(student, check["reference"], alphabet)
    return {"correct": diff is None, "method": "equivalence", "counterexample": diff}
