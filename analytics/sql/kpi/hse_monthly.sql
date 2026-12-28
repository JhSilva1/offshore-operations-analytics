-- Breakdown: HSE rates month by month, every month of the period (also months without events).
-- Same definitions as hse_rates.sql. Event counts add up to it; the monthly rates do not
-- average to the period's rate (divide the sums instead).
-- Parameters: :period_start (date, inclusive), :period_end (date, exclusive),
--             :vessel_code (text, NULL = whole fleet).
-- Catalog: docs/kpi-catalog.md#hse-rates
WITH scope AS (
    SELECT v.id FROM vessels v
    WHERE CAST(:vessel_code AS text) IS NULL OR v.code = CAST(:vessel_code AS text)
),
months AS (
    SELECT generate_series(
        date_trunc('month', CAST(:period_start AS date)),
        CAST(:period_end AS date) - interval '1 day',
        interval '1 month'
    )::date AS month
),
hours AS (
    SELECT h.month, sum(h.worked_hours) AS worked_hours
    FROM hse_worked_hours h JOIN scope s ON s.id = h.vessel_id
    WHERE h.month >= CAST(:period_start AS date) AND h.month < CAST(:period_end AS date)
    GROUP BY h.month
),
events AS (
    SELECT date_trunc('month', e.occurred_at AT TIME ZONE 'UTC')::date AS month,
           count(*) AS events,
           count(*) FILTER (WHERE e.event_type = 'observation') AS observations,
           count(*) FILTER (WHERE e.event_type = 'near_miss') AS near_misses,
           count(*) FILTER (WHERE e.event_type IN ('medical_treatment', 'lost_time_injury'))
               AS recordable_injuries,
           count(*) FILTER (WHERE e.event_type = 'lost_time_injury') AS lost_time_injuries,
           count(*) FILTER (WHERE e.event_type = 'first_aid') AS first_aid,
           count(*) FILTER (WHERE e.event_type IN ('property_damage', 'environmental'))
               AS damage_and_environment
    FROM hse_events e JOIN scope s ON s.id = e.vessel_id
    WHERE e.occurred_at >= CAST(:period_start AS date)
      AND e.occurred_at < CAST(:period_end AS date)
    GROUP BY 1
)
SELECT
    m.month,
    COALESCE(h.worked_hours, 0) AS worked_hours,
    COALESCE(ev.events, 0) AS events,
    COALESCE(ev.observations, 0) AS observations,
    COALESCE(ev.near_misses, 0) AS near_misses,
    COALESCE(ev.first_aid, 0) AS first_aid,
    COALESCE(ev.recordable_injuries, 0) AS recordable_injuries,
    COALESCE(ev.lost_time_injuries, 0) AS lost_time_injuries,
    COALESCE(ev.damage_and_environment, 0) AS damage_and_environment,
    ROUND(200000 * COALESCE(ev.recordable_injuries, 0) / NULLIF(h.worked_hours, 0), 2) AS trir
FROM months m
LEFT JOIN hours h ON h.month = m.month
LEFT JOIN events ev ON ev.month = m.month
ORDER BY m.month;
