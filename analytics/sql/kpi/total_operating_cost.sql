-- KPI: Total operating cost (USD)
-- Sum of the cost ledger in the period, all categories.
-- Parameters: :period_start (date, inclusive), :period_end (date, exclusive),
--             :vessel_code (text, NULL = whole fleet, including head office lines without a vessel).
-- Catalog: docs/kpi-catalog.md#total-operating-cost
SELECT COALESCE(SUM(oc.amount), 0) AS total_operating_cost_usd
FROM operational_costs oc
LEFT JOIN vessels v ON v.id = oc.vessel_id
WHERE oc.incurred_on >= CAST(:period_start AS date)
  AND oc.incurred_on < CAST(:period_end AS date)
  AND (CAST(:vessel_code AS text) IS NULL OR v.code = CAST(:vessel_code AS text));
