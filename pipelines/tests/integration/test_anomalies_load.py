"""The anomaly command on the loaded test database: stores the flags, replaces them on each
run, keeps the answer key out of the table, and the API role can read them."""

import psycopg
import pytest

from ooad_pipelines.anomalies import run_anomalies
from ooad_pipelines.anomaly.detector import DETECTOR_VERSION

pytestmark = pytest.mark.integration


def _count(settings) -> int:
    with psycopg.connect(**settings.connect_kwargs()) as connection:
        return connection.execute("SELECT count(*) FROM equipment_anomalies").fetchone()[0]


@pytest.fixture(scope="module")
def first_run(loaded, etl_settings, tmp_path_factory):
    return run_anomalies(tmp_path_factory.mktemp("anomalies"), settings=etl_settings)


def test_flags_are_stored_with_the_detector_version(first_run, etl_settings):
    assert first_run.stored == len(first_run.flags) > 0
    with psycopg.connect(**etl_settings.connect_kwargs()) as connection:
        versions = connection.execute(
            "SELECT DISTINCT detector_version FROM equipment_anomalies"
        ).fetchall()
    assert versions == [(DETECTOR_VERSION,)]
    assert _count(etl_settings) == first_run.stored


def test_a_second_run_replaces_the_rows(first_run, etl_settings, tmp_path):
    again = run_anomalies(tmp_path, settings=etl_settings)

    assert again.stored == first_run.stored
    assert _count(etl_settings) == first_run.stored


def test_a_dry_run_stores_nothing(first_run, etl_settings, tmp_path):
    outcome = run_anomalies(tmp_path, dry_run=True, settings=etl_settings)

    assert outcome.stored is None
    assert _count(etl_settings) == first_run.stored
    assert (tmp_path / "anomaly_report.md").exists()
    assert (tmp_path / "anomaly_report.json").exists()


def test_the_answer_key_is_not_in_the_table(etl_settings):
    with psycopg.connect(**etl_settings.connect_kwargs()) as connection:
        columns = {
            row[0]
            for row in connection.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'equipment_anomalies'"
            )
        }
    assert "injected_anomaly" not in columns


def test_every_flag_points_at_its_reading(first_run, etl_settings):
    with psycopg.connect(**etl_settings.connect_kwargs()) as connection:
        mismatched = connection.execute(
            """SELECT count(*) FROM equipment_anomalies a
               JOIN equipment_readings r ON r.id = a.reading_id
               WHERE r.equipment_id <> a.equipment_id OR r.recorded_at <> a.recorded_at"""
        ).fetchone()[0]
    assert mismatched == 0


def test_the_loaded_data_is_detected_as_well_as_the_generated_data(first_run):
    metrics = first_run.metrics
    assert metrics["drift_episodes"]["recall"] >= 0.95
    assert metrics["readings"]["precision"] >= 0.85


def test_the_api_role_can_read_but_not_write(first_run, etl_settings):
    with psycopg.connect(**etl_settings.connect_kwargs()) as connection:
        connection.execute("SET ROLE ooad_api")
        assert connection.execute("SELECT count(*) FROM equipment_anomalies").fetchone()[0] > 0
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute("DELETE FROM equipment_anomalies")
