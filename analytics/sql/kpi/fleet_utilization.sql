-- KPI: Fleet utilization (%)
-- Share of the fleet's available time spent on missions in the period.
-- Parameters: :period_start (date, inclusive), :period_end (date, exclusive),
--             :vessel_code (text, NULL = whole fleet). All times in UTC.
-- Catalog: docs/kpi-catalog.md#fleet-utilization
WITH bounds AS (
    SELECT
        CAST(:period_start AS date)::timestamp AT TIME ZONE 'UTC' AS start_at,
        CAST(:period_end AS date)::timestamp AT TIME ZONE 'UTC' AS end_at
),
fleet AS (
    SELECT id FROM vessels
    WHERE CAST(:vessel_code AS text) IS NULL OR code = CAST(:vessel_code AS text)
),
mission_hours AS (
    SELECT COALESCE(SUM(
        GREATEST(0, EXTRACT(EPOCH FROM
            LEAST(COALESCE(m.actual_end, m.planned_end), b.end_at)
            - GREATEST(m.actual_start, b.start_at)
        ) / 3600.0)
    ), 0) AS hours
    FROM missions m
    JOIN fleet f ON f.id = m.vessel_id
    CROSS JOIN bounds b
    WHERE m.status IN ('completed', 'in_progress')
)
SELECT
    ROUND(mh.hours::numeric, 1) AS mission_hours,
    ROUND((SELECT count(*) FROM fleet) * EXTRACT(EPOCH FROM b.end_at - b.start_at) / 3600.0, 1)
        AS available_hours,
    ROUND(100.0 * mh.hours
        / NULLIF((SELECT count(*) FROM fleet) * EXTRACT(EPOCH FROM b.end_at - b.start_at) / 3600.0, 0),
        1) AS fleet_utilization_pct
FROM mission_hours mh CROSS JOIN bounds b;
