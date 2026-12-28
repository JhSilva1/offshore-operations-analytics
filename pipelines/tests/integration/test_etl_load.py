"""ETL into a real PostgreSQL: counts, idempotency, run log and failure handling."""

import shutil
from pathlib import Path

import psycopg
import pytest

from ooad_pipelines.etl import run_etl
from ooad_pipelines.settings import DatabaseSettings

pytestmark = pytest.mark.integration


def _query(settings: DatabaseSettings, statement: str, params: tuple = ()) -> list[tuple]:
    with psycopg.connect(**settings.connect_kwargs()) as connection:
        return connection.execute(statement, params).fetchall()


def _table_counts(settings: DatabaseSettings) -> dict[str, int]:
    tables = (
        "vessels", "equipment", "missions", "fuel_records", "equipment_readings",
        "maintenance_orders", "operational_costs", "cost_budgets", "hse_worked_hours",
        "hse_events",
    )  # fmt: skip
    return {t: _query(settings, f"SELECT count(*) FROM {t}")[0][0] for t in tables}  # noqa: S608


@pytest.fixture(scope="module")
def first_run(loaded):
    return loaded


def test_first_run_loads_every_accepted_row(first_run, etl_settings) -> None:
    counts = _table_counts(etl_settings)
    for table, result in first_run.results.items():
        assert counts[table] == len(result.clean), table
        load = first_run.report["tables"][table]["load"]
        assert load["inserted"] == len(result.clean), table
    assert counts["fuel_records"] == 9464 - 40 - 14
    assert counts["equipment_readings"] == 67426 - 150 - 92
    assert (counts["hse_worked_hours"], counts["hse_events"]) == (288, 1065)  # no planted issues


def test_second_run_changes_nothing(first_run, etl_settings, generated_dir, tmp_path) -> None:
    before = _table_counts(etl_settings)
    second = run_etl(generated_dir, tmp_path, settings=etl_settings)
    assert _table_counts(etl_settings) == before
    for table, info in second.report["tables"].items():
        load = info["load"]
        if table == "operational_costs":  # generated ledger lines are replaced
            assert load["replaced"] == load["inserted"] == before[table]
        else:
            assert (load["inserted"], load["updated"]) == (0, 0), table
            assert load["unchanged"] == before[table], table


def test_runs_are_logged(first_run, etl_settings) -> None:
    rows = _query(
        etl_settings,
        "SELECT status, seed, rows_read, rows_loaded, rows_rejected, finished_at IS NOT NULL "
        "FROM etl_runs WHERE id = %s",
        (first_run.run_id,),
    )
    read, loaded, rejected = 91424 + 288 + 1065, 91105 + 288 + 1065, 129  # + HSE (step 7.6)
    assert rows == [("succeeded", 42, read, loaded, rejected, True)]


def test_loaded_fuel_matches_the_cost_ledger_except_reported_gaps(first_run, etl_settings):
    ((fuel_total, ledger_total, without_line),) = _query(
        etl_settings,
        """
        SELECT
          (SELECT sum(fuel_cost_usd) FROM fuel_records),
          (SELECT sum(oc.amount) FROM operational_costs oc
             JOIN cost_categories c ON c.id = oc.cost_category_id WHERE c.code = 'FUEL'),
          (SELECT count(*) FROM fuel_records f
             WHERE NOT EXISTS (SELECT 1 FROM operational_costs oc WHERE oc.fuel_record_id = f.id))
        """,
    )
    assert without_line == first_run.report["reconciliation"]["fuel_records_without_cost_line"]
    gap = _query(
        etl_settings,
        "SELECT coalesce(sum(f.fuel_cost_usd), 0) FROM fuel_records f WHERE NOT EXISTS "
        "(SELECT 1 FROM operational_costs oc WHERE oc.fuel_record_id = f.id)",
    )[0][0]
    assert fuel_total - gap == ledger_total


def test_failed_run_is_logged_and_writes_nothing(
    first_run, etl_settings, generated_dir: Path, tmp_path: Path
) -> None:
    broken = tmp_path / "raw"
    shutil.copytree(generated_dir, broken)
    (broken / "cost_budgets.csv").unlink()
    before = _table_counts(etl_settings)
    with pytest.raises(FileNotFoundError):
        run_etl(broken, tmp_path / "processed", settings=etl_settings)
    assert _table_counts(etl_settings) == before
    status, error = _query(
        etl_settings, "SELECT status, error_message FROM etl_runs ORDER BY id DESC LIMIT 1"
    )[0]
    assert status == "failed"
    assert "cost_budgets.csv" in error


def test_manual_cost_lines_are_never_touched(first_run, etl_settings, generated_dir, tmp_path):
    with psycopg.connect(**etl_settings.connect_kwargs()) as connection:
        connection.execute(
            "INSERT INTO operational_costs (cost_category_id, cost_center, incurred_on, amount, "
            "description, source) SELECT id, 'CC-TEST', '2026-06-01', 123.45, 'typed by hand', "
            "'manual' FROM cost_categories WHERE code = 'SERVICES'"
        )
    try:
        run_etl(generated_dir, tmp_path, settings=etl_settings)
        rows = _query(etl_settings, "SELECT amount FROM operational_costs WHERE source = 'manual'")
        assert [float(r[0]) for r in rows] == [123.45]
    finally:  # leave the ledger as the ETL loaded it, for the KPI tests
        with psycopg.connect(**etl_settings.connect_kwargs()) as connection:
            connection.execute("DELETE FROM operational_costs WHERE source = 'manual'")
