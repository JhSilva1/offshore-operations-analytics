import { Link } from "react-router";

import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { PeriodFilters } from "../../components/ui/PeriodFilters.tsx";
import { ShareTable } from "../../components/ui/ShareTable.tsx";
import { StatCard } from "../../components/ui/StatCard.tsx";
import { ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { LINK } from "../../components/ui/styles.ts";
import { hasPermission, useSession } from "../auth/session.ts";
import {
  formatDay,
  formatDecimal,
  formatSignedPercent,
  formatUsdCompact,
  lastDay,
} from "../dashboard/format.ts";
import { usePeriodParams } from "../dashboard/usePeriodParams.ts";
import { useVesselOptions } from "../equipment/api.ts";
import { useCostMonthly, useCostSummary } from "./api.ts";
import { BudgetChart } from "./BudgetChart.tsx";
import { CostLines } from "./CostLines.tsx";

/** Operating cost of the period: totals against budget, month by month, its splits and the
 * ledger. Needs costs:read (not the Viewer role); the route checks it, and so does the API. */
export function CostsPage() {
  const { data: user } = useSession();
  const { range, vessel, period, problem, update, reset } = usePeriodParams();
  const vessels = useVesselOptions();
  const scope = { ...period, vessel };
  const ready = problem === null;
  const summary = useCostSummary(scope, ready);
  const monthly = useCostMonthly(scope, ready);
  const usd = (value: string) => `${formatDecimal(value)} USD`;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Costs"
        description={`${formatDay(period.start)} to ${formatDay(lastDay(period.end))} · ${
          vessel ? `Vessel ${vessel} (head office lines left out)` : "Whole fleet and head office"
        }. Simulated amounts in USD.`}
      />
      <PeriodFilters
        range={range}
        vessel={vessel}
        vessels={vessels.data?.items ?? []}
        problem={problem}
        onChange={update}
        onReset={reset}
      />

      {ready && (
        <>
          {(summary.isPending || monthly.isPending) && (
            <LoadingState label="Loading cost figures" />
          )}
          {summary.isError && (
            <ErrorState error={summary.error} onRetry={() => void summary.refetch()} />
          )}
          {monthly.isError && (
            <ErrorState error={monthly.error} onRetry={() => void monthly.refetch()} />
          )}
          {summary.data && monthly.data && (
            <>
              <section
                aria-label="Cost figures"
                className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4"
              >
                <StatCard
                  label="Total operating cost"
                  value={formatUsdCompact(summary.data.total_operating_cost_usd)}
                  note={usd(summary.data.total_operating_cost_usd)}
                />
                <StatCard
                  label="Cost tied to vessels"
                  value={formatUsdCompact(monthly.data.period_total.actual_usd)}
                  note="The part compared with the budget"
                />
                <StatCard
                  label="Budget"
                  value={formatUsdCompact(monthly.data.period_total.budget_usd)}
                  note={usd(monthly.data.period_total.budget_usd)}
                />
                <StatCard
                  label="Budget variance"
                  value={formatSignedPercent(monthly.data.period_total.budget_variance_pct)}
                  note={
                    monthly.data.budget_months_complete
                      ? "Positive: spent more than planned · closer to 0 is better"
                      : "Partial months: compared with whole-month budgets"
                  }
                />
              </section>

              <BudgetChart data={monthly.data} />

              <div className="grid grid-cols-1 gap-3 xl:grid-cols-2">
                <ShareTable
                  title="By category"
                  labelHeader="Category"
                  headers={["USD"]}
                  rows={summary.data.by_category.map((row) => ({
                    key: row.category_code,
                    label: row.category_name,
                    cells: [formatDecimal(row.amount_usd)],
                    share: row.share_pct,
                  }))}
                />
                <ShareTable
                  title="By cost center"
                  labelHeader="Cost center"
                  headers={["USD"]}
                  rows={summary.data.by_cost_center.map((row) => ({
                    key: row.cost_center,
                    label: <span className="font-mono">{row.cost_center}</span>,
                    cells: [formatDecimal(row.amount_usd)],
                    share: row.share_pct,
                  }))}
                />
              </div>
              <ShareTable
                title="By vessel"
                description="Largest first. Head office lines belong to no vessel."
                labelHeader="Vessel"
                headers={["USD"]}
                rows={summary.data.by_vessel.map((row) => ({
                  key: row.vessel_code ?? "head-office",
                  label: row.vessel_code ? (
                    <>
                      <Link to={`/fleet/${row.vessel_code}`} className={`${LINK} font-mono`}>
                        {row.vessel_code}
                      </Link>
                      <span className="ml-2 text-ink-muted">{row.vessel_name}</span>
                    </>
                  ) : (
                    "Head office"
                  ),
                  cells: [formatDecimal(row.amount_usd)],
                  share: row.share_pct,
                }))}
              />
            </>
          )}
          <CostLines
            start={period.start}
            end={period.end}
            vessel={vessel}
            costCenters={(summary.data?.by_cost_center ?? []).map((row) => row.cost_center).sort()}
            canExport={hasPermission(user, "reports:export")}
          />
        </>
      )}
    </div>
  );
}
