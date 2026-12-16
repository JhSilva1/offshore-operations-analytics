-- Breakdown: operating cost per cost center (e.g. CC-PSV, CC-HQ)
-- One row per cost center with costs in the period. The rows add up to
-- total_operating_cost.sql. Largest first.
-- Parameters: :period_start (date, inclusive), :period_end (date, exclusive),
--             :vessel_code (text, NULL = whole fleet).
-- Catalog: docs/kpi-catalog.md#fuel-and-cost-breakdowns
WITH by_center AS (
    SELECT oc.cost_center, SUM(oc.amount) AS amount_usd
    FROM operational_costs oc
    LEFT JOIN vessels v ON v.id = oc.vessel_id
    WHERE oc.incurred_on >= CAST(:period_start AS date)
      AND oc.incurred_on < CAST(:period_end AS date)
      AND (CAST(:vessel_code AS text) IS NULL OR v.code = CAST(:vessel_code AS text))
    GROUP BY oc.cost_center
)
SELECT
    cost_center,
    amount_usd,
    ROUND(100 * amount_usd / NULLIF(SUM(amount_usd) OVER (), 0), 2) AS share_pct
FROM by_center
ORDER BY amount_usd DESC, cost_center;
