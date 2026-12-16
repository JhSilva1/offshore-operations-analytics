# ADR-0008: ETL load strategy - natural-key upsert in one transaction

- **Status:** Accepted
- **Date:** 2026-12-16

## Context

The ETL loads the generator's CSV files into PostgreSQL. It must be safe to run again (after a
failure, or by mistake) without creating duplicates, and a failed run must not leave half of
the data loaded. The files link rows by codes (`SIM-PSV-01`), while the database links them by
generated ids. One table, `operational_costs`, has no natural key at all.

## Decision

- **One transaction for all tables.** If any statement fails, nothing is written.
- **Staging + COPY.** Each file's accepted rows are copied with `COPY` into a temporary text
  table, then moved to the real table with one `INSERT ... SELECT`, which turns codes into ids
  with joins and casts the text to the column types.
- **Upsert on the natural key:** `ON CONFLICT (key) DO UPDATE ... WHERE (columns) IS DISTINCT
  FROM (new values)`. A row whose values did not change is not touched, so a second run with
  the same files reports 0 inserted and 0 updated.
- **`operational_costs`:** the lines with `source = 'generated'` belong to the ETL. They are
  deleted and inserted again inside the same transaction. Lines with `source = 'manual'` are
  never touched.
- **`LEFT JOIN` for required references:** a code missing from the database becomes `NULL` and
  the `NOT NULL` constraint stops the load. An inner join would drop the row without a word.
- **Run log in `etl_runs`,** written in its own short transactions, so a failed run is logged
  even though its data was rolled back.
- **SQL built with `psycopg.sql`:** table and column names are quoted identifiers, and no
  value from the files is ever placed in the SQL text.

## Consequences

- Re-running is safe and cheap. The report shows inserted, updated and unchanged rows.
- Rows that disappear from the files are not deleted from the database. To start from an empty
  database, the owner recreates it on purpose (a destructive step that is never automatic).
- Generated cost lines get new ids on each run. Nothing references them today; if something
  does in the future, they will need a natural key (planned as a column such as `source_ref`).
- Rules that combine several columns of one row stay in the database (ADR-0007): if a row
  breaks one, the whole load fails with the database error, and the run is logged as failed.

## Alternatives considered

- **Truncate and reload every table:** simplest, but it destroys data entered through the
  application and changes every id, which breaks references and audit history.
- **Row-by-row inserts from Python:** easy to read, but slow for about 90,000 rows and harder to
  keep in one consistent transaction with clear counts.
- **pandas `to_sql`:** cannot do `ON CONFLICT`, so it is not idempotent.
