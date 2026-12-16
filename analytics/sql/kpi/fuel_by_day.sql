-- Breakdown: fuel and estimated CO2 per day (one row per day that has fuel records)
-- Same definitions as fuel_consumption.sql and co2_emissions.sql, grouped by day: a day's
-- row equals those two queries run for that single day.
-- Parameters: :period_start (date, inclusive), :period_end (date, exclusive),
--             :vessel_code (text, NULL = whole fleet).
-- Catalog: docs/kpi-catalog.md#fuel-and-cost-breakdowns
SELECT
    fr.record_date AS day,
    SUM(fr.fuel_consumed_m3) AS fuel_consumed_m3,
    COALESCE(SUM(fr.operating_hours) FILTER (WHERE fr.operating_mode <> 'port'), 0)
        AS operating_hours,
    ROUND(
        SUM(fr.fuel_consumed_m3) FILTER (WHERE fr.operating_mode <> 'port')
        / NULLIF(SUM(fr.operating_hours) FILTER (WHERE fr.operating_mode <> 'port'), 0),
        4) AS fuel_m3_per_operating_hour,
    ROUND(SUM(fr.fuel_consumed_m3) * 0.85 * 3.206, 1) AS co2_estimated_t
FROM fuel_records fr
JOIN vessels v ON v.id = fr.vessel_id
WHERE fr.record_date >= CAST(:period_start AS date)
  AND fr.record_date < CAST(:period_end AS date)
  AND (CAST(:vessel_code AS text) IS NULL OR v.code = CAST(:vessel_code AS text))
GROUP BY fr.record_date
ORDER BY fr.record_date;
