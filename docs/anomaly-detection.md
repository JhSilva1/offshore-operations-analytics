# Anomaly detection

> SIMULATED DATA. The numbers below describe a data set with planted problems, not a real fleet.

Phase 6, step 6.1 (ADR-0012, decision D16). Statistics only: no machine learning, no LLM.

## How it works

For each piece of equipment, each reading is compared with that equipment's recent history:

| Step | What it does |
| --- | --- |
| Baseline | Rolling median of the previous 60 readings (about a month), ending 10 readings before the one scored, so a slow drift does not pull its own baseline up |
| Spread | Rolling interquartile range of the same readings / 1.349: a standard deviation that a few extreme values do not move |
| z | (value - baseline) / spread, per sensor |
| Spike | One sensor more than 5 spreads from its baseline |
| Drift | Health index = mean of +z temperature, -z pressure, +z vibration (the directions of wear), each capped at 4, smoothed with an exponential moving average over 6 readings; a drift when it passes 1.5 |

A reading is scored only after 20 earlier readings of its equipment. A drift wins over a spike
on the same reading. Each flag stores the sensor that moved most, its value, its baseline and
the score. A flag is a warning to look at the equipment, not a diagnosis.

Code: `pipelines/ooad_pipelines/anomaly/detector.py`. Parameters: `DetectorParams`.

## Run it

From `pipelines/`, after the ETL:

```powershell
uv run python -m ooad_pipelines.anomalies            # detect, store in equipment_anomalies, report
uv run python -m ooad_pipelines.anomalies --dry-run  # detect and report only
```

Each run replaces every row of `equipment_anomalies` in one transaction. The report goes to
`data/processed/anomaly_report.md` and `.json`.

## Where the flags show

- API: `GET /api/v1/equipment/{code}/anomalies?start=&end=` (same window rules as the readings) and `anomalies_last_30_days` in `GET /api/v1/equipment/{code}`. Open to every role, like the readings. Swagger at `/docs` has the fields.
- Portal, equipment page: a red ring on each flagged reading of the chart of the sensor that moved most, the kind and usual value in the tooltip, an "Anomaly flag" column in the reading table, and the count of the last 30 days under Health.

Drifts are often flagged while every reading is still inside the simulated normal range: the
detector compares each machine with its own recent history, not with the fixed range of its type.

![Equipment page of a simulated main engine: vibration readings drifting up are ringed in red while still inside the simulated range](images/equipment-anomalies.png)

## How good it is on seed 42

Measured against the generator's answer key, `injected_anomaly` (readings inside a drift window
before a failure or early warning, and single spikes). The detector never reads that column:
`detect` refuses a frame that has it, and the key is read in a separate query afterwards.

Database loaded by the ETL from the default seed-42 files (2026-12-18):

| Measure | Value |
| --- | --- |
| Readings checked | 67,184 |
| Planted anomalies (readings) | 1,218 |
| Readings flagged | 1,059 |
| Precision (flags that were planted) | 0.88 |
| Recall (planted readings flagged) | 0.77 |
| False alarms per 1,000 normal readings | 1.9 |
| Drift episodes found | 72 of 73 |
| Median warning before the last drift reading | 4.8 days |
| Single spikes found | 282 of 307 |

Reading recall is lower than episode recall because the first days of a drift are, by design,
too small to tell from noise; what matters for maintenance is that the episode is found days
before the failure. An episode is a run of planted readings less than 3 days apart: 73 runs for
70 health events, because a few drifts have gaps of 3 days or more with no readings.

The tests (`pipelines/tests/test_anomaly_detection.py`) fail if drift episode recall drops
below 0.95, spike recall below 0.85, precision below 0.85, reading recall below 0.7 or false
alarms above 3 per 1,000 normal readings.

## Limits

- The thresholds were chosen on this simulated data. Real sensors would need their own tuning.
- Readings of one equipment are treated as one series, whatever the operating mode.
- A drift that starts in the first 20 readings of an equipment is not scored.
