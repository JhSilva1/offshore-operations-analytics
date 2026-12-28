-- Alert rule BUDGET_OVERRUN: vessel-months whose cost went over budget by more than
-- :threshold_pct, among the last :months closed months before :as_of.
-- Same comparison as analytics/sql/kpi/budget_variance.sql (vessel lines only), per month.
-- Parameters: :as_of (timestamptz), :months (int), :threshold_pct (numeric).
-- Docs: docs/alerts.md
WITH bounds AS (
    SELECT date_trunc('month', CAST(:as_of AS timestamptz) AT TIME ZONE 'UTC')::date AS month_end
),
months AS (
    SELECT (b.month_end - make_interval(months => n))::date AS month
    FROM bounds b, generate_series(1, CAST(:months AS int)) AS n
),
budget AS (
    SELECT cb.vessel_id, cb.budget_month AS month, sum(cb.amount) AS budget_usd
    FROM cost_budgets cb JOIN months m ON m.month = cb.budget_month
    GROUP BY 1, 2
),
actual AS (
    SELECT oc.vessel_id, date_trunc('month', oc.incurred_on)::date AS month,
           sum(oc.amount) AS actual_usd
    FROM operational_costs oc
    JOIN months m ON oc.incurred_on >= m.month
                 AND oc.incurred_on < (m.month + interval '1 month')::date
    WHERE oc.vessel_id IS NOT NULL
    GROUP BY 1, 2
)
SELECT v.id AS vessel_id, v.code AS vessel_code, b.month, b.budget_usd,
       COALESCE(a.actual_usd, 0) AS actual_usd,
       ROUND(100 * (COALESCE(a.actual_usd, 0) - b.budget_usd) / NULLIF(b.budget_usd, 0), 2)
           AS variance_pct
FROM budget b
JOIN vessels v ON v.id = b.vessel_id
LEFT JOIN actual a ON a.vessel_id = b.vessel_id AND a.month = b.month
WHERE 100 * (COALESCE(a.actual_usd, 0) - b.budget_usd) / NULLIF(b.budget_usd, 0)
      > CAST(:threshold_pct AS numeric)
ORDER BY b.month, v.code;
