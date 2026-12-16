-- KPI: MTBF and MTTR per equipment item (h)
-- Same definitions as mtbf.sql and mttr.sql, one row per item: the fleet values are these rows
-- added up (run hours, failures, repairs), not their average.
-- Parameters: :period_start (date, inclusive), :period_end (date, exclusive),
--             :vessel_code (text, NULL = whole fleet).
-- Catalog: docs/kpi-catalog.md#reliability-by-equipment
WITH bounds AS (
    SELECT
        CAST(:period_start AS date)::timestamp AT TIME ZONE 'UTC' AS start_at,
        CAST(:period_end AS date)::timestamp AT TIME ZONE 'UTC' AS end_at
),
scope AS (
    SELECT e.id, e.code, e.name, v.code AS vessel_code, et.code AS equipment_type
    FROM equipment e
    JOIN vessels v ON v.id = e.vessel_id
    JOIN equipment_types et ON et.id = e.equipment_type_id
    WHERE CAST(:vessel_code AS text) IS NULL OR v.code = CAST(:vessel_code AS text)
),
run AS (
    SELECT r.equipment_id, MAX(r.operating_hours) - MIN(r.operating_hours) AS hours
    FROM equipment_readings r
    JOIN scope s ON s.id = r.equipment_id
    CROSS JOIN bounds b
    WHERE r.recorded_at >= b.start_at AND r.recorded_at < b.end_at
    GROUP BY r.equipment_id
),
failures AS (
    SELECT mo.equipment_id, count(*) AS n
    FROM maintenance_orders mo
    JOIN scope s ON s.id = mo.equipment_id
    JOIN maintenance_types mt ON mt.id = mo.maintenance_type_id
    CROSS JOIN bounds b
    WHERE mt.code = 'CORRECTIVE' AND mo.opened_at >= b.start_at AND mo.opened_at < b.end_at
    GROUP BY mo.equipment_id
),
repairs AS (
    SELECT mo.equipment_id, count(*) AS n, AVG(mo.downtime_hours) AS avg_downtime
    FROM maintenance_orders mo
    JOIN scope s ON s.id = mo.equipment_id
    JOIN maintenance_types mt ON mt.id = mo.maintenance_type_id
    CROSS JOIN bounds b
    WHERE mt.code = 'CORRECTIVE' AND mo.status = 'completed'
      AND mo.completed_at >= b.start_at AND mo.completed_at < b.end_at
    GROUP BY mo.equipment_id
)
SELECT
    s.code AS equipment_code,
    s.name AS equipment_name,
    s.vessel_code,
    s.equipment_type,
    COALESCE(run.hours, 0) AS run_hours,
    COALESCE(failures.n, 0) AS failures,
    ROUND(COALESCE(run.hours, 0) / NULLIF(failures.n, 0), 1) AS mtbf_h,
    COALESCE(repairs.n, 0) AS repairs,
    ROUND(repairs.avg_downtime, 1) AS mttr_h
FROM scope s
LEFT JOIN run ON run.equipment_id = s.id
LEFT JOIN failures ON failures.equipment_id = s.id
LEFT JOIN repairs ON repairs.equipment_id = s.id
ORDER BY failures DESC, mttr_h DESC NULLS LAST, s.code;
