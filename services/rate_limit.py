"""
In-memory, per-IP sliding-window rate limit shared by every endpoint that calls OpenAI.
Each feature has its own bucket, so using the chat does not eat the DFA quota.
State lives in the process: it resets on restart and is not shared between workers.
"""
import time

from fastapi import Request

WINDOW_SEC = 300  # 5 דקות
MAX_REQS = 10     # מקסימום בקשות בחלון זמן, לכל IP ולכל bucket
RATE_LIMIT: dict[tuple[str, str], list[float]] = {}  # (bucket, ip) -> timestamps

LIMIT_MESSAGE = f"חרגת מהמגבלה ({MAX_REQS} בקשות / {WINDOW_SEC // 60} דקות). נסה שוב מאוחר יותר."


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def rate_limited(ip: str, bucket: str = "ask_ai") -> bool:
    """Records the request and returns True if it exceeds the limit."""
    now = time.time()
    key = (bucket, ip)
    RATE_LIMIT[key] = [t for t in RATE_LIMIT.get(key, []) if now - t < WINDOW_SEC]
    if len(RATE_LIMIT[key]) >= MAX_REQS:
        return True
    RATE_LIMIT[key].append(now)
    return False


def request_limited(request: Request, bucket: str) -> bool:
    return rate_limited(client_ip(request), bucket)
