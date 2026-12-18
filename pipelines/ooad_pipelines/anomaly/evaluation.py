"""Measures the detector against the generator's answer key (injected_anomaly).

Two views:

- per reading: precision (flags that were planted anomalies) and recall (planted anomalies
  that were flagged), plus false alarms per 1,000 normal readings;
- per episode: the planted anomalies of one equipment grouped into runs (readings less than
  `gap` apart). A run of two or more readings is a drift before a failure or an early warning;
  a run of one is a single spike. A drift episode counts as found when any of its readings is
  flagged, and the warning time is from that first flag to the last reading of the run.

The numbers describe SIMULATED data with planted problems. They say the method works on this
data set, not how it would do on a real fleet.
"""

from datetime import timedelta

import numpy as np
import pandas as pd

GAP = timedelta(days=3)


def _episodes(truth: pd.DataFrame, gap: timedelta) -> pd.DataFrame:
    """One row per run of planted anomalies: equipment, first and last reading, size."""
    planted = truth[truth["injected_anomaly"]].sort_values(["equipment_id", "recorded_at"])
    if planted.empty:
        return pd.DataFrame(columns=["equipment_id", "start", "end", "size"])
    times = pd.to_datetime(planted["recorded_at"], utc=True)
    new_run = (planted["equipment_id"] != planted["equipment_id"].shift()) | (times.diff() >= gap)
    run = new_run.cumsum()
    grouped = planted.assign(recorded_at=times, run=run.to_numpy()).groupby("run")
    return pd.DataFrame(
        {
            "equipment_id": grouped["equipment_id"].first(),
            "start": grouped["recorded_at"].min(),
            "end": grouped["recorded_at"].max(),
            "size": grouped.size(),
        }
    ).reset_index(drop=True)


def evaluate(flags: pd.DataFrame, truth: pd.DataFrame, gap: timedelta = GAP) -> dict:
    """flags: the output of detect(). truth: reading_id, equipment_id, recorded_at,
    injected_anomaly for every reading that was given to detect()."""
    truth = truth.assign(recorded_at=pd.to_datetime(truth["recorded_at"], utc=True))
    flagged = truth["reading_id"].isin(set(flags["reading_id"]))
    planted = truth["injected_anomaly"].astype(bool)
    true_pos = int((flagged & planted).sum())
    false_pos = int((flagged & ~planted).sum())
    false_neg = int((~flagged & planted).sum())
    normal = int((~planted).sum())

    episodes = _episodes(truth.assign(injected_anomaly=planted), gap)
    flag_times = truth.loc[flagged, ["equipment_id", "recorded_at"]]
    by_equipment = {
        key: group["recorded_at"].sort_values() for key, group in flag_times.groupby("equipment_id")
    }
    found, warning_days = [], []
    for episode in episodes.itertuples():
        times = by_equipment.get(episode.equipment_id)
        hits = (
            times[(times >= episode.start) & (times <= episode.end)]
            if times is not None
            else pd.Series(dtype="datetime64[ns, UTC]")
        )
        found.append(not hits.empty)
        if not hits.empty and episode.size > 1:
            warning_days.append((episode.end - hits.iloc[0]) / timedelta(days=1))
    episodes["found"] = found
    drifts = episodes[episodes["size"] > 1]
    singles = episodes[episodes["size"] == 1]

    def ratio(part: int, whole: int) -> float | None:
        return round(part / whole, 4) if whole else None

    return {
        "readings": {
            "total": int(len(truth)),
            "planted": int(planted.sum()),
            "flagged": int(flagged.sum()),
            "true_positives": true_pos,
            "false_positives": false_pos,
            "false_negatives": false_neg,
            "precision": ratio(true_pos, true_pos + false_pos),
            "recall": ratio(true_pos, true_pos + false_neg),
            "false_alarms_per_1000_normal": round(1000 * false_pos / normal, 2) if normal else None,
        },
        "drift_episodes": {
            "total": int(len(drifts)),
            "found": int(drifts["found"].sum()),
            "recall": ratio(int(drifts["found"].sum()), len(drifts)),
            "median_warning_days": round(float(np.median(warning_days)), 1)
            if warning_days
            else None,
        },
        "single_spikes": {
            "total": int(len(singles)),
            "found": int(singles["found"].sum()),
            "recall": ratio(int(singles["found"].sum()), len(singles)),
        },
        "flags_by_kind": {
            kind: int(count) for kind, count in flags["kind"].value_counts().sort_index().items()
        },
    }
