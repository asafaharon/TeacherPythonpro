"""
PDA lab (/pda) helpers that need no AI: ready-made NPDAs, validation of a manually built NPDA
(Hebrew messages), the path the student steps through, and the self-check of an AI-generated
NPDA on its own example words. The simulators themselves (services/pda_simulator.py) are
unchanged.
"""
import copy
from typing import Any, Dict, List

from services.pda_service import _normalize_pda
from services.pda_simulator import run_pda, run_pda_first_choice

MAX_STATES = 12
MAX_TRANSITIONS = 60
MAX_EXAMPLES = 12


class PdaLabError(ValueError):
    """Problem in a manually built NPDA, with a Hebrew message."""


def _pda(input_alphabet, stack_alphabet, states, accept, transitions):
    return _normalize_pda({
        "type": "PDA", "input_alphabet": input_alphabet, "stack_alphabet": stack_alphabet, "states": states,
        "start_state": states[0], "accept_states": accept, "initial_stack_symbol": "Z",
        "transitions": [{"from": f, "read": r, "pop": po, "push": pu, "to": t} for f, r, po, pu, t in transitions],
        "source": "preset",
    })


# Hand-written NPDAs (tests/test_lab_presets.py checks each against a predicate up to length 8).
PDA_PRESETS = [
    {"id": "anbn", "label": "aⁿbⁿ (n ≥ 0): אותו מספר של a ואחריו b",
     "pda": _pda(["a", "b"], ["Z", "A"], ["q0", "q1", "q2"], ["q2"], [
         ("q0", "a", "", ["A"], "q0"), ("q0", "", "", [], "q1"),
         ("q1", "b", "A", [], "q1"), ("q1", "", "Z", ["Z"], "q2")])},
    {"id": "wwr", "label": "wwᴿ: פלינדרומים באורך זוגי מעל {a,b}",
     "pda": _pda(["a", "b"], ["Z", "A", "B"], ["q0", "q1", "q2"], ["q2"], [
         ("q0", "a", "", ["A"], "q0"), ("q0", "b", "", ["B"], "q0"), ("q0", "", "", [], "q1"),
         ("q1", "a", "A", [], "q1"), ("q1", "b", "B", [], "q1"), ("q1", "", "Z", ["Z"], "q2")])},
    {"id": "balanced", "label": "סוגריים מאוזנים מעל {(,)}",
     "pda": _pda(["(", ")"], ["Z", "P"], ["q0", "qf"], ["qf"], [
         ("q0", "(", "", ["P"], "q0"), ("q0", ")", "P", [], "q0"), ("q0", "", "Z", ["Z"], "qf")])},
]
for p in PDA_PRESETS:
    p["pda"]["explanation"] = p["label"]


def _list(value) -> List[str]:
    if isinstance(value, str):
        value = value.replace(",", " ").split()
    return [str(v).strip() for v in (value or []) if str(v).strip()]


def validate_manual_pda(raw: Any) -> Dict[str, Any]:
    """A PDA from the manual editor -> normalized NPDA, or PdaLabError with a Hebrew message."""
    if not isinstance(raw, dict):
        raise PdaLabError("האוטומט לא נשלח בפורמט תקין.")
    states = _list(raw.get("states"))
    if not states:
        raise PdaLabError("צריך להגדיר לפחות מצב אחד.")
    if len(states) > MAX_STATES:
        raise PdaLabError(f"אפשר להגדיר עד {MAX_STATES} מצבים.")
    if len(set(states)) != len(states):
        raise PdaLabError("יש שני מצבים עם אותו שם.")
    start = str(raw.get("start_state") or "").strip()
    if start not in states:
        raise PdaLabError("מצב ההתחלה חייב להיות אחד מהמצבים.")
    accept = _list(raw.get("accept_states"))
    for s in accept:
        if s not in states:
            raise PdaLabError(f"מצב מקבל שלא הוגדר: {s}.")
    inputs = _list(raw.get("input_alphabet"))
    if not inputs or any(len(a) != 1 or a == "ε" for a in inputs):
        raise PdaLabError("אלפבית הקלט צריך לכלול תווים בודדים (ε לא יכול להיות תו באלפבית).")
    bottom = str(raw.get("initial_stack_symbol") or "Z").strip() or "Z"
    stack = list(dict.fromkeys(_list(raw.get("stack_alphabet")) + [bottom]))
    if any(len(a) != 1 or a == "ε" for a in stack):
        raise PdaLabError("אלפבית המחסנית צריך לכלול תווים בודדים.")
    rows = raw.get("transitions") or []
    if not isinstance(rows, list) or len(rows) > MAX_TRANSITIONS:
        raise PdaLabError(f"אפשר להגדיר עד {MAX_TRANSITIONS} מעברים.")
    transitions = []
    for i, t in enumerate(rows, 1):
        if not isinstance(t, dict):
            raise PdaLabError("טבלת המעברים לא בפורמט תקין.")
        frm, to = str(t.get("from") or "").strip(), str(t.get("to") or "").strip()
        read = str(t.get("read") or "").strip().replace("ε", "")
        pop = str(t.get("pop") or "").strip().replace("ε", "")
        push = t.get("push")
        push = list(str(push or "").replace("ε", "").replace(" ", "")) if not isinstance(push, list) else _list(push)
        if frm not in states:
            raise PdaLabError(f"מעבר {i}: המצב {frm or '(ריק)'} לא הוגדר.")
        if to not in states:
            raise PdaLabError(f"מעבר {i}: המצב {to or '(ריק)'} לא הוגדר.")
        if read and read not in inputs:
            raise PdaLabError(f"מעבר {i}: התו {read} לא שייך לאלפבית הקלט.")
        if pop and pop not in stack:
            raise PdaLabError(f"מעבר {i}: הסמל {pop} לא שייך לאלפבית המחסנית.")
        for sym in push:
            if sym not in stack:
                raise PdaLabError(f"מעבר {i}: הסמל {sym} (בדחיפה) לא שייך לאלפבית המחסנית.")
        transitions.append({"from": frm, "read": read, "pop": pop, "push": push, "to": to})
    pda = _normalize_pda({"type": "PDA", "input_alphabet": inputs, "stack_alphabet": stack, "states": states,
                          "start_state": start, "accept_states": accept, "initial_stack_symbol": bottom,
                          "transitions": transitions, "source": "manual"})
    pda["accept_states"] = accept  # _normalize_pda falls back to the start state; keep the student's choice
    return pda


def steps(pda: Dict[str, Any], word: str) -> Dict[str, Any]:
    """
    The single path the student steps through: an accepting path when one exists
    (path = "accepting"), otherwise the deterministic first-choice path (path = "first_choice",
    with the reason it stopped). The computation tree shows every branch.
    """
    accepted, trace = run_pda(pda, word)
    if accepted:
        return {"accepted": True, "path": "accepting", "trace": trace, "stop_reason": "accepted"}
    single = run_pda_first_choice(pda, word)
    return {"accepted": False, "path": "first_choice", "trace": single["trace"], "stop_reason": single["stop_reason"]}


def check_pda_examples(pda: Dict[str, Any]) -> Dict[str, Any]:
    """The model's own example words (simulation_examples) -> verified + Hebrew warnings."""
    examples = pda.get("simulation_examples") or {}
    words = lambda k: [w for w in (examples.get(k) or []) if isinstance(w, str)][:MAX_EXAMPLES] if isinstance(examples, dict) else []
    show = lambda w: "ε (המילה הריקה)" if w == "" else w
    warnings = []
    accepted, rejected = words("accepted"), words("rejected")
    if not accepted and not rejected:
        warnings.append("לא התקבלו מילות דוגמה, ולכן לא ניתן היה לבדוק את האוטומט.")
    for w in accepted:
        if not run_pda(copy.deepcopy(pda), w)[0]:
            warnings.append(f"המילה {show(w)} הייתה אמורה להתקבל, אבל האוטומט דוחה אותה.")
    for w in rejected:
        if run_pda(copy.deepcopy(pda), w)[0]:
            warnings.append(f"המילה {show(w)} הייתה אמורה להידחות, אבל האוטומט מקבל אותה.")
    return {"verified": not warnings, "warnings": warnings}
