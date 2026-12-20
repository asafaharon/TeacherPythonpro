"""
NFA lab (/nfa): the page, a step-by-step run and the subset construction (no AI needed),
plus the optional POST /nfa/generate: an NFA from a Hebrew description (AI, rate limited).
"""
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from services.rate_limit import LIMIT_MESSAGE, request_limited

from services.ai_errors import AIServiceError, ai_error_response
from services.nfa_ai_service import generate_nfa
from services.nfa_lab import PRESETS, NfaLabError, simulate, subset_construction, validate_nfa

BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

router = APIRouter(prefix="/nfa", tags=["NFA lab"])


class AutomatonRequest(BaseModel):
    automaton: Dict[str, Any]


class GenerateRequest(BaseModel):
    description: str = Field(default="", max_length=2000)


class SimulateRequest(AutomatonRequest):
    word: str = Field(default="", max_length=200)


def _error(exc: NfaLabError) -> JSONResponse:
    return JSONResponse({"ok": False, "message": str(exc)}, status_code=400)


@router.get("", response_class=HTMLResponse)
async def nfa_page(request: Request):
    presets = [{k: p[k] for k in ("id", "label", "example", "automaton")} for p in PRESETS]
    return templates.TemplateResponse(request, "nfa.html", {"presets": presets})


@router.post("/simulate")
async def nfa_simulate(payload: SimulateRequest):
    try:
        nfa = validate_nfa(payload.automaton)
        return {"ok": True, "automaton": nfa, **simulate(nfa, payload.word)}
    except NfaLabError as exc:
        return _error(exc)


@router.post("/subset")
async def nfa_subset(payload: AutomatonRequest):
    try:
        nfa = validate_nfa(payload.automaton)
        return {"ok": True, **subset_construction(nfa)}
    except NfaLabError as exc:
        return _error(exc)


@router.post("/generate")
async def nfa_generate(request: Request, payload: GenerateRequest):
    """NFA from a Hebrew description. The model's answer is validated before it is returned."""
    if request_limited(request, "nfa"):
        return JSONResponse({"ok": False, "message": LIMIT_MESSAGE}, status_code=429)
    try:
        return {"ok": True, **await generate_nfa(payload.description)}
    except NfaLabError as exc:
        return _error(exc)
    except AIServiceError as exc:
        return ai_error_response(exc, ok=False)
