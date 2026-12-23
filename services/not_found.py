"""
404 handling: a page request (a browser asking for HTML with GET) gets the Hebrew not-found
page (templates/404.html, status 404); API calls keep FastAPI's JSON {"detail": ...}.

Content routes call content_exists() so that /module/999 or /automata/module/999 are a real
404 page, instead of a page shell whose JSON then fails to load.
"""
from pathlib import Path

from fastapi import Request
from fastapi.exception_handlers import http_exception_handler
from starlette.exceptions import HTTPException as StarletteHTTPException

from services.templating import make_templates

CONTENT_DIR = Path(__file__).resolve().parent.parent / "static" / "content"
templates = make_templates()


def wants_html(request: Request) -> bool:
    return request.method == "GET" and "text/html" in request.headers.get("accept", "")


def content_exists(kind: str, module_id: str) -> bool:
    """kind: "python" (static/content/module-N) or "automata" (static/content/automata/module-N)."""
    if not module_id.isdigit():
        return False
    base = CONTENT_DIR / "automata" if kind == "automata" else CONTENT_DIR
    return (base / f"module-{int(module_id)}" / "module.json").is_file()


def not_found_page(request: Request, message: str = ""):
    return templates.TemplateResponse(request, "404.html", {"message": message}, status_code=404)


async def handle_http_exception(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404 and wants_html(request):
        message = exc.detail if isinstance(exc.detail, str) and exc.detail != "Not Found" else ""
        return not_found_page(request, message)
    return await http_exception_handler(request, exc)
