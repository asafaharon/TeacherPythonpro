import json
import logging
from fastapi.responses import JSONResponse
from services.models_config import model_for
from services.openai_client import make_openai_client
from services.language_spec_service import build_language_spec, check_language_regularity
from services.dfa_validator import validate_dfa_against_spec

logger = logging.getLogger(__name__)
client = make_openai_client()

"""
====================================================================
 AUTOMATON SERVICE – Updated Version  
 - Reasoning in English
 - Output in Hebrew
====================================================================
"""

# -----------------------------------------------------------
# Validate and fix missing DFA fields
# -----------------------------------------------------------
def validate_and_fix_dfa(raw: dict) -> dict:
    """
    Makes the DFA formally TOTAL and safe to run.
    Missing transitions go to a closed sink state "TRAP"; any referenced but
    undeclared state also becomes a sink. Sinks are never accepting, and neither
    is a state named TRAP, even if the model marked it as accepting.
    """

    alphabet = raw.get("alphabet", ["0", "1"])
    states = list(dict.fromkeys(raw.get("states", []))) or ["q0"]
    start_state = raw.get("start_state", states[0])

    if start_state not in states:
        states.insert(0, start_state)

    accept_states = raw.get("accept_states", [])
    transitions = raw.get("transitions", {})

    fixed_transitions = {}
    referenced_states = dict.fromkeys(states)  # ordered set

    # --- Build transitions & collect referenced states ---
    for state in states:
        fixed_transitions[state] = {}

        for sym in alphabet:
            dst = transitions.get(state, {}).get(sym)

            if dst is None:
                dst = "TRAP"

            fixed_transitions[state][sym] = dst
            referenced_states[dst] = None

    # --- Add missing referenced states as sink states (in order of first reference) ---
    sink_states = [s for s in referenced_states if s not in fixed_transitions]
    for state in sink_states:
        fixed_transitions[state] = {sym: state for sym in alphabet}
        states.append(state)

    # --- Sink states must never be accepting ---
    accept_states = [
        s for s in dict.fromkeys(accept_states)
        if s in states and s not in sink_states and s != "TRAP"
    ]

    return {
        "type": "DFA",
        "alphabet": alphabet,
        "states": states,
        "start_state": start_state,
        "accept_states": accept_states,
        "transitions": fixed_transitions,
        "explanation": raw.get("explanation", ""),
        "logic": raw.get("logic", ""),
        "simulation": raw.get("simulation", {}),
    }





# -----------------------------------------------------------
# Build DFA from SPEC
# -----------------------------------------------------------
async def build_dfa_from_spec(spec: dict) -> dict:
    system_prompt = (
        "You are an expert in automata theory and DFA construction. "
        "Think and reason internally in ENGLISH only. "
        "BUT produce the final DFA explanation, logic, and all text fields IN HEBREW. "
        "You MUST build the DFA strictly based on the provided SPEC only. "
        "Do NOT interpret natural language. "
        "Use ONLY the formal_rules, alphabet, and state_logic from the SPEC. "
        "Your JSON output must be fully valid."
    )

    user_prompt = (
        "Build a DFA according to the following SPEC:\n\n"
        f"{json.dumps(spec, ensure_ascii=False)}\n\n"
        "Return ONLY valid JSON in the following structure (Hebrew content):\n\n"
        "{\n"
        "  \"type\": \"DFA\",\n"
        "  \"alphabet\": [\"0\", \"1\"],\n"
        "  \"states\": [\"q0\", \"q1\", \"q2\"],\n"
        "  \"start_state\": \"q0\",\n"
        "  \"accept_states\": [\"q1\"],\n"
        "  \"transitions\": {\n"
        "      \"q0\": {\"0\": \"q1\", \"1\": \"q0\"}\n"
        "  },\n"
        "  \"explanation\": \"הסבר בעברית על מה האוטומט מקבל.\",\n"
        "  \"logic\": \"היגיון הפעולה של האוטומט בעברית.\",\n"
        "  \"simulation\": {\n"
        "      \"accepted_example\": {},\n"
        "      \"rejected_example\": {}\n"
        "  }\n"
        "}\n"
    )

    response = await client.chat.completions.create(
        model=model_for("dfa_build"),
        temperature=0.0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )

    raw_dfa = json.loads(response.choices[0].message.content)
    return validate_and_fix_dfa(raw_dfa)


# -----------------------------------------------------------
# Repair DFA
# -----------------------------------------------------------
async def repair_dfa(description: str, spec: dict, dfa: dict, errors: list) -> dict:
    system_prompt = (
        "You are an expert in repairing incorrect DFAs. "
        "Think internally in ENGLISH, but OUTPUT all explanations in HEBREW. "
        "The corrected DFA must satisfy the SPEC completely."
    )

    user_prompt = (
        "The DFA failed validation.\n\n"
        f"Description:\n\"{description}\"\n\n"
        f"SPEC:\n{json.dumps(spec, ensure_ascii=False)}\n\n"
        f"Current DFA:\n{json.dumps(dfa, ensure_ascii=False)}\n\n"
        f"Errors:\n{json.dumps(errors, ensure_ascii=False)}\n\n"
        "Please FIX the DFA. Return ONLY valid JSON for the corrected DFA.\n"
        "The explanation and logic MUST be in Hebrew."
    )

    response = await client.chat.completions.create(
        model=model_for("dfa_build"),
        temperature=0.0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )

    fixed_raw = json.loads(response.choices[0].message.content)
    return validate_and_fix_dfa(fixed_raw)


# ספי מוצר – אפשר לכוונן
DISPLAY_THRESHOLD = 70      # מתחת לזה: low_confidence (עדיין מציגים)
STRICT_THRESHOLD = 95       # מתחת לזה מנסים Repair אחד


def _status_for(score: int) -> str:
    if score >= STRICT_THRESHOLD:
        return "high_confidence"
    if score >= DISPLAY_THRESHOLD:
        return "approximate"
    return "low_confidence"


async def generate_automaton_html(description: str) -> JSONResponse:
    logger.info("New automaton request: %s", description)

    # 0️⃣ בדיקת רגולריות
    regularity = await check_language_regularity(description)
    logger.info("Regularity check: %s", regularity)

    if not regularity.get("is_regular", False):
        return JSONResponse({
            "type": "none",
            "status": "non_regular_language",
            # הודעה קצרה וברורה למשתמש
            "user_message": "השפה שביקשת אינה שפה רגולרית ולכן לא ניתן לבנות עבורה אוטומט סופי.",
            # הסבר ארוך יותר (לא חובה להציג ב־UI)
            "details": regularity.get("reason", "")
        })

    # 1️⃣ בניית SPEC  2️⃣ בניית DFA ראשוני  3️⃣ אימות מול הדוגמאות
    spec = await build_language_spec(description)
    dfa = await build_dfa_from_spec(spec)
    validation = validate_dfa_against_spec(dfa, spec)
    logger.info("Validation result: %s", validation)
    source = "model"

    # 4️⃣ ניסיון Repair יחיד כשהציון נמוך מ-STRICT; שומרים את התוצאה הטובה מבין השתיים
    if validation["score"] < STRICT_THRESHOLD:
        try:
            repaired = await repair_dfa(description, spec, dfa, validation["errors"])
            validation2 = validate_dfa_against_spec(repaired, spec)
            logger.info("Repair result: %s", validation2)
            if validation2["score"] > validation["score"]:
                dfa, validation, source = repaired, validation2, "repaired"
        except Exception:
            logger.exception("DFA repair failed; keeping the original DFA")

    score = validation["score"]
    dfa["source"] = source
    dfa["accuracy"] = score
    dfa["status"] = _status_for(score)
    dfa["warnings"] = validation["errors"]
    if dfa["status"] == "low_confidence":
        dfa["note"] = (
            "⚠️ האוטומט הוצג ברמת אמינות נמוכה. "
            "ייתכן שאינו מייצג במדויק את השפה."
        )
    return JSONResponse(dfa)
