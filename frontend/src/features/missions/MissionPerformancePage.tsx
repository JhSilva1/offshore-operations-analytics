import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { PeriodFilters } from "../../components/ui/PeriodFilters.tsx";
import { StatCard } from "../../components/ui/StatCard.tsx";
import { EmptyState, ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { formatDay, formatDecimal, formatSignedPercent, lastDay } from "../dashboard/format.ts";
import { usePeriodParams } from "../dashboard/usePeriodParams.ts";
import { useVesselOptions } from "../equipment/api.ts";
import { useMissionPerformance } from "./api.ts";
import { MissionsTabs } from "./MissionsTabs.tsx";
import { MISSION_STATUSES } from "./model.ts";
import type { MissionStatus } from "./model.ts";

const STATUS_ORDER: MissionStatus[] = ["planned", "in_progress", "completed", "cancelled"];

/** On-time rate, delay and cost variance of completed missions, from the reference queries
 * (analytics/sql/kpi/mission_performance.sql and missions_by_type.sql). */
export function MissionPerformancePage() {
  const { range, vessel, period, problem, update, reset } = usePeriodParams();
  const vessels = useVesselOptions();
  const performance = useMissionPerformance({ ...period, vessel }, problem === null);
  const data = problem === null ? performance.data : undefined;
  const costs = data ? !data.costs_restricted : false;
  const usd = (value: string | null) => (value === null ? "—" : formatDecimal(value));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Missions"
        description={`Performance of the missions completed from ${formatDay(period.start)} to ${formatDay(lastDay(period.end))}: did they end when planned, and cost what was estimated?`}
      />
      <MissionsTabs />

      <PeriodFilters
        range={range}
        vessel={vessel}
        vessels={vessels.data?.items ?? []}
        problem={problem}
        onChange={update}
        onReset={reset}
      />

      {problem === null && performance.isPending && (
        <LoadingState label="Loading mission performance" />
      )}
      {problem === null && performance.isError && (
        <ErrorState error={performance.error} onRetry={() => void performance.refetch()} />
      )}
      {data && (
        <>
          <section
            aria-label="Mission performance"
            className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4"
          >
            <StatCard
              label="Completed missions"
              value={String(data.fleet.missions_completed)}
              note="Ended in the period"
            />
            <StatCard
              label="On time"
              value={formatDecimal(data.fleet.on_time_pct)}
              unit="%"
              note={`${data.fleet.completed_on_time} of ${data.fleet.missions_completed} ended by the planned end · higher is better`}
            />
            <StatCard
              label="Average delay"
              value={formatDecimal(data.fleet.avg_delay_hours)}
              unit="h"
              note="Hours past the planned end, 0 for missions on time · lower is better"
            />
            <StatCard
              label="Cost variance"
              value={costs ? formatSignedPercent(data.fleet.cost_variance_pct) : "—"}
              note={
                costs
                  ? "Actual against estimated direct cost · above 0 is over the estimate"
                  : "Needs costs:read"
              }
            />
          </section>
          <p className="text-xs text-ink-muted">
            Simulated data: the generator ends most missions a few hours late on purpose, so the
            on-time rate is low. It shows the KPI working, not a target for a real fleet.
          </p>

          <p className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-ink-muted">
            <span className="text-ink">Missions with a planned start in the period:</span>
            {STATUS_ORDER.map((status) => (
              <span key={status}>
                {MISSION_STATUSES[status].label}{" "}
                <span className="font-mono text-ink">{data.status_counts[status]}</span>
              </span>
            ))}
          </p>

          {data.fleet.missions_completed === 0 ? (
            <EmptyState title="No mission was completed in this period" />
          ) : (
            <section
              aria-labelledby="by-type"
              className="rounded-lg border border-ocean-800 bg-navy-900"
            >
              <h2 id="by-type" className="px-4 py-3 text-sm font-semibold text-ink">
                By mission type
              </h2>
              <div className="overflow-x-auto border-t border-ocean-800">
                <table className="w-full whitespace-nowrap text-sm">
                  <caption className="sr-only">Mission performance by type</caption>
                  <thead className="text-xs text-ink-muted">
                    <tr>
                      <th scope="col" className="px-3 py-2 text-left font-medium">
                        Type
                      </th>
                      {[
                        "Completed",
                        "On time %",
                        "Avg delay h",
                        ...(costs ? ["Estimated USD", "Actual USD", "Variance"] : []),
                      ].map((h) => (
                        <th key={h} scope="col" className="px-3 py-2 text-right font-medium">
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-ocean-800/60 text-ink">
                    {data.by_type.map((row) => (
                      <tr key={row.mission_type}>
                        <th scope="row" className="px-3 py-2 text-left font-normal">
                          {row.mission_type_name}
                        </th>
                        <td className="px-3 py-2 text-right font-mono">{row.missions_completed}</td>
                        <td className="px-3 py-2 text-right font-mono">
                          {formatDecimal(row.on_time_pct)}
                        </td>
                        <td className="px-3 py-2 text-right font-mono">
                          {formatDecimal(row.avg_delay_hours)}
                        </td>
                        {costs && (
                          <>
                            <td className="px-3 py-2 text-right font-mono">
                              {usd(row.estimated_cost_usd)}
                            </td>
                            <td className="px-3 py-2 text-right font-mono">
                              {usd(row.actual_cost_usd)}
                            </td>
                            <td className="px-3 py-2 text-right font-mono">
                              {formatSignedPercent(row.cost_variance_pct)}
                            </td>
                          </>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </>
      )}
    </div>
  );
}
