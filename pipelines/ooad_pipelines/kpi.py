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


def to_psycopg(text: str) -> str:
    """The files use :name parameters (SQLAlchemy style); psycopg uses %(name)s.
    Any literal % (comments say "(%)") is doubled first."""
    return NAMED.sub(r"%(\1)s", text.replace("%", "%%"))


def run_query(connection: psycopg.Connection, path: Path, params: dict) -> dict:
    cursor = connection.execute(to_psycopg(path.read_text(encoding="utf-8")), params)
    row = cursor.fetchone()
    return dict(zip([column.name for column in cursor.description], row, strict=True))


def run_all(settings: DatabaseSettings, params: dict) -> dict[str, dict]:
    with psycopg.connect(**settings.connect_kwargs()) as connection:
        connection.read_only = True
        return {
            path.stem: run_query(connection, path, params) for path in sorted(KPI_SQL.glob("*.sql"))
        }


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
