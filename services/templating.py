"""
The one Jinja2 environment setup shared by every page router.

current_year() is a template global, so the footer (_footer.html) never shows a stale
hard-coded year.
"""
from datetime import date
from pathlib import Path

from fastapi.templating import Jinja2Templates

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"


def current_year() -> int:
    return date.today().year


def make_templates() -> Jinja2Templates:
    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
    templates.env.globals["current_year"] = current_year
    return templates
