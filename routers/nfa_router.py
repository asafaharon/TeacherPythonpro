"""NFA lab (/nfa): the page, a step-by-step run, and the subset construction. No AI needed."""
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from services.nfa_lab import PRESETS, NfaLabError, simulate, subset_construction, validate_nfa

BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

router = APIRouter(prefix="/nfa", tags=["NFA lab"])


class AutomatonRequest(BaseModel):
    automaton: Dict[str, Any]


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
