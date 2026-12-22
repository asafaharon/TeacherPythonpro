"""
NFA from a Hebrew description (the optional AI part of the NFA lab, POST /nfa/generate).

The model's answer is never shown as is: it must be JSON, and the automaton must pass
services/nfa_lab.validate_nfa (states, alphabet, start/accepting states, every target a
declared state, "ε" only as a move). Anything else becomes NfaLabError with a Hebrew
message. A valid NFA is then checked for structural problems (nfa_lab.structure_problems:
no accepting state, unreachable states, dead states, unused symbols), and run on the example
words the model listed. Every problem is returned as a warning and verified is False; the
NFA is still loaded into the editor, and the page says it needs checking.

Model: chat_completion(client, "ai_chat") – the gpt-4o-mini entry of
services/models_config.py, used here without adding a new entry to that file.
"""
import json
import logging
from typing import Any, Dict, List

from services.ai_errors import chat_completion
from services.dfa_check import EPSILON, accepts
from services.nfa_lab import MAX_ALPHABET, MAX_STATES, NfaLabError, structure_problems, validate_nfa
from services.openai_client import make_openai_client

logger = logging.getLogger(__name__)
client = make_openai_client()

MODEL_USE = "ai_chat"
MAX_DESCRIPTION = 500
MAX_EXAMPLES = 10
EPSILON_ALIASES = {"eps", "epsilon", "ε", "λ", "lambda", ""}

SYSTEM_PROMPT = (
    "You are an expert in automata theory who builds a nondeterministic finite automaton (NFA) "
    "for a language described in Hebrew. Think in English; write the explanation in Hebrew. "
    "Prefer a small NFA that uses nondeterminism (guessing) and, when it helps, epsilon moves. "
    f"Use at most {MAX_STATES} states and an alphabet of at most {MAX_ALPHABET} single characters. "
    "If the language is not regular, do not build an automaton."
)

USER_TEMPLATE = (
    "Language description (Hebrew):\n\"{description}\"\n\n"
    "Return ONLY a JSON object of this form:\n"
    "{{\n"
    "  \"is_regular\": true,\n"
    "  \"alphabet\": [\"0\", \"1\"],\n"
    "  \"states\": [\"q0\", \"q1\", \"q2\"],\n"
    "  \"start_state\": \"q0\",\n"
    "  \"accept_states\": [\"q2\"],\n"
    "  \"transitions\": {{\"q0\": {{\"0\": [\"q0\"], \"1\": [\"q0\", \"q1\"], \"ε\": []}}, \"q1\": {{\"0\": [\"q2\"]}}}},\n"
    "  \"explanation\": \"הסבר קצר בעברית: מה כל מצב מסמן ואיפה יש ניחוש.\",\n"
    "  \"accepted_examples\": [\"10\"],\n"
    "  \"rejected_examples\": [\"\", \"01\"]\n"
    "}}\n"
    "Every transition value is a LIST of target states; use the key \"ε\" for epsilon moves; "
    "leave out moves that do not exist. If the language is not regular, return "
    "{{\"is_regular\": false, \"reason\": \"הסבר קצר בעברית\"}}."
)


def _clean_description(description: Any) -> str:
    text = description.strip() if isinstance(description, str) else ""
    if not text:
        raise NfaLabError("כתבו תיאור של שפה, למשל: מילים מעל {0,1} שמסתיימות ב-01.")
    if len(text) > MAX_DESCRIPTION:
        raise NfaLabError(f"התיאור ארוך מדי: עד {MAX_DESCRIPTION} תווים.")
    return text


def _normalise_epsilon(raw: Dict[str, Any]) -> Dict[str, Any]:
    """The model sometimes writes "eps" / "epsilon" / "" for ε; anything else is left to the validator."""
    rows = raw.get("transitions")
    if not isinstance(rows, dict):
        return raw
    fixed = {}
    for state, row in rows.items():
        if not isinstance(row, dict):
            fixed[state] = row
            continue
        new_row: Dict[str, Any] = {}
        for sym, dst in row.items():
            key = EPSILON if isinstance(sym, str) and sym.strip().lower() in EPSILON_ALIASES else sym
            if key == EPSILON and isinstance(new_row.get(EPSILON), list) and isinstance(dst, list):
                new_row[EPSILON] = new_row[EPSILON] + dst
            else:
                new_row[key] = dst
        fixed[state] = new_row
    return {**raw, "transitions": fixed}


def _examples(raw: Dict[str, Any], key: str, alphabet: List[str]) -> List[str]:
    words = raw.get(key)
    if not isinstance(words, list):
        return []
    return [w for w in words if isinstance(w, str) and all(c in alphabet for c in w)][:MAX_EXAMPLES]


def check_examples(nfa: Dict[str, Any], raw: Dict[str, Any]) -> List[str]:
    """Hebrew warnings for the model's own example words that the NFA gets wrong."""
    warnings = []
    for word in _examples(raw, "accepted_examples", nfa["alphabet"]):
        if not accepts(nfa, word):
            warnings.append(f"המילה {word or 'ε'} הייתה אמורה להתקבל, אבל ה-NFA דוחה אותה.")
    for word in _examples(raw, "rejected_examples", nfa["alphabet"]):
        if accepts(nfa, word):
            warnings.append(f"המילה {word or 'ε'} הייתה אמורה להידחות, אבל ה-NFA מקבל אותה.")
    return warnings


def parse_model_answer(content: Any) -> Dict[str, Any]:
    """Model text -> {automaton, explanation, warnings}, or NfaLabError in Hebrew."""
    try:
        raw = json.loads(content)
    except (TypeError, ValueError):
        raise NfaLabError("ה-AI החזיר תשובה שאינה בפורמט הנכון. נסו שוב, או נסחו את התיאור אחרת.")
    if not isinstance(raw, dict):
        raise NfaLabError("ה-AI החזיר תשובה שאינה בפורמט הנכון. נסו שוב, או נסחו את התיאור אחרת.")
    if raw.get("is_regular") is False:
        reason = raw.get("reason") if isinstance(raw.get("reason"), str) else ""
        raise NfaLabError(("לפי ה-AI השפה אינה רגולרית, ולכן אין לה NFA. " + reason.strip()[:300]).strip())
    try:
        nfa = validate_nfa(_normalise_epsilon(raw))
    except NfaLabError as exc:
        detail = str(exc).rstrip(".")
        raise NfaLabError(f"ה-AI החזיר אוטומט לא תקין: {detail}. אפשר לנסות שוב, או לבנות את ה-NFA בעורך.") from exc
    explanation = raw.get("explanation") if isinstance(raw.get("explanation"), str) else ""
    # structural problems first, then the model's own example words that the NFA gets wrong;
    # with any warning the page says "created, but needs checking" instead of success
    warnings = structure_problems(nfa) + check_examples(nfa, raw)
    return {"automaton": nfa, "explanation": explanation.strip()[:600], "warnings": warnings,
            "verified": not warnings}


async def generate_nfa(description: Any) -> Dict[str, Any]:
    text = _clean_description(description)
    logger.info("NFA request (%d chars)", len(text))
    response = await chat_completion(
        client, MODEL_USE,
        temperature=0.0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": USER_TEMPLATE.format(description=text)},
        ],
    )
    return parse_model_answer(response.choices[0].message.content)
