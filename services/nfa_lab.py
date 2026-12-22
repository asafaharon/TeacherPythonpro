"""
NFA lab (/nfa): validation, ε-closure, a step-by-step run on a word, and the subset
construction (NFA -> DFA). Pure functions, no AI; the page works without OpenAI.

An NFA here is {alphabet, states, start_state, accept_states, transitions}, where
transitions[state][symbol] is a list of target states and the symbol "ε" is a move that
reads nothing. Every set of states is returned as a list in the order of `states`, so the
UI and the tests see the same, stable order.
"""
from collections import deque
from typing import Any, Dict, Iterable, List

from services.dfa_check import EPSILON, DfaCheckError, validate_student

MAX_STATES = 10        # 2^10 subsets at most: the construction always stays small
MAX_ALPHABET = 4
MAX_WORD = 40
EMPTY_SET = "∅"


class NfaLabError(ValueError):
    """Problem in the automaton or the word, with a Hebrew message for the UI."""


def _validate_alphabet(alphabet: Any) -> List[str]:
    if not isinstance(alphabet, list) or not alphabet:
        raise NfaLabError("צריך להגדיר אלפבית עם לפחות תו אחד.")
    if len(alphabet) > MAX_ALPHABET:
        raise NfaLabError(f"אפשר להגדיר עד {MAX_ALPHABET} תווים באלפבית.")
    for sym in alphabet:
        if not isinstance(sym, str) or len(sym) != 1 or not sym.strip():
            raise NfaLabError("כל תו באלפבית צריך להיות תו יחיד (למשל 0, 1, a או b).")
        if sym == EPSILON:
            raise NfaLabError("ε היא המילה הריקה ולא תו באלפבית. מעברי ε נכתבים בעמודה משלהם.")
    if len(set(alphabet)) != len(alphabet):
        raise NfaLabError("תו מופיע פעמיים באלפבית.")
    return list(alphabet)


def validate_nfa(raw: Any) -> Dict[str, Any]:
    """Cleaned copy of an NFA (from the editor or from the AI), or NfaLabError in Hebrew."""
    if not isinstance(raw, dict):
        raise NfaLabError("האוטומט לא נשלח בפורמט תקין.")
    alphabet = _validate_alphabet(raw.get("alphabet"))
    states = raw.get("states")
    if isinstance(states, list) and len(states) > MAX_STATES:
        raise NfaLabError(f"במעבדה אפשר להגדיר עד {MAX_STATES} מצבים.")
    rows = raw.get("transitions")
    if isinstance(rows, dict):
        for row in rows.values():
            for sym in (row if isinstance(row, dict) else {}):
                if sym not in alphabet and sym != EPSILON:
                    raise NfaLabError(f"הסימן {sym} לא שייך לאלפבית {{{','.join(alphabet)}}}.")
    try:
        clean = validate_student(raw, alphabet, "NFA", epsilon=True)
    except DfaCheckError as exc:
        raise NfaLabError(str(exc)) from exc
    return {"type": "NFA", "alphabet": alphabet, **clean}


def _ordered(nfa: Dict[str, Any], states: Iterable[str]) -> List[str]:
    members = set(states)
    return [s for s in nfa["states"] if s in members]


def _targets(nfa: Dict[str, Any], state: str, sym: str) -> List[str]:
    return list((nfa["transitions"].get(state) or {}).get(sym) or [])


def closure(nfa: Dict[str, Any], states: Iterable[str]) -> List[str]:
    """E(S): every state reachable from S by ε moves only (S included)."""
    seen = set(states)
    stack = list(seen)
    while stack:
        for nxt in _targets(nfa, stack.pop(), EPSILON):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return _ordered(nfa, seen)


def _accepting(nfa: Dict[str, Any], states: Iterable[str]) -> bool:
    return bool(set(states) & set(nfa["accept_states"]))


def simulate(nfa: Dict[str, Any], word: str) -> Dict[str, Any]:
    """
    The run of the NFA on `word`, one entry per symbol:
      before  – the active states before reading the symbol,
      moved   – the states reached by reading it (before the ε-closure),
      after   – E(moved), the active states afterwards,
      edges   – the arrows used, [from, symbol, to] (ε arrows of the closure are not listed).
    Once the set becomes empty the run is stuck; the remaining symbols are not read.
    """
    if not isinstance(word, str) or len(word) > MAX_WORD:
        raise NfaLabError(f"אפשר להריץ מילה באורך עד {MAX_WORD} תווים.")
    bad = sorted({c for c in word if c not in nfa["alphabet"]})
    if bad:
        raise NfaLabError(f"התו {bad[0]} לא שייך לאלפבית {{{','.join(nfa['alphabet'])}}}.")
    current = closure(nfa, [nfa["start_state"]])
    start = list(current)
    steps = []
    for i, sym in enumerate(word):
        if not current:
            break
        edges = [[s, sym, t] for s in current for t in _targets(nfa, s, sym)]
        moved = _ordered(nfa, (t for _, _, t in edges))
        after = closure(nfa, moved)
        steps.append({"index": i, "symbol": sym, "before": current, "moved": moved, "after": after, "edges": edges})
        current = after
    # the start set is never empty, so an empty set means some step left no run alive
    return {"word": word, "start": start, "steps": steps, "final": current,
            "accepted": _accepting(nfa, current), "stuck": not current}


def set_name(states: List[str]) -> str:
    return "{" + ", ".join(states) + "}" if states else EMPTY_SET


def subset_construction(nfa: Dict[str, Any]) -> Dict[str, Any]:
    """
    The subset construction, only on the subsets reachable from E(start), in the order
    they are discovered (BFS, symbols in alphabet order). Returns
      rows – one per DFA state: name, members, accepting, start, moves {symbol: name}
             (the order in which a student fills the table),
      dfa  – the resulting DFA (total: the empty set ∅ is a state when it is reached).
    """
    start = tuple(closure(nfa, [nfa["start_state"]]))
    order = [start]
    seen = {start}
    moves: Dict[tuple, Dict[str, tuple]] = {}
    queue = deque([start])
    while queue:
        current = queue.popleft()
        moves[current] = {}
        for sym in nfa["alphabet"]:
            nxt = tuple(closure(nfa, (t for s in current for t in _targets(nfa, s, sym))))
            moves[current][sym] = nxt
            if nxt not in seen:
                seen.add(nxt)
                order.append(nxt)
                queue.append(nxt)
    names = {subset: set_name(list(subset)) for subset in order}
    rows = [{"name": names[s], "members": list(s), "accepting": _accepting(nfa, s), "start": s == start,
             "moves": {sym: names[t] for sym, t in moves[s].items()}} for s in order]
    dfa = {
        "type": "DFA",
        "alphabet": list(nfa["alphabet"]),
        "states": [r["name"] for r in rows],
        "start_state": names[start],
        "accept_states": [r["name"] for r in rows if r["accepting"]],
        "transitions": {r["name"]: dict(r["moves"]) for r in rows},
    }
    return {"rows": rows, "dfa": dfa, "max_states": 2 ** len(nfa["states"])}


def _nfa(alphabet, states, start, accept, transitions):
    return {"type": "NFA", "alphabet": alphabet, "states": states, "start_state": start,
            "accept_states": accept, "transitions": transitions}


# Ready-made NFAs for the lab, the same automata as the examples of unit A2
# (tests/test_nfa_lab.py checks each one against `regex` on every word up to length 8).
PRESETS = [
    {"id": "ends-01", "sample": "1101", "label": "מילים שמסתיימות ב-01", "example": "דוגמה 1", "regex": "[01]*01",
     "automaton": _nfa(["0", "1"], ["p", "q", "r"], "p", ["r"],
                       {"p": {"0": ["p", "q"], "1": ["p"]}, "q": {"1": ["r"]}})},
    {"id": "second-last-1", "sample": "0110", "label": "התו השני מהסוף הוא 1", "example": "דוגמה 2", "regex": "[01]*1[01]",
     "automaton": _nfa(["0", "1"], ["p", "q", "r"], "p", ["r"],
                       {"p": {"0": ["p"], "1": ["p", "q"]}, "q": {"0": ["r"], "1": ["r"]}})},
    {"id": "eps-union", "sample": "0110", "label": "מעברי ε: מסתיימות ב-0 או באורך אי-זוגי", "example": "דוגמה 3",
     "regex": "[01]*0|[01]([01][01])*",
     "automaton": _nfa(["0", "1"], ["s", "a0", "a1", "b0", "b1"], "s", ["a1", "b1"],
                       {"s": {EPSILON: ["a0", "b0"]}, "a0": {"0": ["a0", "a1"], "1": ["a0"]},
                        "b0": {"0": ["b1"], "1": ["b1"]}, "b1": {"0": ["b0"], "1": ["b0"]}})},
    {"id": "a-star-b-star", "sample": "aab", "label": "מעבר ε: a* ואחריו b*", "example": "דוגמה 5", "regex": "a*b*",
     "automaton": _nfa(["a", "b"], ["x", "y"], "x", ["y"],
                       {"x": {"a": ["x"], EPSILON: ["y"]}, "y": {"b": ["y"]}})},
    {"id": "contains-101", "sample": "01011", "label": "מילים שמכילות 101", "example": "דוגמה 6", "regex": "[01]*101[01]*",
     "automaton": _nfa(["0", "1"], ["a", "b", "c", "d"], "a", ["d"],
                       {"a": {"0": ["a"], "1": ["a", "b"]}, "b": {"0": ["c"]}, "c": {"1": ["d"]},
                        "d": {"0": ["d"], "1": ["d"]}})},
]


def preset(preset_id: str) -> Dict[str, Any]:
    for p in PRESETS:
        if p["id"] == preset_id:
            return p
    raise LookupError("אין דוגמה מוכנה בשם הזה.")


def structure_problems(nfa: Dict[str, Any]) -> List[str]:
    """
    Structural problems of a (valid) NFA, in Hebrew. Used for AI-generated machines, which
    must not be shown as working when one of these holds:
      - no accepting state (the language is empty),
      - states that cannot be reached from the start state (orphans),
      - reachable states from which no accepting state can be reached (every run there dies),
      - alphabet symbols that no transition reads at all.
    A state without a move on some symbol is NOT reported: in an NFA that is normal (the run dies).
    """
    problems: List[str] = []
    states, accept = nfa["states"], set(nfa["accept_states"])
    edges = [(s, sym, t) for s, row in nfa["transitions"].items() for sym, ts in row.items() for t in ts]
    if not accept:
        problems.append("אין אף מצב מקבל, ולכן ה-NFA לא מקבל אף מילה.")

    def reach(starts, forward=True):
        seen, stack = set(starts), list(starts)
        while stack:
            cur = stack.pop()
            for s, _, t in edges:
                a, b = (s, t) if forward else (t, s)
                if a == cur and b not in seen:
                    seen.add(b)
                    stack.append(b)
        return seen

    reachable = reach([nfa["start_state"]])
    orphans = [s for s in states if s not in reachable]
    if orphans:
        problems.append(f"אי אפשר להגיע ממצב ההתחלה למצבים: {', '.join(orphans)}.")
    if accept:
        alive = reach(accept, forward=False)
        dead = [s for s in states if s in reachable and s not in alive]
        if dead:
            problems.append(f"מהמצבים {', '.join(dead)} אי אפשר להגיע למצב מקבל, ולכן כל ריצה שמגיעה אליהם נכשלת.")
    used = {sym for _, sym, _ in edges}
    unused = [a for a in nfa["alphabet"] if a not in used]
    if unused:
        problems.append(f"אף מעבר לא קורא את התו {', '.join(unused)}, ולכן כל מילה שיש בה את התו הזה נדחית.")
    return problems
