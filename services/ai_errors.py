"""
One way to call OpenAI and one way to report its failures.

chat_completion() picks the model from services/models_config.py and turns the OpenAI
errors the UI should explain (missing model, bad key, quota, network, other API
status) into AIServiceError. Routers catch that and answer with ai_error_response():
JSON with a plain Hebrew message and 503/502 instead of a 500.
The log line names the error type, the use and the model; never the error text,
which can quote part of the API key.
"""
import logging

import openai
from fastapi.responses import JSONResponse

from services.models_config import model_for

logger = logging.getLogger(__name__)

OPENAI_ERRORS = (
    openai.NotFoundError,
    openai.AuthenticationError,
    openai.RateLimitError,
    openai.APIConnectionError,  # includes APITimeoutError
    openai.APIStatusError,      # any other HTTP error from the API
)

MODEL_UNAVAILABLE = "המודל המוגדר לא זמין, יש לעדכן את ההגדרות."
SERVICE_UNAVAILABLE = "שירות ה-AI לא זמין כרגע, נסה שוב מאוחר יותר."


class AIServiceError(Exception):
    def __init__(self, use: str, model: str, cause: Exception):
        self.use, self.model, self.cause = use, model, cause
        if isinstance(cause, openai.NotFoundError):
            self.kind, self.status, self.message = "model_not_found", 503, MODEL_UNAVAILABLE
        elif isinstance(cause, openai.AuthenticationError):
            self.kind, self.status, self.message = "auth", 503, SERVICE_UNAVAILABLE
        elif isinstance(cause, openai.RateLimitError):
            self.kind, self.status, self.message = "rate_limit", 503, SERVICE_UNAVAILABLE
        elif isinstance(cause, openai.APIConnectionError):
            self.kind, self.status, self.message = "connection", 503, SERVICE_UNAVAILABLE
        else:
            self.kind, self.status, self.message = "api_error", 502, SERVICE_UNAVAILABLE
        super().__init__(f"{type(cause).__name__} for model {model} ({use})")


async def chat_completion(client, use: str, **kwargs):
    """client.chat.completions.create with the configured model for `use`."""
    model = model_for(use)
    try:
        return await client.chat.completions.create(model=model, **kwargs)
    except OPENAI_ERRORS as exc:
        logger.error(
            "OpenAI call failed: %s (status=%s, use=%s, model=%s)",
            type(exc).__name__, getattr(exc, "status_code", None), use, model,
        )
        raise AIServiceError(use, model, exc) from exc


def ai_error_response(exc: AIServiceError, **fields) -> JSONResponse:
    """JSON for the UI: the page's own fields plus error_kind and message."""
    return JSONResponse({**fields, "error_kind": exc.kind, "message": exc.message}, status_code=exc.status)
