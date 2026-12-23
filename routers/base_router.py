from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from services.templating import make_templates
from pathlib import Path

from services.not_found import content_exists

BASE_DIR = Path(__file__).resolve().parent.parent
templates = make_templates()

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
async def module_page(request: Request, module_id: str):
    # an unknown module (/module/999, /module/abc) is the Hebrew 404 page, not a dead page shell
    if not content_exists("python", module_id):
        raise HTTPException(status_code=404, detail=f"אין מודול פייתון מספר {module_id}. במסלול יש 19 מודולים.")
    return templates.TemplateResponse(request, "module.html", {"module_id": int(module_id)})


@router.get("/favicon.ico", include_in_schema=False)
async def favicon():
    # no icon yet; answer 204 so browsers do not log a 404 on every page
    return Response(status_code=204)
