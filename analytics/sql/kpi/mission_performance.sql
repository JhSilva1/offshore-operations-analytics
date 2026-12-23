-- KPI: Mission performance (on time % and cost variance %)
-- Completed missions that ended in the period. On time: ended on or before the planned end.
-- Cost variance: (actual - estimated) / estimated x 100, summed over the same missions.
-- Planned, in-progress and cancelled missions are left out.
-- Parameters: :period_start (date, inclusive), :period_end (date, exclusive),
--             :vessel_code (text, NULL = whole fleet).
-- Catalog: docs/kpi-catalog.md#mission-performance
SELECT
    count(*) AS missions_completed,
    count(*) FILTER (WHERE m.actual_end <= m.planned_end) AS completed_on_time,
    ROUND(100.0 * count(*) FILTER (WHERE m.actual_end <= m.planned_end)
          / NULLIF(count(*), 0), 1) AS on_time_pct,
    ROUND(avg(GREATEST(EXTRACT(EPOCH FROM (m.actual_end - m.planned_end)), 0) / 3600.0), 1)
        AS avg_delay_hours,
    sum(m.estimated_cost_usd) AS estimated_cost_usd,
    sum(m.actual_cost_usd) AS actual_cost_usd,
    ROUND(100.0 * (sum(m.actual_cost_usd) - sum(m.estimated_cost_usd))
          / NULLIF(sum(m.estimated_cost_usd), 0), 2) AS cost_variance_pct
FROM missions m
JOIN vessels v ON v.id = m.vessel_id
WHERE m.status = 'completed'
  AND m.actual_end >= CAST(:period_start AS date)
  AND m.actual_end < CAST(:period_end AS date)
  AND (CAST(:vessel_code AS text) IS NULL OR v.code = CAST(:vessel_code AS text));
