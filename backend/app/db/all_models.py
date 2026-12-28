"""Imports every ORM model so that Base.metadata knows all tables.

Alembic (migrations/env.py) and the schema tests import this module.
Add a line here whenever a new module gets a models.py.
"""

from app.db.base import Base
from app.modules.alerts import models as alerts_models
from app.modules.audit import models as audit_models
from app.modules.auth import models as auth_models
from app.modules.costs import models as costs_models
from app.modules.equipment import models as equipment_models
from app.modules.etl import models as etl_models
from app.modules.fleet import models as fleet_models
from app.modules.fuel import models as fuel_models
from app.modules.hse import models as hse_models
from app.modules.maintenance import models as maintenance_models
from app.modules.missions import models as missions_models

__all__ = [
    "Base",
    "alerts_models",
    "audit_models",
    "auth_models",
    "costs_models",
    "equipment_models",
    "etl_models",
    "fleet_models",
    "fuel_models",
    "hse_models",
    "maintenance_models",
    "missions_models",
]
