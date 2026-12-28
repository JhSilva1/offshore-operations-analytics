"""Synthetic data generator: writes simulated CSV files for one fictitious fleet.

Usage (from the pipelines folder):
    uv run python -m ooad_pipelines.generate --seed 42

Same seed and settings give byte-identical files. All data is SIMULATED.
"""

import argparse
from dataclasses import asdict
from pathlib import Path

import numpy as np

from ooad_pipelines.generators import output, quality
from ooad_pipelines.generators.config import GeneratorConfig
from ooad_pipelines.generators.equipment_health import build_readings, simulate_equipment
from ooad_pipelines.generators.fuel_costs import build_budgets, build_costs, build_fuel, money
from ooad_pipelines.generators.hse import build_hse
from ooad_pipelines.generators.simulation import build_world

VERSION = "0.1.0"
# New streams go at the end: SeedSequence children depend only on their position, so the
# existing streams, and the files they produce, stay the same.
STREAMS = ("fleet", "missions", "equipment", "readings", "fuel", "costs", "quality", "hse")
DEFAULT_OUTPUT = Path(__file__).resolve().parents[2] / "data" / "raw"


def random_streams(seed: int) -> dict[str, np.random.Generator]:
    """One independent random stream per part, so changing one part leaves the rest alone."""
    children = np.random.SeedSequence(seed).spawn(len(STREAMS))
    return {
        name: np.random.default_rng(child) for name, child in zip(STREAMS, children, strict=True)
    }


def build_tables(config: GeneratorConfig) -> tuple[dict[str, list[dict]], dict]:
    """Simulate everything. Returns the clean tables (Python values) and the planted facts."""
    streams = random_streams(config.seed)
    world = build_world(config, streams)
    orders = simulate_equipment(world, streams["equipment"])
    readings = build_readings(world, streams["readings"])
    fuel = build_fuel(world, streams["fuel"])
    costs = build_costs(world, fuel, orders, streams["costs"])
    budgets = build_budgets(world, costs, streams["costs"])
    hse_hours, hse_events, hse_facts = build_hse(world, streams["hse"])

    tables = {
        "vessels": [
            {
                "code": v.code,
                "name": v.name,
                "vessel_type_code": v.vessel_type,
                "status": v.status,
                "deadweight_t": v.deadweight_t,
                "deck_area_m2": v.deck_area_m2,
                "fuel_capacity_m3": v.fuel_capacity_m3,
                "crew_capacity": v.crew_capacity,
                "build_year": v.build_year,
                "home_port": v.home_port,
                "is_active": v.laid_up_from is None,
            }
            for v in world.vessels
        ],
        "equipment": [
            {
                "code": e.code,
                "vessel_code": e.vessel_code,
                "equipment_type_code": e.equipment_type,
                "name": e.name,
                "manufacturer": e.manufacturer,
                "installed_on": e.installed_on,
                "operating_hours": round(e.initial_hours + sum(e.run_hours), 1),
                "criticality": e.criticality,
                "status": e.status,
                "last_maintenance_at": e.last_maintenance_at,
                "next_maintenance_due_at": e.next_maintenance_due_at,
            }
            for e in world.equipment
        ],
        "missions": [
            {
                "code": m.code,
                "vessel_code": m.vessel_code,
                "mission_type_code": m.mission_type,
                "status": m.status,
                "planned_start": world.day_start(m.start_day, 6),
                "planned_end": world.day_start(m.start_day + m.days, 6),
                "actual_start": m.actual_start,
                "actual_end": m.actual_end,
                "estimated_cost_usd": money(m.estimated_cost_usd),
                "actual_cost_usd": (
                    None if m.actual_cost_usd is None else money(m.actual_cost_usd)
                ),
                "origin": m.origin,
                "destination": m.destination,
            }
            for m in world.missions
        ],
        "fuel_records": fuel,
        "equipment_readings": readings,
        "maintenance_orders": [
            {
                "code": o.code,
                "equipment_code": o.equipment_code,
                "maintenance_type_code": o.maintenance_type,
                "priority": o.priority,
                "status": o.status,
                "title": o.title,
                "description": o.description,
                "failure_mode": o.failure_mode,
                "opened_at": o.opened_at,
                "due_date": o.due_date,
                "started_at": o.started_at,
                "completed_at": o.completed_at,
                "downtime_hours": o.downtime_hours,
                "labor_cost": money(o.labor_cost),
                "parts_cost": money(o.parts_cost),
            }
            for o in orders
        ],
        "operational_costs": costs,
        "cost_budgets": budgets,
        "hse_worked_hours": hse_hours,
        "hse_events": hse_events,
    }
    events = world.truth["health_events"]
    facts = {
        "dry_dock": world.truth["dry_dock"],
        "laid_up": world.truth["laid_up"],
        "fuel_deviation": world.truth["fuel_deviation"],
        "health_events": {
            "corrective": sum(e.kind == "CORRECTIVE" for e in events),
            "predictive": sum(e.kind == "PREDICTIVE" for e in events),
        },
        "hse": hse_facts,
    }
    return tables, facts


def generate(config: GeneratorConfig, output_dir: Path) -> dict:
    """Write the CSV files, injected_issues.csv (if enabled) and manifest.json."""
    tables, facts = build_tables(config)
    formatted = {name: output.format_rows(name, rows) for name, rows in tables.items()}
    issues: list[dict] = []
    if config.inject_quality_issues:
        issues = quality.inject(formatted, random_streams(config.seed)["quality"])

    output_dir.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, rows in formatted.items():
        path = output_dir / f"{name}.csv"
        output.write_csv(path, name, rows)
        files[path.name] = {"rows": len(rows), "sha256": output.sha256(path)}
    issues_path = output_dir / "injected_issues.csv"
    if config.inject_quality_issues:
        output.write_issues(issues_path, issues)
        files[issues_path.name] = {"rows": len(issues), "sha256": output.sha256(issues_path)}
    else:
        issues_path.unlink(missing_ok=True)

    counts: dict[str, int] = {}
    for issue in issues:
        key = f"{issue['table']}.{issue['issue']}"
        counts[key] = counts.get(key, 0) + 1
    manifest = {
        "disclaimer": output.DISCLAIMER,
        "generator_version": VERSION,
        "config": {
            **asdict(config),
            "end_exclusive": config.end,
            "as_of": config.as_of,
        },
        "files": files,
        "planted_facts": facts,
        "injected_issues": counts,
    }
    output.write_manifest(output_dir / "manifest.json", manifest)
    return manifest


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=42, help="random seed (default: 42)")
    parser.add_argument(
        "--output", type=Path, default=DEFAULT_OUTPUT, help="output folder (default: data/raw)"
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        help="do not plant data-quality problems (default: plant them for the ETL to find)",
    )
    args = parser.parse_args(argv)
    config = GeneratorConfig(seed=args.seed, inject_quality_issues=not args.clean)
    manifest = generate(config, args.output)
    print(f"SIMULATED data written to {args.output.resolve()}")
    for name, info in manifest["files"].items():
        print(f"  {name:<26} {info['rows']:>7} rows")
    print(f"  {'manifest.json':<26} seed={config.seed}, as_of={config.as_of.isoformat()}")


if __name__ == "__main__":
    main()
