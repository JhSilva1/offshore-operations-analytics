-- KPI: Budget variance (%)
-- (actual - budget) / budget. Positive = spent more than planned.
-- Only lines tied to a vessel are compared, because budgets are set per vessel
-- (head office overhead has no budget line).
-- Parameters: :period_start (date, first day of a month), :period_end (date, exclusive,
--             first day of a month), :vessel_code (text, NULL = whole fleet).
-- Catalog: docs/kpi-catalog.md#budget-variance
WITH actual AS (
    SELECT COALESCE(SUM(oc.amount), 0) AS amount
    FROM operational_costs oc
    JOIN vessels v ON v.id = oc.vessel_id
    WHERE oc.incurred_on >= CAST(:period_start AS date)
      AND oc.incurred_on < CAST(:period_end AS date)
      AND (CAST(:vessel_code AS text) IS NULL OR v.code = CAST(:vessel_code AS text))
),
budget AS (
    SELECT COALESCE(SUM(cb.amount), 0) AS amount
    FROM cost_budgets cb
    JOIN vessels v ON v.id = cb.vessel_id
    WHERE cb.budget_month >= CAST(:period_start AS date)
      AND cb.budget_month < CAST(:period_end AS date)
      AND (CAST(:vessel_code AS text) IS NULL OR v.code = CAST(:vessel_code AS text))
)
SELECT
    a.amount AS actual_usd,
    b.amount AS budget_usd,
    ROUND(100 * (a.amount - b.amount) / NULLIF(b.amount, 0), 2) AS budget_variance_pct
FROM actual a CROSS JOIN budget b;
