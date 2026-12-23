-- Breakdown: mission performance per mission type, also types without completed missions.
-- Same definition as mission_performance.sql; the rows add up to it (counts and costs).
-- Parameters: :period_start (date, inclusive), :period_end (date, exclusive),
--             :vessel_code (text, NULL = whole fleet).
-- Catalog: docs/kpi-catalog.md#mission-performance
SELECT
    mt.code AS mission_type,
    mt.name AS mission_type_name,
    count(m.id) AS missions_completed,
    count(m.id) FILTER (WHERE m.actual_end <= m.planned_end) AS completed_on_time,
    ROUND(100.0 * count(m.id) FILTER (WHERE m.actual_end <= m.planned_end)
          / NULLIF(count(m.id), 0), 1) AS on_time_pct,
    ROUND(avg(GREATEST(EXTRACT(EPOCH FROM (m.actual_end - m.planned_end)), 0) / 3600.0), 1)
        AS avg_delay_hours,
    sum(m.estimated_cost_usd) AS estimated_cost_usd,
    sum(m.actual_cost_usd) AS actual_cost_usd,
    ROUND(100.0 * (sum(m.actual_cost_usd) - sum(m.estimated_cost_usd))
          / NULLIF(sum(m.estimated_cost_usd), 0), 2) AS cost_variance_pct
FROM mission_types mt
LEFT JOIN (
    missions m
    JOIN vessels v ON v.id = m.vessel_id
) ON m.mission_type_id = mt.id
 AND m.status = 'completed'
 AND m.actual_end >= CAST(:period_start AS date)
 AND m.actual_end < CAST(:period_end AS date)
 AND (CAST(:vessel_code AS text) IS NULL OR v.code = CAST(:vessel_code AS text))
GROUP BY mt.code, mt.name
ORDER BY missions_completed DESC, mt.code;
