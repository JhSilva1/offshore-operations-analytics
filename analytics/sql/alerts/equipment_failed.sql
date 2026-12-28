-- Alert rule EQUIPMENT_FAILED: equipment whose current status is failed.
-- A snapshot of the equipment table: it has no history of status changes.
-- Parameters: none.
-- Docs: docs/alerts.md
SELECT e.id AS equipment_id, e.code AS equipment_code, e.name AS equipment_name,
       e.criticality, v.id AS vessel_id, v.code AS vessel_code
FROM equipment e
JOIN vessels v ON v.id = e.vessel_id
WHERE e.status = 'failed'
ORDER BY e.code;
