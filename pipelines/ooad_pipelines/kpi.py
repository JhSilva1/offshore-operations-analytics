"""Runs the KPI reference queries (analytics/sql/kpi/) on the database in .env and prints them.

Usage (from the pipelines folder):
    uv run python -m ooad_pipelines.kpi
    uv run python -m ooad_pipelines.kpi --start 2026-03-01 --end 2026-04-01 --vessel SIM-PSV-03

Read-only: it only runs the SELECT queries in the folder.
"""

import argparse
import re
import sys
from datetime import date
from pathlib import Path

import psycopg

from ooad_pipelines.settings import REPO_ROOT, DatabaseSettings

KPI_SQL = REPO_ROOT / "analytics" / "sql" / "kpi"
NAMED = re.compile(r"(?<!:):(\w+)")  # :name, but not the cast operator ::type
# Breakdowns: one row per item (equipment, day, mode, category, vessel, cost center)
MULTI_ROW = {
    "reliability_by_equipment",
    "fuel_by_day",
    "fuel_by_mode",
    "cost_by_category",
    "cost_by_vessel",
    "cost_by_cost_center",
    "missions_by_type",
    "hse_monthly",
    "hse_by_vessel",
}


def to_psycopg(text: str) -> str:
    """The files use :name parameters (SQLAlchemy style); psycopg uses %(name)s.
    Any literal % (comments say "(%)") is doubled first."""
    return NAMED.sub(r"%(\1)s", text.replace("%", "%%"))


def run_query(connection: psycopg.Connection, path: Path, params: dict) -> dict:
    cursor = connection.execute(to_psycopg(path.read_text(encoding="utf-8")), params)
    row = cursor.fetchone()
    return dict(zip([column.name for column in cursor.description], row, strict=True))


def run_rows(connection: psycopg.Connection, path: Path, params: dict) -> list[dict]:
    cursor = connection.execute(to_psycopg(path.read_text(encoding="utf-8")), params)
    names = [column.name for column in cursor.description]
    return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


def run_all(settings: DatabaseSettings, params: dict) -> dict[str, dict]:
    """One-row queries as they are; for per-item queries, the row count and the first row."""
    results = {}
    with psycopg.connect(**settings.connect_kwargs()) as connection:
        connection.read_only = True
        for path in sorted(KPI_SQL.glob("*.sql")):
            if path.stem in MULTI_ROW:
                rows = run_rows(connection, path, params)
                results[path.stem] = {"rows": len(rows), "first": rows[0] if rows else None}
            else:
                results[path.stem] = run_query(connection, path, params)
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--start", type=date.fromisoformat, default=date(2025, 12, 1))
    parser.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 1))
    parser.add_argument("--vessel", default=None, help="vessel code, e.g. SIM-PSV-03")
    parser.add_argument("--as-of", type=date.fromisoformat, default=None, help="default: --end")
    args = parser.parse_args(argv)
    params = {
        "period_start": args.start,
        "period_end": args.end,
        "vessel_code": args.vessel,
        "as_of": args.as_of or args.end,
    }
    try:
        results = run_all(DatabaseSettings(), params)
    except (OSError, ValueError, psycopg.Error) as error:
        print(f"KPI query failed: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    scope = args.vessel or "whole fleet"
    print(f"SIMULATED DATA - KPIs from {args.start} to {args.end} (end exclusive), {scope}")
    for name, values in results.items():
        shown = ", ".join(f"{key} = {value}" for key, value in values.items())
        print(f"  {name:<24} {shown}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
