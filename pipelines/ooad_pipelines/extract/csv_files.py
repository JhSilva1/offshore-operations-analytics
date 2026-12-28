"""Reads the generator's CSV files. Every value is read as text: the ETL decides types."""

import json
from pathlib import Path

import pandas as pd

TABLES = (
    "vessels",
    "equipment",
    "missions",
    "fuel_records",
    "equipment_readings",
    "maintenance_orders",
    "operational_costs",
    "cost_budgets",
    "hse_worked_hours",
    "hse_events",
)
SOURCE_ROW = "_source_row"  # row number in the file, from 1, header not counted


def read_table(folder: Path, table: str) -> pd.DataFrame:
    path = folder / f"{table}.csv"
    if not path.is_file():
        raise FileNotFoundError(f"Missing input file: {path}")
    frame = pd.read_csv(
        path,
        dtype=str,
        keep_default_na=False,  # an empty cell stays "" instead of becoming NaN
        encoding="utf-8",
    )
    frame.insert(0, SOURCE_ROW, range(1, len(frame) + 1))
    return frame


def read_all(folder: Path) -> dict[str, pd.DataFrame]:
    return {table: read_table(folder, table) for table in TABLES}


def read_seed(folder: Path) -> int | None:
    """The generator's seed from manifest.json, if the file is there."""
    path = folder / "manifest.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8")).get("config", {}).get("seed")
