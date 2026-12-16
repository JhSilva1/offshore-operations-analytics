"""The generator's codes must match the reference data that migration 0003 loads."""

import ast
from pathlib import Path

from ooad_pipelines.generators import catalog

MIGRATION = (
    Path(__file__).resolve().parents[2]
    / "backend"
    / "migrations"
    / "versions"
    / "0003_reference_data.py"
)


def _migration_lists() -> dict[str, list[tuple]]:
    tree = ast.parse(MIGRATION.read_text(encoding="utf-8"))
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name.isupper() and not name.startswith("_"):
                try:
                    found[name] = ast.literal_eval(node.value)
                except ValueError:
                    continue  # built from other names (ROLE_PERMISSIONS); not needed here
    return found


def test_codes_match_migration_0003() -> None:
    lists = _migration_lists()
    assert catalog.VESSEL_TYPES == tuple(row[0] for row in lists["VESSEL_TYPES"])
    assert catalog.EQUIPMENT_TYPES == tuple(row[0] for row in lists["EQUIPMENT_TYPES"])
    assert catalog.MAINTENANCE_TYPES == tuple(row[0] for row in lists["MAINTENANCE_TYPES"])
    assert catalog.COST_CATEGORIES == tuple(row[0] for row in lists["COST_CATEGORIES"])
    assert catalog.MISSION_TYPES == tuple(row[0] for row in lists["MISSION_TYPES"])


def test_equipment_ranges_match_migration_0003() -> None:
    lists = _migration_lists()
    for code, _name, *ranges in lists["EQUIPMENT_TYPES"]:
        assert tuple(ranges) == catalog.EQUIPMENT_RANGES[code], code
