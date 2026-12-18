"""Statistical anomaly detection on equipment sensor readings. No machine learning, no LLM.

Each reading is compared with the recent history of the same equipment:

- baseline: the rolling median of the previous `window` readings, ending `lag` readings
  before the current one, so a slow drift does not pull its own baseline up as it grows;
- spread: the rolling interquartile range of the same readings, divided by 1.349, which is
  the standard deviation when the data is normal but is not moved by a few extreme values;
- z: (value - baseline) / spread, per sensor.

Two rules use the z values:

- spike: one sensor is more than `spike_z` spreads away from its baseline;
- drift: the health index (mean of +z temperature, -z pressure, +z vibration: the directions
  of wear in docs/simulation-assumptions.md, each z capped at `drift_clip` so one bad sample
  cannot carry the average) smoothed with an exponential moving average passes
  `drift_threshold`. A drift wins over a spike on the same reading.

A reading is only scored after `min_history` earlier readings of its equipment.

The column injected_anomaly is the generator's answer key. The detector never reads it:
`detect` refuses a frame that has it, and evaluation.py compares the result afterwards.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

DETECTOR_VERSION = "robust-z-1"

# column, sensor name, sign of wear (pressure falls when a machine wears)
SENSORS = (
    ("temperature_c", "temperature", 1.0),
    ("pressure_bar", "pressure", -1.0),
    ("vibration_mm_s", "vibration", 1.0),
)
INPUT_COLUMNS = ["reading_id", "equipment_id", "recorded_at", *[s[0] for s in SENSORS]]
OUTPUT_COLUMNS = [
    "reading_id",
    "equipment_id",
    "recorded_at",
    "kind",
    "sensor",
    "value",
    "baseline",
    "score",
]
IQR_TO_SIGMA = 1.349
ANSWER_KEY = "injected_anomaly"


@dataclass(frozen=True)
class DetectorParams:
    window: int = 60  # readings in the baseline (about a month at 2 readings a day)
    lag: int = 10  # readings skipped between the baseline and the reading scored
    min_history: int = 20  # readings needed before a reading is scored
    spike_z: float = 5.0
    drift_span: int = 6  # readings in the moving average of the health index
    drift_threshold: float = 1.5
    drift_clip: float = 4.0  # cap on each z in the health index


def _score_one(group: pd.DataFrame, params: DetectorParams) -> pd.DataFrame:
    """z per sensor and the smoothed health index for the readings of one equipment."""
    scored = pd.DataFrame(index=group.index)
    wear = []
    for column, sensor, sign in SENSORS:
        values = group[column].astype(float)
        history = values.shift(params.lag).rolling(params.window, min_periods=params.min_history)
        baseline = history.median()
        spread = (history.quantile(0.75) - history.quantile(0.25)) / IQR_TO_SIGMA
        # Floor: a flat history would give a zero spread and an infinite z.
        floor = np.maximum(0.01 * baseline.abs(), 0.01)
        z = (values - baseline) / np.maximum(spread, floor)
        scored[f"z_{sensor}"] = z
        scored[f"baseline_{sensor}"] = baseline
        scored[f"value_{sensor}"] = values
        wear.append((sign * z).clip(-params.drift_clip, params.drift_clip))
    index = pd.concat(wear, axis=1).mean(axis=1, skipna=False)
    scored["health"] = index.ewm(span=params.drift_span, ignore_na=True).mean()
    scored.loc[index.isna(), "health"] = np.nan
    return scored


def detect(readings: pd.DataFrame, params: DetectorParams | None = None) -> pd.DataFrame:
    """Flagged readings, one row each, with the sensor that moved most.

    readings: reading_id, equipment_id, recorded_at and the three sensor columns.
    """
    if ANSWER_KEY in readings.columns:
        raise ValueError(f"{ANSWER_KEY} is the answer key; drop it before detection")
    missing = [column for column in INPUT_COLUMNS if column not in readings.columns]
    if missing:
        raise ValueError(f"missing columns: {', '.join(missing)}")
    params = params or DetectorParams()
    if readings.empty:
        return pd.DataFrame(columns=OUTPUT_COLUMNS)

    ordered = readings.sort_values(["equipment_id", "recorded_at"], kind="stable")
    scored = pd.concat(
        [_score_one(group, params) for _, group in ordered.groupby("equipment_id", sort=False)]
    )
    scored = ordered[["reading_id", "equipment_id", "recorded_at"]].join(scored)

    sensors = [sensor for _, sensor, _ in SENSORS]
    z = scored[[f"z_{sensor}" for sensor in sensors]].to_numpy()
    signs = np.array([sign for _, _, sign in SENSORS])
    drift = (scored["health"] > params.drift_threshold).to_numpy()
    abs_z = np.abs(np.nan_to_num(z, nan=0.0))
    spike = (abs_z.max(axis=1) > params.spike_z) & ~drift
    flagged = drift | spike
    if not flagged.any():
        return pd.DataFrame(columns=OUTPUT_COLUMNS)

    # The sensor reported: the largest move in the direction of wear for a drift,
    # the largest move either way for a spike.
    wear = np.nan_to_num(z * signs, nan=-np.inf)
    pick = np.where(drift, wear.argmax(axis=1), abs_z.argmax(axis=1))
    rows = np.flatnonzero(flagged)
    chosen = pick[rows]
    result = pd.DataFrame(
        {
            "reading_id": scored["reading_id"].to_numpy()[rows],
            "equipment_id": scored["equipment_id"].to_numpy()[rows],
            "recorded_at": scored["recorded_at"].to_numpy()[rows],
            "kind": np.where(drift[rows], "drift", "spike"),
            "sensor": np.array(sensors)[chosen],
        }
    )
    values = scored[[f"value_{s}" for s in sensors]].to_numpy()[rows, chosen]
    baselines = scored[[f"baseline_{s}" for s in sensors]].to_numpy()[rows, chosen]
    scores = np.where(drift[rows], scored["health"].to_numpy()[rows], abs_z[rows, chosen])
    result["value"] = np.round(values, 2)
    result["baseline"] = np.round(baselines, 2)
    result["score"] = np.round(scores, 2)
    result["recorded_at"] = pd.to_datetime(result["recorded_at"], utc=True)
    return result.sort_values(["recorded_at", "equipment_id"], kind="stable").reset_index(
        drop=True
    )[OUTPUT_COLUMNS]
