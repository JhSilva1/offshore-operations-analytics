"""The ETL's allowed values must match the database CHECK constraints in the backend models."""

import re
from pathlib import Path

import pytest

from ooad_pipelines.quality.specs import SPECS

MODELS = Path(__file__).resolve().parents[2] / "backend" / "app" / "modules"


def _check_values(module: str, column: str) -> frozenset[str]:
    text = (MODELS / module / "models.py").read_text(encoding="utf-8")
    text = re.sub(r'"\s*\n\s*"', "", text)  # join string literals split over two lines
    match = re.search(rf"{column} IN \(([^)]*)\)", text)
    assert match, (module, column)
    return frozenset(re.findall(r"'([^']*)'", match.group(1)))


@pytest.mark.parametrize(
    ("table", "column", "module"),
    [
        ("vessels", "status", "fleet"),
        ("equipment", "status", "equipment"),
        ("equipment", "criticality", "equipment"),
        ("missions", "status", "missions"),
        ("fuel_records", "operating_mode", "fuel"),
        ("fuel_records", "fuel_type", "fuel"),
        ("maintenance_orders", "status", "maintenance"),
        ("maintenance_orders", "priority", "maintenance"),
    ],
)
def test_allowed_values_match_the_database(table: str, column: str, module: str) -> None:
    spec = {c.name: c for c in SPECS[table].columns}[column]
    assert spec.allowed == _check_values(module, column)
