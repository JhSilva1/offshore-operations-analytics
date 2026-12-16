"""Auth endpoints: sign in (web app and API clients), sign out, who am I."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.rate_limit import limiter, login_limit
from app.db.session import get_db
from app.modules.auth import service
from app.modules.auth.dependencies import SESSION_COOKIE, CurrentUser
from app.modules.auth.schemas import LoginRequest, LoginResponse, TokenResponse, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])

INVALID = {"description": "Invalid email or password (same answer for every reason)"}
TOO_MANY = {"description": "Too many attempts from this address; wait a minute"}


def client_info(request: Request) -> service.ClientInfo:
    return service.ClientInfo(
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def _login_or_401(db: Session, email: str, password: str, request: Request):
    try:
        return service.login(db, email, password, client_info(request), get_settings())
    except service.AuthenticationError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(error),
            headers={"WWW-Authenticate": "Bearer"},
        ) from None


@router.post("/login", response_model=LoginResponse, responses={401: INVALID, 429: TOO_MANY})
@limiter.limit(login_limit)
def login(
    request: Request,
    response: Response,
    body: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
) -> LoginResponse:
    """Web app sign-in: the token goes in an httpOnly cookie that page scripts cannot read."""
    result = _login_or_401(db, body.email, body.password, request)
    settings = get_settings()
    response.set_cookie(
        SESSION_COOKIE,
        result.token.token,
        max_age=settings.jwt_access_token_expire_minutes * 60,
        httponly=True,  # not readable by JavaScript: an XSS bug cannot steal the session
        secure=settings.auth_cookie_secure,  # only over HTTPS (browsers allow localhost)
        samesite="strict",  # never sent by requests started from other sites (CSRF)
        path="/api",
    )
    return LoginResponse(user=result.user, expires_at=result.token.expires_at)


@router.post("/token", response_model=TokenResponse, responses={401: INVALID, 429: TOO_MANY})
@limiter.limit(login_limit)
def token(
    request: Request,
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Annotated[Session, Depends(get_db)],
) -> TokenResponse:
    """OAuth2 password flow for Swagger's Authorize button and API clients.

    The `username` field takes the e-mail.
    """
    result = _login_or_401(db, form.username, form.password, request)
    return TokenResponse(access_token=result.token.token, expires_at=result.token.expires_at)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request, response: Response, user: CurrentUser, db: Annotated[Session, Depends(get_db)]
) -> None:
    """Removes the session cookie. A bearer token stays valid until it expires (60 minutes)."""
    service.logout(db, user.id, client_info(request))
    response.delete_cookie(
        SESSION_COOKIE,
        path="/api",
        secure=get_settings().auth_cookie_secure,
        httponly=True,
        samesite="strict",
    )


@router.get("/me", response_model=UserOut, responses={401: {"description": "Not signed in"}})
def me(user: CurrentUser) -> UserOut:
    return service.to_user_out(user)
