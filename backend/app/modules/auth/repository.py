"""Database access for users and roles. The only place in the auth module that runs queries."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.modules.auth.models import Role, User


def get_user_by_email(session: Session, email: str) -> User | None:
    statement = (
        select(User)
        .where(func.lower(User.email) == email.lower())
        .options(selectinload(User.role).selectinload(Role.permissions))
    )
    return session.scalars(statement).one_or_none()


def get_user_by_id(session: Session, user_id: int) -> User | None:
    statement = (
        select(User)
        .where(User.id == user_id)
        .options(selectinload(User.role).selectinload(Role.permissions))
    )
    return session.scalars(statement).one_or_none()


def list_users(session: Session) -> list[User]:
    statement = select(User).options(selectinload(User.role)).order_by(User.email)
    return list(session.scalars(statement))


def get_role_by_name(session: Session, name: str) -> Role | None:
    return session.scalars(select(Role).where(Role.name == name)).one_or_none()


def add_user(session: Session, user: User) -> User:
    session.add(user)
    session.flush()  # assigns the id
    return user
