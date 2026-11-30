# services/tm_language_library.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass(frozen=True)
class TMLanguage:
    id: str
    title: str
    description: str
    alphabet_hint: str
    examples_accept: List[str]
    examples_reject: List[str]
    spec: Dict[str, Any]


def _spec_only_as() -> Dict[str, Any]:
    # L = { a* } over alphabet {a,b}. Accepts empty.
    return {
        "type": "TM",
        "states": ["q0", "qa", "qr"],
        "input_alphabet": ["a", "b"],
        "tape_alphabet": ["a", "b", "_"],
        "blank": "_",
        "start_state": "q0",
        "accept_states": ["qa"],
        "reject_states": ["qr"],
        "transitions": [
            {"from": "q0", "read": "a", "to": "q0", "write": "a", "move": "R"},
            {"from": "q0", "read": "_", "to": "qa", "write": "_", "move": "S"},
            {"from": "q0", "read": "b", "to": "qr", "write": "b", "move": "S"},
        ],
    }


def _spec_even_as() -> Dict[str, Any]:
    # L = { a^(2k) } (even number of a). Treats any b/c as reject.
    return {
        "type": "TM",
        "states": ["qE", "qO", "qa", "qr"],
        "input_alphabet": ["a", "b"],
        "tape_alphabet": ["a", "b", "_"],
        "blank": "_",
        "start_state": "qE",
        "accept_states": ["qa"],
        "reject_states": ["qr"],
        "transitions": [
            {"from": "qE", "read": "a", "to": "qO", "write": "a", "move": "R"},
            {"from": "qO", "read": "a", "to": "qE", "write": "a", "move": "R"},
            {"from": "qE", "read": "_", "to": "qa", "write": "_", "move": "S"},
            {"from": "qO", "read": "_", "to": "qr", "write": "_", "move": "S"},
            {"from": "qE", "read": "b", "to": "qr", "write": "b", "move": "S"},
            {"from": "qO", "read": "b", "to": "qr", "write": "b", "move": "S"},
        ],
    }


def _t(frm: str, read: str, to: str, move: str, write: str | None = None) -> Dict[str, str]:
    """Transition helper; write defaults to the symbol read (i.e. leave the cell unchanged)."""
    return {"from": frm, "read": read, "to": to, "write": read if write is None else write, "move": move}


def _spec_anbn() -> Dict[str, Any]:
    # L = { a^n b^n | n>=1 }.
    # Phase 1 (qS/qA/qB): verify the input has the form a+ b+, then rewind (qRew).
    # Phase 2 (marking), correct only on inputs of that form:
    #   q0: mark the leftmost unmarked a as X; if none is left, accept iff no unmarked b remains
    #   q1: move right to the first unmarked b and mark it Y
    #   qBack: return to the left boundary and repeat
    return {
        "type": "TM",
        "states": ["qS", "qA", "qB", "qRew", "q0", "q1", "qBack", "qa", "qr"],
        "input_alphabet": ["a", "b"],
        "tape_alphabet": ["a", "b", "X", "Y", "_"],
        "blank": "_",
        "start_state": "qS",
        "accept_states": ["qa"],
        "reject_states": ["qr"],
        "transitions": [
            # qS: first symbol must be a (n >= 1)
            _t("qS", "a", "qA", "R"), _t("qS", "b", "qr", "S"), _t("qS", "_", "qr", "S"),
            # qA: inside the a-block
            _t("qA", "a", "qA", "R"), _t("qA", "b", "qB", "R"), _t("qA", "_", "qr", "S"),
            # qB: inside the b-block; an a after a b is out of order
            _t("qB", "b", "qB", "R"), _t("qB", "a", "qr", "S"), _t("qB", "_", "qRew", "L"),
            # qRew: rewind to the left boundary
            _t("qRew", "a", "qRew", "L"), _t("qRew", "b", "qRew", "L"), _t("qRew", "_", "q0", "R"),

            # q0: find an unmarked a
            _t("q0", "X", "q0", "R"), _t("q0", "Y", "q0", "R"),
            _t("q0", "a", "q1", "R", write="X"),
            _t("q0", "b", "qr", "S"),  # more b's than a's
            _t("q0", "_", "qa", "S"),  # everything matched
            # q1: find the matching unmarked b
            _t("q1", "a", "q1", "R"), _t("q1", "Y", "q1", "R"),
            _t("q1", "b", "qBack", "L", write="Y"),
            _t("q1", "_", "qr", "S"),  # more a's than b's
            # qBack: return to the left boundary
            _t("qBack", "a", "qBack", "L"), _t("qBack", "b", "qBack", "L"),
            _t("qBack", "X", "qBack", "L"), _t("qBack", "Y", "qBack", "L"),
            _t("qBack", "_", "q0", "R"),
        ],
    }


def _spec_anbncn() -> Dict[str, Any]:
    # L = { a^n b^n c^n | n>=1 } (NOT CFL).
    # Phase 1 (qS/qA/qB/qC): verify the input has the form a+ b+ c+, then rewind (qRew).
    # Phase 2 (marking), correct only on inputs of that form:
    #   q0: mark the leftmost unmarked a as X; if none is left, accept iff no unmarked b/c remains
    #   q1: find the first unmarked b, mark Y;  q2: find the first unmarked c, mark Z
    #   qBack: return to the left boundary and repeat
    return {
        "type": "TM",
        "states": ["qS", "qA", "qB", "qC", "qRew", "q0", "q1", "q2", "qBack", "qa", "qr"],
        "input_alphabet": ["a", "b", "c"],
        "tape_alphabet": ["a", "b", "c", "X", "Y", "Z", "_"],
        "blank": "_",
        "start_state": "qS",
        "accept_states": ["qa"],
        "reject_states": ["qr"],
        "transitions": [
            # qS: first symbol must be a (n >= 1)
            _t("qS", "a", "qA", "R"), _t("qS", "b", "qr", "S"), _t("qS", "c", "qr", "S"), _t("qS", "_", "qr", "S"),
            # qA: a-block, then b
            _t("qA", "a", "qA", "R"), _t("qA", "b", "qB", "R"), _t("qA", "c", "qr", "S"), _t("qA", "_", "qr", "S"),
            # qB: b-block, then c
            _t("qB", "b", "qB", "R"), _t("qB", "c", "qC", "R"), _t("qB", "a", "qr", "S"), _t("qB", "_", "qr", "S"),
            # qC: c-block until the end
            _t("qC", "c", "qC", "R"), _t("qC", "a", "qr", "S"), _t("qC", "b", "qr", "S"), _t("qC", "_", "qRew", "L"),
            # qRew: rewind to the left boundary
            _t("qRew", "a", "qRew", "L"), _t("qRew", "b", "qRew", "L"), _t("qRew", "c", "qRew", "L"),
            _t("qRew", "_", "q0", "R"),

            # q0: find an unmarked a
            _t("q0", "X", "q0", "R"), _t("q0", "Y", "q0", "R"), _t("q0", "Z", "q0", "R"),
            _t("q0", "a", "q1", "R", write="X"),
            _t("q0", "b", "qr", "S"), _t("q0", "c", "qr", "S"),  # leftover b/c
            _t("q0", "_", "qa", "S"),  # everything matched
            # q1: find an unmarked b
            _t("q1", "a", "q1", "R"), _t("q1", "Y", "q1", "R"),
            _t("q1", "b", "q2", "R", write="Y"),
            _t("q1", "Z", "qr", "S"), _t("q1", "c", "qr", "S"), _t("q1", "_", "qr", "S"),
            # q2: find an unmarked c
            _t("q2", "b", "q2", "R"), _t("q2", "Z", "q2", "R"),
            _t("q2", "c", "qBack", "L", write="Z"),
            _t("q2", "_", "qr", "S"),
            # qBack: return to the left boundary
            _t("qBack", "a", "qBack", "L"), _t("qBack", "b", "qBack", "L"), _t("qBack", "c", "qBack", "L"),
            _t("qBack", "X", "qBack", "L"), _t("qBack", "Y", "qBack", "L"), _t("qBack", "Z", "qBack", "L"),
            _t("qBack", "_", "q0", "R"),
        ],
    }


_LANGUAGES: List[TMLanguage] = [
    TMLanguage(
        id="astar",
        title="L = a* (רק a-ים)",
        description="כל מחרוזת שמכילה רק את האות a (כולל ריקה). כל הופעה של b דוחה.",
        alphabet_hint="Σ = {a,b}",
        examples_accept=["", "a", "aaaa"],
        examples_reject=["b", "ab", "aab"],
        spec=_spec_only_as(),
    ),
    TMLanguage(
        id="even_a",
        title="מספר זוגי של a",
        description="המכונה מקבלת אם מספר ה-a בקלט הוא זוגי. (כל b דוחה).",
        alphabet_hint="Σ = {a,b}",
        examples_accept=["", "aa", "aaaa"],
        examples_reject=["a", "aaa", "b"],
        spec=_spec_even_as(),
    ),
    TMLanguage(
        id="anbn",
        title="L = a^n b^n (n≥1)",
        description="מספר ה-a שווה למספר ה-b, וכל ה-a לפני ה-b.",
        alphabet_hint="Σ = {a,b}",
        examples_accept=["ab", "aabb", "aaabbb"],
        examples_reject=["", "abb", "aab", "ba", "aabbb", "abab"],
        spec=_spec_anbn(),
    ),
    TMLanguage(
        id="anbncn",
        title="L = a^n b^n c^n (n≥1) — TM כן, PDA לא",
        description="מספר ה-a שווה למספר ה-b שווה למספר ה-c, לפי הסדר a...b...c. זו שפה שאינה חופשית־הקשר.",
        alphabet_hint="Σ = {a,b,c}",
        examples_accept=["abc", "aabbcc", "aaabbbccc"],
        examples_reject=["", "aabbc", "aaabbbcc", "abcabc", "abcc", "acb"],
        spec=_spec_anbncn(),
    ),
]


def list_languages() -> List[Dict[str, Any]]:
    return [
        {
            "id": l.id,
            "title": l.title,
            "description": l.description,
            "alphabet_hint": l.alphabet_hint,
            "examples_accept": l.examples_accept,
            "examples_reject": l.examples_reject,
        }
        for l in _LANGUAGES
    ]


def get_language(language_id: str) -> TMLanguage:
    for l in _LANGUAGES:
        if l.id == language_id:
            return l
    raise ValueError(f"Unknown language_id: {language_id}")
