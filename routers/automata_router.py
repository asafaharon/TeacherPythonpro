"""Automata learning track: track home, unit pages, all-exercises page, and the exercise checker."""
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from services.templating import make_templates
from pydantic import BaseModel, Field

from services.dfa_check import DfaCheckError, check_exercise
from services.not_found import content_exists

BASE_DIR = Path(__file__).resolve().parent.parent
templates = make_templates()

router = APIRouter(prefix="/automata", tags=["Automata track"])


class CheckRequest(BaseModel):
    module_id: int = Field(ge=1)
    exercise_id: str = Field(min_length=1, max_length=40)
    automaton: Dict[str, Any]


@router.get("", response_class=HTMLResponse)
async def automata_home(request: Request):
    return templates.TemplateResponse(request, "automata.html")


@router.get("/exercises", response_class=HTMLResponse)
async def automata_exercises(request: Request):
    return templates.TemplateResponse(request, "automata_exercises.html")


@router.get("/module/{module_id}", response_class=HTMLResponse)
async def automata_module_page(request: Request, module_id: str):
    if not content_exists("automata", module_id):
        raise HTTPException(status_code=404, detail=f"אין יחידה מספר {module_id} במסלול האוטומטים.")
    return templates.TemplateResponse(request, "module.html", {"module_id": int(module_id), "track": "automata"})


@router.post("/check")
async def check_automaton(payload: CheckRequest):
    """
    Compare the student's DFA/NFA with the exercise's reference on all words up to the
    exercise's length. The answer holds only "correct" and the shortest counterexample.
    """
    try:
        return {"ok": True, **check_exercise(payload.module_id, payload.exercise_id, payload.automaton)}
    except DfaCheckError as e:
        return JSONResponse({"ok": False, "message": str(e)}, status_code=400)
    except LookupError as e:
        return JSONResponse({"ok": False, "message": str(e)}, status_code=404)
