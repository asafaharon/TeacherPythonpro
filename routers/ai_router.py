import json

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from services.ai_service import process_ai_question

router = APIRouter()

@router.post("/ask_ai")
async def ask_ai(req: Request):
    try:
        data = await req.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JSONResponse({"detail": "גוף הבקשה אינו JSON תקין."}, status_code=400)
    if not isinstance(data, dict):
        return JSONResponse({"detail": "גוף הבקשה חייב להיות אובייקט JSON."}, status_code=400)
    try:
        int(data.get("module_id") or 1)
    except (TypeError, ValueError):
        return JSONResponse({"detail": "module_id חייב להיות מספר."}, status_code=400)

    try:
        result = await process_ai_question(req, data)
        return result
    except Exception as e:
        return JSONResponse({"detail": f"שגיאה: {e}"}, status_code=500)
