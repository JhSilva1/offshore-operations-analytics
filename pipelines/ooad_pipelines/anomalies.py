"""Runs the statistical anomaly detection on the readings in the database and stores the flags.

Usage (from the pipelines folder, after the ETL):
    uv run python -m ooad_pipelines.anomalies              # detect, store, write the report
    uv run python -m ooad_pipelines.anomalies --dry-run    # detect and report, store nothing

Every run replaces all rows of equipment_anomalies in one transaction, so running it twice
gives the same table. Run it again after the ETL loads new readings.

The detector reads the readings without the answer key (injected_anomaly). The key is read
in a second query, only to measure the result (anomaly/evaluation.py). The report goes to
data/processed/anomaly_report.md and .json (ignored by git).
"""

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import psycopg

from ooad_pipelines.anomaly.detector import DETECTOR_VERSION, DetectorParams, detect
from ooad_pipelines.anomaly.evaluation import evaluate
from ooad_pipelines.settings import REPO_ROOT, DatabaseSettings

DEFAULT_REPORT = REPO_ROOT / "data" / "processed"
DISCLAIMER = "SIMULATED DATA for a portfolio project. Not real data from any company."

READINGS_SQL = """
SELECT id AS reading_id, equipment_id, recorded_at, temperature_c, pressure_bar, vibration_mm_s
FROM equipment_readings
ORDER BY equipment_id, recorded_at
"""
ANSWER_KEY_SQL = """
SELECT id AS reading_id, equipment_id, recorded_at, injected_anomaly
FROM equipment_readings
"""
INSERT_SQL = """
INSERT INTO equipment_anomalies
    (reading_id, equipment_id, recorded_at, kind, sensor, value, baseline, score,
     detector_version)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
"""


@dataclass
class AnomalyOutcome:
    flags: pd.DataFrame
    metrics: dict
    stored: int | None  # None on a dry run
    report_path: Path


def _frame(connection: psycopg.Connection, query: str) -> pd.DataFrame:
    cursor = connection.execute(query)
    names = [column.name for column in cursor.description]
    return pd.DataFrame(cursor.fetchall(), columns=names)


def _store(connection: psycopg.Connection, flags: pd.DataFrame) -> int:
    rows = [
        (
            int(row.reading_id),
            int(row.equipment_id),
            row.recorded_at.to_pydatetime(),
            row.kind,
            row.sensor,
            float(row.value),
            float(row.baseline),
            float(row.score),
            DETECTOR_VERSION,
        )
        for row in flags.itertuples(index=False)
    ]
    with connection.transaction():
        connection.execute("DELETE FROM equipment_anomalies")
        with connection.cursor() as cursor:
            cursor.executemany(INSERT_SQL, rows)
    return len(rows)


def write_report(metrics: dict, params: DetectorParams, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    payload = {
        "disclaimer": DISCLAIMER,
        "detector_version": DETECTOR_VERSION,
        "parameters": asdict(params),
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "metrics": metrics,
    }
    (folder / "anomaly_report.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    readings, drifts, spikes = (
        metrics["readings"],
        metrics["drift_episodes"],
        metrics["single_spikes"],
    )
    lines = [
        "# Anomaly detection report",
        "",
        f"> {DISCLAIMER}",
        "",
        f"Detector `{DETECTOR_VERSION}`, generated {payload['generated_at']}.",
        "Measured against the generator's answer key (`injected_anomaly`).",
        "",
        "| Measure | Value |",
        "| --- | --- |",
        f"| Readings checked | {readings['total']:,} |",
        f"| Planted anomalies (readings) | {readings['planted']:,} |",
        f"| Readings flagged | {readings['flagged']:,} |",
        f"| Precision (flags that were planted) | {readings['precision']} |",
        f"| Recall (planted readings flagged) | {readings['recall']} |",
        f"| False alarms per 1,000 normal readings | {readings['false_alarms_per_1000_normal']} |",
        f"| Drift episodes found | {drifts['found']} of {drifts['total']} ({drifts['recall']}) |",
        f"| Median warning before the last drift reading (days) | "
        f"{drifts['median_warning_days']} |",
        f"| Single spikes found | {spikes['found']} of {spikes['total']} ({spikes['recall']}) |",
        "",
        "Parameters: "
        + ", ".join(f"`{key}` = {value}" for key, value in asdict(params).items())
        + ".",
        "",
    ]
    path = folder / "anomaly_report.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def run_anomalies(
    report_dir: Path,
    *,
    dry_run: bool = False,
    settings: DatabaseSettings | None = None,
    params: DetectorParams | None = None,
) -> AnomalyOutcome:
    settings = settings or DatabaseSettings()
    params = params or DetectorParams()
    with psycopg.connect(**settings.connect_kwargs()) as connection:
        readings = _frame(connection, READINGS_SQL)
        flags = detect(readings, params)
        stored = None if dry_run else _store(connection, flags)
        answer_key = _frame(connection, ANSWER_KEY_SQL)
    metrics = evaluate(flags, answer_key)
    return AnomalyOutcome(flags, metrics, stored, write_report(metrics, params, report_dir))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--report", type=Path, default=DEFAULT_REPORT, help="default: data/processed"
    )
    parser.add_argument("--dry-run", action="store_true", help="detect and report, store nothing")
    args = parser.parse_args(argv)
    try:
        outcome = run_anomalies(args.report, dry_run=args.dry_run)
    except (OSError, ValueError, psycopg.Error) as error:
        print(f"Anomaly detection failed: {type(error).__name__}: {error}", file=sys.stderr)
        return 1

    readings = outcome.metrics["readings"]
    drifts = outcome.metrics["drift_episodes"]
    spikes = outcome.metrics["single_spikes"]
    label = "dry run, nothing stored" if outcome.stored is None else f"{outcome.stored:,} stored"
    print(f"Anomaly detection finished ({DETECTOR_VERSION}, {label}).")
    print(
        f"  readings {readings['total']:,} | flagged {readings['flagged']:,} | "
        f"precision {readings['precision']} | recall {readings['recall']}"
    )
    print(
        f"  drift episodes found {drifts['found']} of {drifts['total']} | median warning "
        f"{drifts['median_warning_days']} days | single spikes found {spikes['found']} "
        f"of {spikes['total']}"
    )
    print(f"Report: {outcome.report_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
