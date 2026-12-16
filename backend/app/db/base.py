"""Declarative base shared by every ORM model.

The naming convention gives every index and constraint a predictable name.
Without it, PostgreSQL invents names, and later migrations that drop or alter
a constraint cannot refer to it reliably.
"""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


# Every module's models.py is imported here so Alembic autogenerate sees all tables.
# Example, added in phase 3:  from app.modules.fleet import models as fleet_models  # noqa: F401
