import { AlertTriangle } from "lucide-react";
import { Link, useSearchParams } from "react-router";

import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { useKpis, useMonthly, useVesselComparison } from "./api.ts";
import { DashboardFilters } from "./DashboardFilters.tsx";
import { formatDay, lastDay } from "./format.ts";
import { KpiCards } from "./KpiCards.tsx";
import { MonthlyCharts } from "./MonthlyCharts.tsx";
import { MonthlyTable } from "./MonthlyTable.tsx";
import { defaultRange, isMonth, rangeProblem, toApiPeriod } from "./period.ts";
import type { MonthRange } from "./period.ts";
import { VesselTable } from "./VesselTable.tsx";

/** Filters live in the address (?from=2025-12&to=2026-11&vessel=SIM-PSV-03), so a view can be
 * bookmarked or shared. Without them the page shows the last 12 complete months. */
function useFilters() {
  const [params, setParams] = useSearchParams();
  const fallback = defaultRange(new Date());
  const from = params.get("from");
  const to = params.get("to");
  const range: MonthRange = {
    from: isMonth(from) ? from : fallback.from,
    to: isMonth(to) ? to : fallback.to,
  };
  const vessel = params.get("vessel") || null;

  function update(next: MonthRange, nextVessel: string | null) {
    const search = new URLSearchParams({ from: next.from, to: next.to });
    if (nextVessel) search.set("vessel", nextVessel);
    setParams(search, { replace: true });
  }

  return { range, vessel, update, reset: () => setParams({}, { replace: true }) };
}

export function DashboardPage() {
  const { range, vessel, update, reset } = useFilters();
  const problem = rangeProblem(range);
  const period = toApiPeriod(range);
  const query = { ...period, vessel };
  const ready = problem === null;

  const kpis = useKpis(query, ready);
  const monthly = useMonthly(query, ready);
  const vessels = useVesselComparison(query, ready);

  const scope = vessel ? `Vessel ${vessel}` : "Whole fleet";
  return (
    <div className="space-y-6">
      <PageHeader
        title="Executive dashboard"
        description={`${formatDay(period.start)} to ${formatDay(lastDay(period.end))} · ${scope}. All values come from simulated data.`}
      />

      <DashboardFilters
        range={range}
        vessel={vessel}
        vessels={vessels.data?.vessels ?? []}
        problem={problem}
        onChange={update}
        onReset={reset}
      />

      {ready && (
        <>
          <section aria-labelledby="kpi-title" className="space-y-3">
            <h2 id="kpi-title" className="sr-only">
              Key figures
            </h2>
            {kpis.isPending && <LoadingState label="Loading key figures" />}
            {kpis.isError && <ErrorState error={kpis.error} onRetry={() => void kpis.refetch()} />}
            {kpis.data && (
              <>
                {kpis.data.overdue_orders > 0 && (
                  <p className="flex flex-wrap items-center gap-2 rounded-md border border-warn/40 bg-warn/10 px-3 py-2 text-sm text-ink">
                    <AlertTriangle aria-hidden="true" className="size-4 text-warn" />
                    <span>
                      <strong className="font-semibold">Overdue:</strong> {kpis.data.overdue_orders}{" "}
                      maintenance {kpis.data.overdue_orders === 1 ? "order was" : "orders were"}{" "}
                      still open after the due date on {formatDay(kpis.data.period.end)}.
                    </span>
                    <Link to="/maintenance" className="text-accent underline">
                      Maintenance
                    </Link>
                  </p>
                )}
                <KpiCards data={kpis.data} />
              </>
            )}
          </section>

          <section aria-labelledby="trend-title" className="space-y-3">
            <h2 id="trend-title" className="text-base font-semibold text-ink">
              Month by month
            </h2>
            {monthly.isPending && <LoadingState label="Loading monthly values" />}
            {monthly.isError && (
              <ErrorState error={monthly.error} onRetry={() => void monthly.refetch()} />
            )}
            {monthly.data && (
              <>
                <MonthlyCharts data={monthly.data} />
                <MonthlyTable data={monthly.data} />
              </>
            )}
          </section>

          {vessels.isPending && <LoadingState label="Loading vessels" />}
          {vessels.isError && (
            <ErrorState error={vessels.error} onRetry={() => void vessels.refetch()} />
          )}
          {vessels.data && <VesselTable data={vessels.data} />}
        </>
      )}
    </div>
  );
}
