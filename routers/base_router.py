from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

router = APIRouter()

@router.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    # הפתרון המנצח: request מועבר ראשון, ואחריו שם התבנית
    return templates.TemplateResponse(request, "modules.html")

@router.get("/modules", response_class=HTMLResponse)
async def modules_page(request: Request):
    return templates.TemplateResponse(request, "modules.html")

@router.get("/module/{module_id}", response_class=HTMLResponse)
async def module_page(request: Request, module_id: int):
    # כאן מעבירים משתנים נוספים בתוך מילון בסוף, ללא המילה request
    return templates.TemplateResponse(request, "module.html", {"module_id": module_id})
