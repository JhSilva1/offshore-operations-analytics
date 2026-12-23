"""Rate limiting with slowapi (in-memory, per process).

The key is the client IP. Behind the nginx proxy, uvicorn takes the real client IP from the
X-Forwarded-For header (see --forwarded-allow-ips in the backend Dockerfile).
"""

from fastapi import Request
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.core.config import get_settings

limiter = Limiter(key_func=get_remote_address)


def login_limit() -> str:
    return get_settings().login_rate_limit


def assistant_limit() -> str:
    return get_settings().assistant_rate_limit


def rate_limit_exceeded(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={"detail": "Too many attempts. Wait a minute and try again."},
        headers={"Retry-After": "60"},
    )
