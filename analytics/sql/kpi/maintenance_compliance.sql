-- KPI: Maintenance compliance (%)
-- Preventive orders due in the period that were completed on or before their due date,
-- divided by all preventive orders due in the period. Read it after the period has ended:
-- an order due on the last day may still be done on time.
-- Parameters: :period_start (date, inclusive), :period_end (date, exclusive),
--             :vessel_code (text, NULL = whole fleet).
-- Catalog: docs/kpi-catalog.md#maintenance-compliance
SELECT
    count(*) AS orders_due,
    count(*) FILTER (
        WHERE mo.status = 'completed'
          AND (mo.completed_at AT TIME ZONE 'UTC')::date <= mo.due_date
    ) AS completed_on_time,
    ROUND(100.0 * count(*) FILTER (
        WHERE mo.status = 'completed'
          AND (mo.completed_at AT TIME ZONE 'UTC')::date <= mo.due_date
    ) / NULLIF(count(*), 0), 1) AS maintenance_compliance_pct
FROM maintenance_orders mo
JOIN maintenance_types mt ON mt.id = mo.maintenance_type_id
JOIN equipment e ON e.id = mo.equipment_id
JOIN vessels v ON v.id = e.vessel_id
WHERE mt.code = 'PREVENTIVE'
  AND mo.due_date >= CAST(:period_start AS date)
  AND mo.due_date < CAST(:period_end AS date)
  AND (CAST(:vessel_code AS text) IS NULL OR v.code = CAST(:vessel_code AS text));
