"""Data access of the dashboard: the KPI reference queries (app/db/reference_queries.py) and the
vessel lookups it needs."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.reference_queries import KPI_SQL_DIR, run_kpi, run_kpi_rows
from app.modules.fleet.models import Vessel, VesselType

__all__ = ["KPI_SQL_DIR", "list_vessels", "run_kpi", "run_kpi_rows", "vessel_exists"]


def vessel_exists(session: Session, code: str) -> bool:
    return session.scalar(select(Vessel.id).where(Vessel.code == code)) is not None


def list_vessels(session: Session) -> list[tuple[str, str, str, str]]:
    statement = (
        select(Vessel.code, Vessel.name, VesselType.code, Vessel.status)
        .join(VesselType, VesselType.id == Vessel.vessel_type_id)
        .order_by(Vessel.code)
    )
    return [tuple(row) for row in session.execute(statement)]
