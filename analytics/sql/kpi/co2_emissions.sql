-- KPI: Estimated CO2 emissions (t)
-- fuel (m3) x density (t/m3) x emission factor (t CO2 / t fuel).
-- 3.206 t CO2/t fuel: default factor for diesel/gas oil (ISO 8217 DMX to DMB) in the EU MRV
-- Regulation (EU) 2015/757, Annex I. 0.85 t/m3: MGO density, a PROJECT ASSUMPTION (real
-- values come from each bunker delivery note). The result is an estimate, not a reported figure.
-- Parameters: :period_start (date, inclusive), :period_end (date, exclusive),
--             :vessel_code (text, NULL = whole fleet).
-- Catalog: docs/kpi-catalog.md#co2-emissions
SELECT
    COALESCE(SUM(fr.fuel_consumed_m3), 0) AS fuel_consumed_m3,
    ROUND(COALESCE(SUM(fr.fuel_consumed_m3), 0) * 0.85 * 3.206, 1) AS co2_estimated_t
FROM fuel_records fr
JOIN vessels v ON v.id = fr.vessel_id
WHERE fr.record_date >= CAST(:period_start AS date)
  AND fr.record_date < CAST(:period_end AS date)
  AND (CAST(:vessel_code AS text) IS NULL OR v.code = CAST(:vessel_code AS text));
