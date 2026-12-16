-- Breakdown: fuel per operating mode (transit, dp_operation, standby, port)
-- One row per mode, also modes without records (zeros). The fuel of all rows adds up to
-- fuel_consumption.sql; the hours here include port hours, which that KPI leaves out.
-- Parameters: :period_start (date, inclusive), :period_end (date, exclusive),
--             :vessel_code (text, NULL = whole fleet).
-- Catalog: docs/kpi-catalog.md#fuel-and-cost-breakdowns
WITH modes (operating_mode, position) AS (
    VALUES ('transit', 1), ('dp_operation', 2), ('standby', 3), ('port', 4)
),
fuel AS (
    SELECT fr.operating_mode, fr.fuel_consumed_m3, fr.operating_hours
    FROM fuel_records fr
    JOIN vessels v ON v.id = fr.vessel_id
    WHERE fr.record_date >= CAST(:period_start AS date)
      AND fr.record_date < CAST(:period_end AS date)
      AND (CAST(:vessel_code AS text) IS NULL OR v.code = CAST(:vessel_code AS text))
),
by_mode AS (
    SELECT
        m.operating_mode,
        m.position,
        COALESCE(SUM(f.fuel_consumed_m3), 0) AS fuel_consumed_m3,
        COALESCE(SUM(f.operating_hours), 0) AS operating_hours
    FROM modes m
    LEFT JOIN fuel f ON f.operating_mode = m.operating_mode
    GROUP BY m.operating_mode, m.position
)
SELECT
    operating_mode,
    fuel_consumed_m3,
    operating_hours,
    ROUND(fuel_consumed_m3 / NULLIF(operating_hours, 0), 4) AS fuel_m3_per_hour,
    ROUND(100 * fuel_consumed_m3 / NULLIF(SUM(fuel_consumed_m3) OVER (), 0), 2) AS share_pct
FROM by_mode
ORDER BY position;
