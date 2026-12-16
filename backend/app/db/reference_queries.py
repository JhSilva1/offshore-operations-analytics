"""Runs the KPI reference queries in analytics/sql/kpi (docs/kpi-catalog.md).

Shared by every module that shows a KPI, so each formula exists once. In the Docker image the
files are copied to /analytics/sql/kpi, which is REPO_ROOT/analytics/sql/kpi there too.
"""

from functools import lru_cache
from typing import Any

from sqlalchemy import TextClause, text
from sqlalchemy.orm import Session

from app.core.config import REPO_ROOT

KPI_SQL_DIR = REPO_ROOT / "analytics" / "sql" / "kpi"


@lru_cache
def _query(name: str) -> TextClause:
    """Read one query once per process. Names come from the code, never from user input."""
    return text((KPI_SQL_DIR / f"{name}.sql").read_text(encoding="utf-8"))


def run_kpi(session: Session, name: str, **params: Any) -> dict[str, Any]:
    """A query that returns one row."""
    return dict(session.execute(_query(name), params).mappings().one())


def run_kpi_rows(session: Session, name: str, **params: Any) -> list[dict[str, Any]]:
    """A query that returns one row per item (e.g. reliability_by_equipment)."""
    return [dict(row) for row in session.execute(_query(name), params).mappings()]
