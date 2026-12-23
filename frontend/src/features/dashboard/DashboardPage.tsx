import { AlertTriangle } from "lucide-react";
import { Link } from "react-router";

import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { PeriodFilters } from "../../components/ui/PeriodFilters.tsx";
import { ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { useKpis, useMonthly, useVesselComparison } from "./api.ts";
import { formatDay, lastDay } from "./format.ts";
import { ExecutiveSummary } from "./ExecutiveSummary.tsx";
import { KpiCards } from "./KpiCards.tsx";
import { MonthlyCharts } from "./MonthlyCharts.tsx";
import { MonthlyTable } from "./MonthlyTable.tsx";
import { usePeriodParams } from "./usePeriodParams.ts";
import { VesselTable } from "./VesselTable.tsx";

export function DashboardPage() {
  const { range, vessel, period, problem, update, reset } = usePeriodParams();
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

      <PeriodFilters
        range={range}
        vessel={vessel}
        vessels={(vessels.data?.vessels ?? []).map((v) => ({
          code: v.vessel_code,
          name: v.vessel_name,
        }))}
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
                <ExecutiveSummary
                  key={`${period.start}|${period.end}|${vessel ?? ""}`}
                  start={period.start}
                  end={period.end}
                  vessel={vessel}
                />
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
