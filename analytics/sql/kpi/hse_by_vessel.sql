-- Breakdown: HSE rates per vessel, for vessels with hours worked or events in the period.
-- Same definitions as hse_rates.sql; the rows add up to it (hours and counts).
-- Parameters: :period_start (date, inclusive), :period_end (date, exclusive).
-- Catalog: docs/kpi-catalog.md#hse-rates
WITH hours AS (
    SELECT h.vessel_id, sum(h.worked_hours) AS worked_hours
    FROM hse_worked_hours h
    WHERE h.month >= CAST(:period_start AS date) AND h.month < CAST(:period_end AS date)
    GROUP BY h.vessel_id
),
events AS (
    SELECT e.vessel_id,
           count(*) AS events,
           count(*) FILTER (WHERE e.event_type = 'near_miss') AS near_misses,
           count(*) FILTER (WHERE e.event_type IN ('medical_treatment', 'lost_time_injury'))
               AS recordable_injuries,
           count(*) FILTER (WHERE e.event_type = 'lost_time_injury') AS lost_time_injuries,
           COALESCE(sum(e.lost_days), 0) AS lost_days
    FROM hse_events e
    WHERE e.occurred_at >= CAST(:period_start AS date)
      AND e.occurred_at < CAST(:period_end AS date)
    GROUP BY e.vessel_id
)
SELECT
    v.code AS vessel_code,
    v.name AS vessel_name,
    COALESCE(h.worked_hours, 0) AS worked_hours,
    COALESCE(ev.events, 0) AS events,
    COALESCE(ev.near_misses, 0) AS near_misses,
    COALESCE(ev.recordable_injuries, 0) AS recordable_injuries,
    COALESCE(ev.lost_time_injuries, 0) AS lost_time_injuries,
    COALESCE(ev.lost_days, 0) AS lost_days,
    ROUND(200000 * COALESCE(ev.recordable_injuries, 0) / NULLIF(h.worked_hours, 0), 2) AS trir,
    ROUND(200000 * COALESCE(ev.events, 0) / NULLIF(h.worked_hours, 0), 1) AS events_rate
FROM vessels v
LEFT JOIN hours h ON h.vessel_id = v.id
LEFT JOIN events ev ON ev.vessel_id = v.id
WHERE COALESCE(h.worked_hours, 0) > 0 OR COALESCE(ev.events, 0) > 0
ORDER BY trir DESC NULLS LAST, events_rate DESC NULLS LAST, v.code;
