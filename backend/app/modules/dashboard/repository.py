"""Runs the KPI reference queries (analytics/sql/kpi/) and the few lookups the dashboard needs.

The SQL files are the single definition of each KPI (docs/kpi-catalog.md). In the Docker image
they are copied to /analytics/sql/kpi, which is REPO_ROOT/analytics/sql/kpi there too.
"""

from functools import lru_cache
from typing import Any

from sqlalchemy import TextClause, select, text
from sqlalchemy.orm import Session

from app.core.config import REPO_ROOT
from app.modules.fleet.models import Vessel, VesselType

KPI_SQL_DIR = REPO_ROOT / "analytics" / "sql" / "kpi"


@lru_cache
def _query(name: str) -> TextClause:
    """Read one reference query once per process. Names come from domain.kpi, never from input."""
    return text((KPI_SQL_DIR / f"{name}.sql").read_text(encoding="utf-8"))


def run_kpi(session: Session, name: str, **params: Any) -> dict[str, Any]:
    return dict(session.execute(_query(name), params).mappings().one())


def vessel_exists(session: Session, code: str) -> bool:
    return session.scalar(select(Vessel.id).where(Vessel.code == code)) is not None


def list_vessels(session: Session) -> list[tuple[str, str, str, str]]:
    statement = (
        select(Vessel.code, Vessel.name, VesselType.code, Vessel.status)
        .join(VesselType, VesselType.id == Vessel.vessel_type_id)
        .order_by(Vessel.code)
    )
    return [tuple(row) for row in session.execute(statement)]
