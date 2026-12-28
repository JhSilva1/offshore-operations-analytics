-- Alert rule MAINTENANCE_OVERDUE: orders still open after their due date.
-- Same rule as analytics/sql/kpi/overdue_orders.sql, one row per order.
-- Parameters: :as_of (timestamptz; the date part is compared with the due date).
-- Docs: docs/alerts.md
SELECT mo.code AS order_code, mo.title, mo.priority, mo.status, mo.due_date,
       e.id AS equipment_id, e.code AS equipment_code, v.id AS vessel_id, v.code AS vessel_code
FROM maintenance_orders mo
JOIN equipment e ON e.id = mo.equipment_id
JOIN vessels v ON v.id = e.vessel_id
WHERE mo.status IN ('open', 'scheduled', 'in_progress')
  AND mo.due_date < CAST(CAST(:as_of AS timestamptz) AT TIME ZONE 'UTC' AS date)
ORDER BY mo.due_date, mo.code;
