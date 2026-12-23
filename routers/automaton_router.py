from fastapi import APIRouter, Request, Form
from fastapi.responses import HTMLResponse, JSONResponse
from services.templating import make_templates
from services.ai_errors import AIServiceError, ai_error_response
from services.automaton_service import generate_automaton_html
from services.dfa_presets import DFA_PRESETS
from services.rate_limit import LIMIT_MESSAGE, request_limited
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
templates = make_templates()

router = APIRouter()

@router.get("/automaton", response_class=HTMLResponse)
async def automaton_page(request: Request):
    # תוקן: request מועבר כפרמטר המיקומי הראשון כדי למנוע את שגיאת ה-dict ב-Render
    return templates.TemplateResponse(request, "automaton.html", {"presets": DFA_PRESETS})

@router.post("/generate_automaton", response_class=HTMLResponse)
async def generate_automaton(request: Request, description: str = Form(...)):
    if request_limited(request, "automaton"):
        return JSONResponse({"detail": LIMIT_MESSAGE}, status_code=429)
    try:
        return await generate_automaton_html(description)
    except AIServiceError as exc:
        return ai_error_response(exc, type="none", status="ai_error", user_message=exc.message, detail=exc.message)