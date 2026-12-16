# ETL guide

> The data handled here is **simulated** (see [simulation-assumptions.md](simulation-assumptions.md)).

The ETL reads the generator's CSV files from `data/raw/`, cleans them, loads them into
PostgreSQL and writes a quality report to `data/processed/`. Code: `pipelines/ooad_pipelines/`.

| Step | Module | What it does |
| --- | --- | --- |
| Extract | `extract/csv_files.py` | Reads each file with every value as text, and numbers the rows |
| Validate and clean | `quality/specs.py`, `transform/clean.py` | Checks each column against its spec; removes, corrects, imputes or rejects |
| Load | `load/postgres.py` | Staging + `COPY`, then upsert on the natural key, all in one transaction ([ADR-0008](decisions/ADR-0008-etl-load-strategy.md)) |
| Report | `quality/report.py` | `quality_report.md`, `quality_report.json`, `issues.csv`, `rejected/<file>.csv` |
| Run log | table `etl_runs` | One row per run: status, row counts, report path, error message |

## How to run

From `pipelines/`, with PostgreSQL running and migrations applied (`0003 (head)`):

```powershell
uv run python -m ooad_pipelines.generate --seed 42   # if data/raw/ is empty
uv run python -m ooad_pipelines.etl --dry-run        # checks and report only, no database
uv run python -m ooad_pipelines.etl                  # load into the database in .env
```

The ETL runs on the host machine and uses `POSTGRES_HOST` and `POSTGRES_PORT` from `.env`
(for example `localhost:5433`).

## What happens to a problem

Every problem is logged with file, row (from 1, header not counted), rule, column, value before
and value after.

| Outcome | When | Examples |
| --- | --- | --- |
| **removed** | The row is an exact copy of an earlier row; the first one is kept | repeated export line |
| **corrected** | The right value is certain | code in lower case or with spaces; date as dd/mm/yyyy; fuel in litres instead of m3 |
| **imputed** | A missing value can be taken from the context | missing fuel price: the price of the other records of the same month |
| **rejected** | The right value is unknown; the row is not loaded | missing sensor value; negative quantity; more than 24 h; code that does not exist; fuel cost line whose fuel record was rejected |

Rules, in the order they run on each file:

1. Codes: spaces removed, upper case. Fixed values: spaces removed.
2. Dates in dd/mm/yyyy converted to yyyy-mm-dd.
3. Exact duplicate rows removed.
4. Fuel only: a missing price takes the month's price.
5. Required values present.
6. Types: integers, decimals, `true`/`false`, real calendar dates, timestamps with a time zone.
7. Fuel only: a consumption above 5 m3 per hour is read as litres and divided by 1,000. In the
   simulation the highest real rate is below 2 m3/h and the lowest rate in litres is about
   8 "m3"/h, so the line at 5 cannot mix them up.
8. Ranges: negative values, values out of range (for example hours above 24).
9. Allowed values (statuses, types, modes) and text length, the same as the database.
10. References: a code must exist among the accepted rows of the file it points to. Files are
    cleaned in dependency order, so a row that points to a rejected row is rejected too.
11. Unique key: a second row with the same key but different values is rejected.

Imputing and correcting are limited to cases where the result is certain. A sensor value or a
quantity is never guessed: those rows are rejected and kept in `rejected/` for review.

## Reconciliation

After cleaning, the report compares related files and lists the gaps without fixing them:
fuel records without a fuel cost line, and completed orders without a maintenance cost line.
With the default planted problems, 5 fuel records lose their cost line because that line had a
negative amount and was rejected.

## Idempotency

- Running again with the same files changes nothing: the report shows 0 inserted and
  0 updated for every table.
- Generated cost lines (`source = 'generated'`) are replaced on every run. Lines typed in the
  application (`source = 'manual'`) are never touched.
- Rows that are no longer in the files are **not deleted**. Loading data from another seed on
  top of a loaded database mixes the two. To start over, recreate the database on purpose.

## Expected result with seed 42

| File | Read | Removed | Corrected | Imputed | Rejected | Loaded |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| fuel_records | 9,464 | 40 | 100 | 25 | 14 | 9,410 |
| equipment_readings | 67,426 | 150 | 0 | 0 | 92 | 67,184 |
| operational_costs | 11,405 | 0 | 0 | 0 | 23 | 11,382 |
| other 5 files | 3,129 | 0 | 0 | 0 | 0 | 3,129 |

Total: 91,424 read, 91,105 loaded, 129 rejected.

## Limitations

- Rules that combine several columns of one row (for example "a completed order has a
  completion date") are checked by the database only. A row that breaks one stops the load,
  which is then logged as failed. The generator never produces such rows.
- "No fuel use while a vessel is in dry dock" is not checked: the files carry each vessel's
  current status, not its history.
- The thresholds (5 m3/h for litres) are tuned to the simulated data, not to real vessels.
