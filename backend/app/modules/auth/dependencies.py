"""FastAPI dependencies that identify the signed-in user.

The token is read from the Authorization header (Swagger, API clients) or, if absent, from
the httpOnly session cookie set by the web app's login (ADR-0009).
"""

from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import InvalidTokenError, decode_access_token
from app.db.session import get_db
from app.modules.auth import repository
from app.modules.auth.models import User

SESSION_COOKIE = "ooad_session"
TOKEN_URL = "/api/v1/auth/token"  # noqa: S105 - a URL, not a password

bearer = OAuth2PasswordBearer(tokenUrl=TOKEN_URL, auto_error=False)


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    header_token: Annotated[str | None, Depends(bearer)],
) -> User:
    token = header_token or request.cookies.get(SESSION_COOKIE)
    if not token:
        raise _unauthorized()
    try:
        claims = decode_access_token(token, get_settings())
    except InvalidTokenError:
        raise _unauthorized() from None
    user = repository.get_user_by_id(db, claims.user_id)
    if user is None or not user.is_active:
        raise _unauthorized()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
