-- KPI: HSE rates (recordable injury rate, lost-time injury rate, near-miss rate)
-- Events that occurred in the period, divided by the hours worked in the months of the period,
-- times 200,000 (the hours of 100 people working a full year: a common convention for safety
-- rates). Recordable injuries = medical treatment + lost-time injuries (first aid is not).
-- All data is simulated: the rates are no benchmark.
-- Parameters: :period_start (date, inclusive), :period_end (date, exclusive),
--             :vessel_code (text, NULL = whole fleet).
-- Catalog: docs/kpi-catalog.md#hse-rates
WITH scope AS (
    SELECT v.id FROM vessels v
    WHERE CAST(:vessel_code AS text) IS NULL OR v.code = CAST(:vessel_code AS text)
),
hours AS (
    SELECT COALESCE(sum(h.worked_hours), 0) AS worked_hours
    FROM hse_worked_hours h JOIN scope s ON s.id = h.vessel_id
    WHERE h.month >= CAST(:period_start AS date) AND h.month < CAST(:period_end AS date)
),
events AS (
    SELECT
        count(*) AS events,
        count(*) FILTER (WHERE e.event_type = 'observation') AS observations,
        count(*) FILTER (WHERE e.event_type = 'near_miss') AS near_misses,
        count(*) FILTER (WHERE e.event_type = 'first_aid') AS first_aid,
        count(*) FILTER (WHERE e.event_type = 'medical_treatment') AS medical_treatment,
        count(*) FILTER (WHERE e.event_type = 'lost_time_injury') AS lost_time_injuries,
        count(*) FILTER (WHERE e.event_type = 'property_damage') AS property_damage,
        count(*) FILTER (WHERE e.event_type = 'environmental') AS environmental,
        count(*) FILTER (WHERE e.event_type IN ('medical_treatment', 'lost_time_injury'))
            AS recordable_injuries,
        COALESCE(sum(e.lost_days), 0) AS lost_days
    FROM hse_events e JOIN scope s ON s.id = e.vessel_id
    WHERE e.occurred_at >= CAST(:period_start AS date)
      AND e.occurred_at < CAST(:period_end AS date)
)
SELECT
    h.worked_hours,
    ev.*,
    ROUND(200000 * ev.recordable_injuries / NULLIF(h.worked_hours, 0), 2) AS trir,
    ROUND(200000 * ev.lost_time_injuries / NULLIF(h.worked_hours, 0), 2) AS ltir,
    ROUND(200000 * ev.near_misses / NULLIF(h.worked_hours, 0), 2) AS near_miss_rate
FROM hours h CROSS JOIN events ev;
