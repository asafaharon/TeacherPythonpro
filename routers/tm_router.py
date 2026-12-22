# routers/tm_router.py
import copy
import logging
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse
from services.templating import make_templates
from pydantic import BaseModel, Field

from services.ai_errors import AIServiceError, ai_error_response
from services.rate_limit import LIMIT_MESSAGE, request_limited
from services.tm_language_library import get_language, list_languages
from services.tm_service import generate_tm_from_nl
from services.tm_checks import check_tm_examples, hebrew_spec_error
from services.tm_simulator import (
    init_config,
    snapshot_window,
    step_tm,
    run_tm,
    TMSpecError,
    validate_tm_spec,
)

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent

# חייב להיקרא router כדי שה-import ב-main.py יעבוד
router = APIRouter(prefix="/tm", tags=["TM"])
templates = make_templates()


class GenerateRequest(BaseModel):
    language_description: str = Field(min_length=3)
    alphabet_hint: Optional[str] = None


class InitRequest(BaseModel):
    spec: Dict[str, Any]
    input_str: str = ""
    window_radius: int = Field(default=12, ge=3, le=40)


class StepRequest(BaseModel):
    spec: Dict[str, Any]
    config: Dict[str, Any]
    window_radius: int = Field(default=12, ge=3, le=40)


class RunRequest(BaseModel):
    spec: Dict[str, Any]
    input_str: str = ""
    max_steps: int = Field(default=300, ge=1, le=5000)
    window_radius: int = Field(default=12, ge=3, le=40)


@router.get("", response_class=HTMLResponse)
async def tm_page(request: Request):
    # the ready-made machines go into the page, like the presets of the other labs
    return templates.TemplateResponse(request, "tm.html", {"presets": list_languages()})


@router.get("/languages")
async def tm_languages():
    """
    Ready-made, hand-written TMs (no LLM). List view: metadata and examples, no specs.
    """
    return {"ok": True, "languages": list_languages()}


@router.get("/languages/{language_id}")
async def tm_language(language_id: str):
    """
    One ready-made TM, including its spec, in the same shape /tm/generate returns.
    """
    try:
        lang = get_language(language_id)
    except ValueError:
        return JSONResponse({"ok": False, "message": "שפה לא קיימת"}, status_code=404)
    return {
        "ok": True,
        "type": "TM",
        "id": lang.id,
        "title": lang.title,
        "description": lang.description,
        "alphabet_hint": lang.alphabet_hint,
        "spec": copy.deepcopy(lang.spec),
        "explanation_he": lang.description,
        "examples": {"accepted": lang.examples_accept, "rejected": lang.examples_reject},
    }


@router.post("/generate")
async def tm_generate(payload: GenerateRequest, request: Request):
    """
    Generate a TM spec from natural language (the core product behavior).
    """
    if request_limited(request, "tm"):
        return JSONResponse({"ok": False, "message": LIMIT_MESSAGE}, status_code=429)

    try:
        spec = await generate_tm_from_nl(
            language_description=payload.language_description,
            alphabet_hint=payload.alphabet_hint,
        )

        if spec.get("type") == "none":
            return {"ok": False, "type": "none", "message": spec.get("explanation_he", "לא ניתן לייצר TM"), "raw": spec}

        # created, but not presented as verified: run it on its own example words first
        check = check_tm_examples(spec)
        return {
            "ok": True,
            "type": "TM",
            "spec": spec,
            "explanation_he": spec.get("explanation_he", ""),
            "examples": spec.get("examples", {}),
            "verified": check["verified"],
            "warnings": check["warnings"],
        }

    except AIServiceError as exc:
        return ai_error_response(exc, ok=False)  # message is added by ai_error_response
    except Exception:
        logger.exception("Unexpected TM generate error")
        return {"ok": False, "message": "שגיאה לא צפויה ביצירת TM"}


@router.post("/init")
async def tm_init(payload: InitRequest):
    """
    Initialize a run configuration for a given spec+input.
    """
    try:
        spec = payload.spec
        blank = spec.get("blank", "_")
        start_state = spec.get("start_state", "q0")

        config = init_config(
            input_str=payload.input_str,
            blank=blank,
            start_state=start_state,
        )

        return {
            "ok": True,
            "config": config,
            "window": snapshot_window(
                tape=config["tape"],
                head=config["head"],
                blank=blank,
                radius=payload.window_radius,
            ),
        }

    except TMSpecError as e:
        logger.warning("TM init failed: %s", e)
        return {"ok": False, "message": hebrew_spec_error(str(e))}
    except Exception:
        logger.exception("Unexpected TM init error")
        return {"ok": False, "message": "שגיאה לא צפויה באתחול"}


@router.post("/step")
async def tm_step(payload: StepRequest):
    """
    One step simulation (stateless; client holds config).
    """
    try:
        res = step_tm(payload.spec, payload.config, window_radius=payload.window_radius)
        return {"ok": True, **res}
    except TMSpecError as e:
        logger.warning("TM step failed: %s", e)
        return {"ok": False, "message": hebrew_spec_error(str(e))}
    except Exception:
        logger.exception("Unexpected TM step error")
        return {"ok": False, "message": "שגיאה לא צפויה בצעד"}


@router.post("/run")
async def tm_run(payload: RunRequest):
    """
    Full run (returns trace) - optional.
    """
    try:
        res = run_tm(
            spec=payload.spec,
            input_str=payload.input_str,
            max_steps=payload.max_steps,
            window_radius=payload.window_radius,
        )
        return {"ok": True, **res}
    except TMSpecError as e:
        logger.warning("TM run failed: %s", e)
        return {"ok": False, "message": hebrew_spec_error(str(e))}
    except Exception:
        logger.exception("Unexpected TM run error")
        return {"ok": False, "message": "שגיאה לא צפויה בהרצה"}


class ValidateRequest(BaseModel):
    spec: Dict[str, Any]


@router.post("/validate")
async def tm_validate(payload: ValidateRequest):
    """
    A machine built in the manual editor: the same validation as every run, with a Hebrew
    message (no AI). The page uses the machine only when ok is true.
    """
    spec = copy.deepcopy(payload.spec)
    spec.setdefault("type", "TM")
    spec.setdefault("blank", "_")
    try:
        validate_tm_spec(spec)
    except TMSpecError as e:
        return JSONResponse({"ok": False, "message": hebrew_spec_error(str(e))}, status_code=400)
    return {"ok": True, "spec": spec}
