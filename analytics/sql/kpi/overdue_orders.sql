-- KPI: Overdue maintenance orders (count) - a snapshot, not a period total
-- Orders still open, scheduled or in progress whose due date is before :as_of.
-- Parameters: :as_of (date), :vessel_code (text, NULL = whole fleet).
-- Catalog: docs/kpi-catalog.md#overdue-orders
SELECT count(*) AS overdue_orders
FROM maintenance_orders mo
JOIN equipment e ON e.id = mo.equipment_id
JOIN vessels v ON v.id = e.vessel_id
WHERE mo.status IN ('open', 'scheduled', 'in_progress')
  AND mo.due_date < CAST(:as_of AS date)
  AND (CAST(:vessel_code AS text) IS NULL OR v.code = CAST(:vessel_code AS text));
