"""User administration: list users, change role, activate or deactivate, unlock."""

from sqlalchemy.orm import Session

from app.domain.audit import changed_fields
from app.domain.auth import self_change_problem
from app.modules.audit import service as audit
from app.modules.auth import repository
from app.modules.auth.models import User
from app.modules.auth.service import ClientInfo
from app.modules.auth.user_schemas import UserAdminOut, UserUpdate


class UserNotFoundError(Exception):
    pass


class UserChangeError(Exception):
    pass


def to_admin_out(user: User) -> UserAdminOut:
    return UserAdminOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.name,
        is_active=user.is_active,
        last_login_at=user.last_login_at,
        locked_until=user.locked_until,
    )


def list_users(session: Session) -> list[UserAdminOut]:
    return [to_admin_out(user) for user in repository.list_users(session)]


def _snapshot(user: User) -> dict:
    return {"role": user.role.name, "is_active": user.is_active, "locked_until": user.locked_until}


def update_user(
    session: Session, actor: User, user_id: int, change: UserUpdate, client: ClientInfo
) -> UserAdminOut:
    user = repository.get_user_by_id(session, user_id)
    if user is None:
        raise UserNotFoundError(f"User {user_id} not found")
    problem = self_change_problem(actor.id, user.id, change.role, change.is_active)
    if problem:
        raise UserChangeError(problem)

    before = _snapshot(user)
    if change.role is not None and change.role != user.role.name:
        role = repository.get_role_by_name(session, change.role)
        if role is None:
            raise UserChangeError(f"Role '{change.role}' does not exist")
        user.role = role
    if change.is_active is not None:
        user.is_active = change.is_active
    if change.unlock:
        user.locked_until = None
        user.failed_login_count = 0

    changes = changed_fields(before, _snapshot(user))
    if changes:
        audit.record(
            session,
            "UPDATE",
            user_id=actor.id,
            entity_type="user",
            entity_id=user.id,
            ip_address=client.ip_address,
            user_agent=client.user_agent,
            changes=changes,
        )
    session.commit()
    session.refresh(user)
    return to_admin_out(user)
