"""Statistical anomaly detection (ooad_pipelines/anomaly): rules on small series, then the
whole seed-42 data set measured against the generator's answer key."""

from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from ooad_pipelines.anomaly.detector import OUTPUT_COLUMNS, DetectorParams, detect
from ooad_pipelines.anomaly.evaluation import evaluate

START = datetime(2026, 1, 1, tzinfo=UTC)


def series(count: int, seed: int = 7) -> pd.DataFrame:
    """One equipment, two readings a day, normal noise around fixed levels."""
    rng = np.random.default_rng(seed)
    return pd.DataFrame(
        {
            "reading_id": np.arange(1, count + 1),
            "equipment_id": 1,
            "recorded_at": [START + timedelta(hours=12 * i) for i in range(count)],
            "temperature_c": rng.normal(75, 2, count).round(2),
            "pressure_bar": rng.normal(5, 0.3, count).round(2),
            "vibration_mm_s": rng.normal(2.5, 0.2, count).round(2),
        }
    )


@pytest.fixture(scope="module")
def seed42(tables) -> tuple[pd.DataFrame, pd.DataFrame]:
    readings = pd.DataFrame(tables["equipment_readings"])
    readings["reading_id"] = np.arange(1, len(readings) + 1)
    readings["equipment_id"] = readings["equipment_code"]
    answer_key = readings[["reading_id", "equipment_id", "recorded_at", "injected_anomaly"]]
    sensors = readings.drop(columns=["injected_anomaly", "equipment_code", "operating_hours"])
    return detect(sensors), answer_key


@pytest.fixture(scope="module")
def metrics(seed42) -> dict:
    flags, answer_key = seed42
    return evaluate(flags, answer_key)


# ---------------------------------------------------------------- rules


def test_detector_refuses_the_answer_key():
    readings = series(50).assign(injected_anomaly=False)
    with pytest.raises(ValueError, match="answer key"):
        detect(readings)


def test_missing_columns_are_reported():
    with pytest.raises(ValueError, match="vibration_mm_s"):
        detect(series(50).drop(columns=["vibration_mm_s"]))


def test_normal_noise_raises_nothing():
    assert detect(series(400)).empty


def test_one_bad_sample_is_a_spike_on_its_sensor():
    readings = series(200)
    readings.loc[150, "vibration_mm_s"] = 9.0

    flags = detect(readings)

    assert list(flags.columns) == OUTPUT_COLUMNS
    assert flags["reading_id"].tolist() == [151]
    spike = flags.iloc[0]
    assert (spike.kind, spike.sensor, spike.value) == ("spike", "vibration", 9.0)
    assert 2.3 < spike.baseline < 2.7
    assert spike.score > 5


def test_slow_wear_is_a_drift_found_before_it_peaks():
    readings = series(200)
    ramp = np.linspace(0, 1, 20)  # 10 days of wear, like the generator's drift windows
    rows = slice(170, 189)
    readings.loc[rows, "temperature_c"] += 15 * ramp
    readings.loc[rows, "pressure_bar"] -= 1.5 * ramp
    readings.loc[rows, "vibration_mm_s"] += 3 * ramp

    flags = detect(readings)

    drift = flags[flags["kind"] == "drift"]
    assert not drift.empty
    assert drift["reading_id"].min() <= 185  # before the last 5 readings of the ramp
    assert set(drift["reading_id"]) <= set(range(171, 201))  # nothing before the wear
    assert set(drift["sensor"]) <= {"temperature", "pressure", "vibration"}


def test_no_reading_is_scored_without_enough_history():
    readings = series(200)
    readings.loc[5, "temperature_c"] = 150.0  # far off, but only 5 readings before it

    flags = detect(readings)

    assert 6 not in set(flags["reading_id"])


def test_each_equipment_has_its_own_baseline():
    hot = series(200, seed=1)
    cold = series(200, seed=2).assign(equipment_id=2, reading_id=lambda f: f["reading_id"] + 1000)
    cold["temperature_c"] -= 30  # another machine running cooler is not an anomaly

    assert detect(pd.concat([hot, cold], ignore_index=True)).empty


def test_parameters_change_the_result():
    readings = series(200)
    readings.loc[150, "temperature_c"] = 85.0  # about 5 spreads away

    strict = detect(readings, DetectorParams(spike_z=8.0))
    loose = detect(readings, DetectorParams(spike_z=3.0))

    assert 151 not in set(strict["reading_id"])
    assert 151 in set(loose["reading_id"])


# ---------------------------------------------------------------- seed 42 against the key


def test_detection_is_deterministic(tables, seed42):
    flags, _ = seed42
    readings = pd.DataFrame(tables["equipment_readings"])
    readings["reading_id"] = np.arange(1, len(readings) + 1)
    readings["equipment_id"] = readings["equipment_code"]
    again = detect(readings.drop(columns=["injected_anomaly", "equipment_code", "operating_hours"]))
    pd.testing.assert_frame_equal(flags, again)


def test_almost_every_drift_before_a_failure_is_found(metrics):
    drifts = metrics["drift_episodes"]
    assert drifts["total"] >= 70  # 45 failures and 25 early warnings, some split by gaps
    assert drifts["recall"] >= 0.95
    assert drifts["median_warning_days"] >= 3  # days of warning before the event


def test_single_spikes_are_found(metrics):
    assert metrics["single_spikes"]["recall"] >= 0.85


def test_flags_are_mostly_right_and_false_alarms_are_rare(metrics):
    readings = metrics["readings"]
    assert readings["precision"] >= 0.85
    assert readings["recall"] >= 0.7
    assert readings["false_alarms_per_1000_normal"] <= 3


def test_evaluation_counts_add_up(metrics):
    readings = metrics["readings"]
    assert readings["true_positives"] + readings["false_positives"] == readings["flagged"]
    assert readings["true_positives"] + readings["false_negatives"] == readings["planted"]
    assert sum(metrics["flags_by_kind"].values()) == readings["flagged"]
