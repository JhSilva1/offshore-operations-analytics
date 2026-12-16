-- KPI: MTBF - mean time between failures (h)
-- Equipment run hours in the period / corrective orders (failures) opened in the period.
-- Run hours per item: highest minus lowest hour-meter reading inside the period.
-- NULL when there was no failure.
-- Parameters: :period_start (date, inclusive), :period_end (date, exclusive),
--             :vessel_code (text, NULL = whole fleet).
-- Catalog: docs/kpi-catalog.md#mtbf
WITH bounds AS (
    SELECT
        CAST(:period_start AS date)::timestamp AT TIME ZONE 'UTC' AS start_at,
        CAST(:period_end AS date)::timestamp AT TIME ZONE 'UTC' AS end_at
),
scope AS (
    SELECT e.id
    FROM equipment e
    JOIN vessels v ON v.id = e.vessel_id
    WHERE CAST(:vessel_code AS text) IS NULL OR v.code = CAST(:vessel_code AS text)
),
run AS (
    SELECT COALESCE(SUM(per_item.hours), 0) AS hours
    FROM (
        SELECT MAX(r.operating_hours) - MIN(r.operating_hours) AS hours
        FROM equipment_readings r
        JOIN scope s ON s.id = r.equipment_id
        CROSS JOIN bounds b
        WHERE r.recorded_at >= b.start_at AND r.recorded_at < b.end_at
        GROUP BY r.equipment_id
    ) per_item
),
failures AS (
    SELECT count(*) AS n
    FROM maintenance_orders mo
    JOIN scope s ON s.id = mo.equipment_id
    JOIN maintenance_types mt ON mt.id = mo.maintenance_type_id
    CROSS JOIN bounds b
    WHERE mt.code = 'CORRECTIVE'
      AND mo.opened_at >= b.start_at AND mo.opened_at < b.end_at
)
SELECT
    run.hours AS run_hours,
    failures.n AS failures,
    ROUND(run.hours / NULLIF(failures.n, 0), 1) AS mtbf_h
FROM run CROSS JOIN failures;
