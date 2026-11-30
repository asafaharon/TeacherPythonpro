from fastapi.responses import JSONResponse
from services.module_service import build_module_summary
from services.rate_limit import LIMIT_MESSAGE, client_ip, rate_limited
from services.ai_errors import AIServiceError, ai_error_response, chat_completion
from services.openai_client import make_openai_client

client = make_openai_client()

async def process_ai_question(req, data):
    question = (data.get("question") or "").strip()
    module_id = int(data.get("module_id") or 1)

    if rate_limited(client_ip(req), "ask_ai"):
        return JSONResponse({"detail": LIMIT_MESSAGE}, status_code=429)

    if not question:
        return JSONResponse({"detail": "שאלה ריקה."}, status_code=400)

    summary = build_module_summary(module_id)
    system_msg = (
        "אתה עוזר בלמידת פייתון. ענה קצר ומדויק, מבוסס על תוכן המודול בלבד. "
        "אם אין תשובה במודול – אמור זאת."
    )
    user_msg = f"שאלה: {question}\n\nתקציר מודול:\n{summary}"

    try:
        resp = await chat_completion(
            client, "ai_chat",
            messages=[
                {"role": "system", "content": system_msg},
                {"role": "user", "content": user_msg}
            ],
            max_tokens=400,
            temperature=0.3
        )
        answer = resp.choices[0].message.content.strip()
        return {"answer": answer}
    except AIServiceError as e:
        return ai_error_response(e, detail=e.message)
    except Exception as e:
        return JSONResponse({"detail": f"שגיאה מהמודל: {e}"}, status_code=500)
