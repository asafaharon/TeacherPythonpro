from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, Response
from fastapi.templating import Jinja2Templates
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

router = APIRouter()

@router.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    # landing page: what the site is, the two tracks, "continue where you stopped"
    return templates.TemplateResponse(request, "home.html")


@router.get("/about", response_class=HTMLResponse)
async def about_page(request: Request):
    return templates.TemplateResponse(request, "about.html")

@router.get("/modules", response_class=HTMLResponse)
async def modules_page(request: Request):
    return templates.TemplateResponse(request, "modules.html")

@router.get("/module/{module_id}", response_class=HTMLResponse)
async def module_page(request: Request, module_id: int):
    # כאן מעבירים משתנים נוספים בתוך מילון בסוף, ללא המילה request
    return templates.TemplateResponse(request, "module.html", {"module_id": module_id})


@router.get("/favicon.ico", include_in_schema=False)
async def favicon():
    # no icon yet; answer 204 so browsers do not log a 404 on every page
    return Response(status_code=204)
