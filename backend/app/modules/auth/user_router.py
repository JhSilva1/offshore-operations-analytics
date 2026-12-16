"""User administration endpoints (Administrator only: users:read and users:write)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth import user_service
from app.modules.auth.dependencies import require_permission
from app.modules.auth.models import User
from app.modules.auth.router import client_info
from app.modules.auth.user_schemas import UserAdminOut, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])

DENIED = {401: {"description": "Not signed in"}, 403: {"description": "Missing permission"}}


@router.get("", response_model=list[UserAdminOut], responses=DENIED)
def list_users(
    _: Annotated[User, require_permission("users:read")],
    db: Annotated[Session, Depends(get_db)],
) -> list[UserAdminOut]:
    return user_service.list_users(db)


@router.patch(
    "/{user_id}",
    response_model=UserAdminOut,
    responses={
        **DENIED,
        404: {"description": "User not found"},
        422: {"description": "Change not allowed"},
    },
)
def update_user(
    user_id: int,
    change: UserUpdate,
    request: Request,
    actor: Annotated[User, require_permission("users:write")],
    db: Annotated[Session, Depends(get_db)],
) -> UserAdminOut:
    """Change role, activate or deactivate, or unlock a user. Every change is audited."""
    try:
        return user_service.update_user(db, actor, user_id, change, client_info(request))
    except user_service.UserNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
    except user_service.UserChangeError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
