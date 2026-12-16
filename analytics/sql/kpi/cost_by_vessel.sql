-- Breakdown: operating cost per vessel
-- One row per vessel with costs in the period, plus one row with vessel_code NULL for head
-- office lines that belong to no vessel (only when no vessel is chosen). The rows add up to
-- total_operating_cost.sql. Largest first.
-- Parameters: :period_start (date, inclusive), :period_end (date, exclusive),
--             :vessel_code (text, NULL = whole fleet).
-- Catalog: docs/kpi-catalog.md#fuel-and-cost-breakdowns
WITH by_vessel AS (
    SELECT v.code, v.name, SUM(oc.amount) AS amount_usd
    FROM operational_costs oc
    LEFT JOIN vessels v ON v.id = oc.vessel_id
    WHERE oc.incurred_on >= CAST(:period_start AS date)
      AND oc.incurred_on < CAST(:period_end AS date)
      AND (CAST(:vessel_code AS text) IS NULL OR v.code = CAST(:vessel_code AS text))
    GROUP BY v.code, v.name
)
SELECT
    code AS vessel_code,
    name AS vessel_name,
    amount_usd,
    ROUND(100 * amount_usd / NULLIF(SUM(amount_usd) OVER (), 0), 2) AS share_pct
FROM by_vessel
ORDER BY amount_usd DESC, code NULLS LAST;
