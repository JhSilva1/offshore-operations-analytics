-- KPI: MTTR - mean time to repair (h)
-- Average downtime of corrective orders completed in the period. NULL when none was completed.
-- Parameters: :period_start (date, inclusive), :period_end (date, exclusive),
--             :vessel_code (text, NULL = whole fleet).
-- Catalog: docs/kpi-catalog.md#mttr
SELECT
    count(*) AS repairs,
    ROUND(AVG(mo.downtime_hours), 1) AS mttr_h
FROM maintenance_orders mo
JOIN maintenance_types mt ON mt.id = mo.maintenance_type_id
JOIN equipment e ON e.id = mo.equipment_id
JOIN vessels v ON v.id = e.vessel_id
WHERE mt.code = 'CORRECTIVE'
  AND mo.status = 'completed'
  AND mo.completed_at >= CAST(:period_start AS date)::timestamp AT TIME ZONE 'UTC'
  AND mo.completed_at < CAST(:period_end AS date)::timestamp AT TIME ZONE 'UTC'
  AND (CAST(:vessel_code AS text) IS NULL OR v.code = CAST(:vessel_code AS text));
