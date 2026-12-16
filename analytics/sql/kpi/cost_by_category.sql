-- Breakdown: operating cost per cost category
-- One row per category, also categories without costs (zero). The rows add up to
-- total_operating_cost.sql (head office lines without a vessel included when no vessel
-- is chosen). Largest first.
-- Parameters: :period_start (date, inclusive), :period_end (date, exclusive),
--             :vessel_code (text, NULL = whole fleet).
-- Catalog: docs/kpi-catalog.md#fuel-and-cost-breakdowns
WITH costs AS (
    SELECT oc.cost_category_id, oc.amount
    FROM operational_costs oc
    LEFT JOIN vessels v ON v.id = oc.vessel_id
    WHERE oc.incurred_on >= CAST(:period_start AS date)
      AND oc.incurred_on < CAST(:period_end AS date)
      AND (CAST(:vessel_code AS text) IS NULL OR v.code = CAST(:vessel_code AS text))
),
by_category AS (
    SELECT cc.code, cc.name, COALESCE(SUM(c.amount), 0) AS amount_usd
    FROM cost_categories cc
    LEFT JOIN costs c ON c.cost_category_id = cc.id
    GROUP BY cc.code, cc.name
)
SELECT
    code AS category_code,
    name AS category_name,
    amount_usd,
    ROUND(100 * amount_usd / NULLIF(SUM(amount_usd) OVER (), 0), 2) AS share_pct
FROM by_category
ORDER BY amount_usd DESC, code;
