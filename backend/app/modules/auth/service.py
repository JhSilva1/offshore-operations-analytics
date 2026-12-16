"""Sign-in use cases: check credentials, apply the lockout rule, issue tokens, audit each try.

Every failure gives the same answer ("Invalid email or password"), whatever the reason,
so the API does not reveal which e-mails exist or which accounts are locked. The real
reason goes to the audit trail only.
"""

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import (
    AccessToken,
    create_access_token,
    hash_password,
    spend_verify_time,
    verify_password,
)
from app.domain.auth import (
    after_failed_attempt,
    is_locked,
    normalize_email,
    password_problems,
)
from app.modules.audit import service as audit
from app.modules.auth import repository
from app.modules.auth.models import User
from app.modules.auth.schemas import UserOut


class AuthenticationError(Exception):
    """Credentials refused. The message is the same for every reason."""


class UserCreationError(Exception):
    pass


@dataclass(frozen=True)
class ClientInfo:
    ip_address: str | None
    user_agent: str | None


@dataclass(frozen=True)
class LoginResult:
    user: UserOut
    token: AccessToken


def to_user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.name,
        permissions=sorted(permission.code for permission in user.role.permissions),
    )


def _refuse(
    session: Session, client: ClientInfo, email: str, reason: str, user: User | None
) -> AuthenticationError:
    audit.record(
        session,
        "LOGIN_FAILED",
        user_id=user.id if user else None,
        entity_type="user",
        entity_id=user.id if user else None,
        ip_address=client.ip_address,
        user_agent=client.user_agent,
        changes={"email": email[:255], "reason": reason},
    )
    session.commit()
    return AuthenticationError("Invalid email or password")


def login(
    session: Session,
    email: str,
    password: str,
    client: ClientInfo,
    settings: Settings,
    now: datetime | None = None,
) -> LoginResult:
    now = now or datetime.now(UTC)
    email = normalize_email(email)
    user = repository.get_user_by_email(session, email)

    if user is None:
        spend_verify_time(password)
        raise _refuse(session, client, email, "unknown_email", None)
    if not user.is_active:
        spend_verify_time(password)
        raise _refuse(session, client, email, "inactive", user)
    if is_locked(user.locked_until, now):
        spend_verify_time(password)
        raise _refuse(session, client, email, "locked", user)
    if not verify_password(password, user.password_hash):
        user.failed_login_count, locked_until = after_failed_attempt(user.failed_login_count, now)
        reason = "wrong_password"
        if locked_until is not None:
            user.locked_until = locked_until
            reason = "wrong_password_account_locked"
        raise _refuse(session, client, email, reason, user)

    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = now
    token = create_access_token(user.id, user.role.name, settings, now)
    audit.record(
        session,
        "LOGIN",
        user_id=user.id,
        entity_type="user",
        entity_id=user.id,
        ip_address=client.ip_address,
        user_agent=client.user_agent,
    )
    session.commit()
    return LoginResult(user=to_user_out(user), token=token)


def logout(session: Session, user_id: int, client: ClientInfo) -> None:
    audit.record(
        session,
        "LOGOUT",
        user_id=user_id,
        entity_type="user",
        entity_id=user_id,
        ip_address=client.ip_address,
        user_agent=client.user_agent,
    )
    session.commit()


def create_user(
    session: Session, email: str, full_name: str, password: str, role_name: str
) -> User:
    """Create an active user. Raises UserCreationError with a clear reason."""
    email = normalize_email(email)
    if "@" not in email or len(email) > 255:
        raise UserCreationError("e-mail is not valid")
    if not full_name.strip():
        raise UserCreationError("full name is required")
    problems = password_problems(password, email)
    if problems:
        raise UserCreationError("password " + "; ".join(problems))
    role = repository.get_role_by_name(session, role_name)
    if role is None:
        raise UserCreationError(f"role '{role_name}' does not exist")
    if repository.get_user_by_email(session, email) is not None:
        raise UserCreationError(f"a user with e-mail {email} already exists")
    user = repository.add_user(
        session,
        User(
            email=email,
            full_name=full_name.strip(),
            password_hash=hash_password(password),
            role_id=role.id,
        ),
    )
    audit.record(
        session,
        "CREATE",
        entity_type="user",
        entity_id=user.id,
        changes={"email": email, "role": role_name},
    )
    return user
