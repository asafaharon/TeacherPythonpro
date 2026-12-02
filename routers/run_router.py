from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter()

# Student code no longer runs on the server: the module page runs it in the browser
# with Pyodide (static/js/py-worker.js). This endpoint only tells old clients so.
@router.post("/run")
async def run_code():
    return JSONResponse(
        {"error": "הרצת קוד מתבצעת עכשיו בדפדפן. רעננו את הדף."},
        status_code=410,
    )
