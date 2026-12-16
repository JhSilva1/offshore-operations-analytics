"""ETL: reads the generator's CSV files, cleans them and loads them into PostgreSQL.

Usage (from the pipelines folder, with the database running):
    uv run python -m ooad_pipelines.etl                 # data/raw -> database
    uv run python -m ooad_pipelines.etl --dry-run       # checks and report only

Running it again with the same files changes nothing in the database (idempotent).
"""

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import psycopg

from ooad_pipelines.extract.csv_files import read_all, read_seed
from ooad_pipelines.load.postgres import finish_run, load_tables, start_run
from ooad_pipelines.quality.report import build_report, write_report
from ooad_pipelines.settings import REPO_ROOT, DatabaseSettings
from ooad_pipelines.transform.clean import TableResult, clean_all

DEFAULT_INPUT = REPO_ROOT / "data" / "raw"
DEFAULT_REPORT = REPO_ROOT / "data" / "processed"


@dataclass
class EtlOutcome:
    run_id: int | None
    report: dict
    report_path: Path
    results: dict[str, TableResult]


def _display(path: Path) -> str:
    """Path relative to the repository when possible: no user names in the database."""
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.name


def _totals(results: dict[str, TableResult]) -> tuple[int, int, int]:
    read = sum(r.rows_read for r in results.values())
    loaded = sum(len(r.clean) for r in results.values())
    rejected = sum(len(r.rejected) for r in results.values())
    return read, loaded, rejected


def run_etl(
    input_dir: Path,
    report_dir: Path,
    settings: DatabaseSettings | None = None,
    dry_run: bool = False,
) -> EtlOutcome:
    source = _display(input_dir)
    seed = read_seed(input_dir)
    if dry_run:
        results = clean_all(read_all(input_dir))
        report = build_report(results, source, seed, load_counts=None, run_id=None)
        return EtlOutcome(None, report, write_report(report, results, report_dir), results)

    settings = settings or DatabaseSettings()
    with psycopg.connect(**settings.connect_kwargs(), autocommit=True) as connection:
        run_id = start_run(connection, source, seed)
        try:
            results = clean_all(read_all(input_dir))
            counts = load_tables(connection, results)
            report = build_report(results, source, seed, load_counts=counts, run_id=run_id)
            report_path = write_report(report, results, report_dir)
        except Exception as error:
            message = f"{type(error).__name__}: {error}"[:2000]
            finish_run(connection, run_id, "failed", error=message)
            raise
        finish_run(connection, run_id, "succeeded", _totals(results), _display(report_path))
    return EtlOutcome(run_id, report, report_path, results)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="default: data/raw")
    parser.add_argument(
        "--report", type=Path, default=DEFAULT_REPORT, help="default: data/processed"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="check the files and write the report only"
    )
    args = parser.parse_args(argv)
    try:
        outcome = run_etl(args.input, args.report, dry_run=args.dry_run)
    except (OSError, ValueError, psycopg.Error) as error:
        print(f"ETL failed: {type(error).__name__}: {error}", file=sys.stderr)
        return 1

    totals = outcome.report["totals"]
    label = "dry run, nothing written" if args.dry_run else f"etl_runs id {outcome.run_id}"
    print(f"ETL finished ({label}). Source: {outcome.report['source']}")
    print(
        f"  read {totals['rows_read']:,} | accepted {totals['rows_accepted']:,} | "
        f"rejected {totals['rows_rejected']:,} | duplicates removed "
        f"{totals['duplicates_removed']:,} | corrected {totals['values_corrected']:,} | "
        f"imputed {totals['values_imputed']:,}"
    )
    for table, info in outcome.report["tables"].items():
        load = info["load"] or {}
        details = ", ".join(f"{key} {value:,}" for key, value in load.items())
        print(f"  {table:<20} {info['rows_accepted']:>7,} accepted  {details}")
    print(f"Report: {outcome.report_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
