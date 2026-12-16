-- KPI: Fuel consumption (m3) and fuel per operating hour (m3/h)
-- Operating hours are the hours at sea (transit, dynamic positioning, standby); time in port
-- is left out of the rate but its fuel is in the total.
-- Parameters: :period_start (date, inclusive), :period_end (date, exclusive),
--             :vessel_code (text, NULL = whole fleet).
-- Catalog: docs/kpi-catalog.md#fuel-consumption
SELECT
    COALESCE(SUM(fr.fuel_consumed_m3), 0) AS fuel_consumed_m3,
    COALESCE(SUM(fr.operating_hours) FILTER (WHERE fr.operating_mode <> 'port'), 0)
        AS operating_hours,
    ROUND(
        SUM(fr.fuel_consumed_m3) FILTER (WHERE fr.operating_mode <> 'port')
        / NULLIF(SUM(fr.operating_hours) FILTER (WHERE fr.operating_mode <> 'port'), 0),
        4) AS fuel_m3_per_operating_hour
FROM fuel_records fr
JOIN vessels v ON v.id = fr.vessel_id
WHERE fr.record_date >= CAST(:period_start AS date)
  AND fr.record_date < CAST(:period_end AS date)
  AND (CAST(:vessel_code AS text) IS NULL OR v.code = CAST(:vessel_code AS text));
