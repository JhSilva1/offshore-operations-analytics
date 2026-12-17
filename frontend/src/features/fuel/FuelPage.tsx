import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { PeriodFilters } from "../../components/ui/PeriodFilters.tsx";
import { ShareTable } from "../../components/ui/ShareTable.tsx";
import { StatCard } from "../../components/ui/StatCard.tsx";
import { ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { hasPermission, useSession } from "../auth/session.ts";
import { formatDay, formatDecimal, lastDay } from "../dashboard/format.ts";
import { usePeriodParams } from "../dashboard/usePeriodParams.ts";
import { useVesselOptions } from "../equipment/api.ts";
import { useFuelSummary, useFuelTrend } from "./api.ts";
import { FuelRecords } from "./FuelRecords.tsx";
import { FuelTrendChart } from "./FuelTrendChart.tsx";
import { MAX_DAILY_DAYS, OPERATING_MODES, periodDays } from "./model.ts";

export function FuelPage() {
  const { data: user } = useSession();
  const { range, vessel, period, problem, update, reset } = usePeriodParams();
  const vessels = useVesselOptions();
  const scope = { ...period, vessel };
  const ready = problem === null;
  const daily = periodDays(period.start, period.end) <= MAX_DAILY_DAYS;
  const summary = useFuelSummary(scope, ready);
  const trend = useFuelTrend(scope, daily, ready);
  const totals = summary.data?.totals;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Fuel"
        description={`${formatDay(period.start)} to ${formatDay(lastDay(period.end))} · ${
          vessel ? `Vessel ${vessel}` : "Whole fleet"
        }. CO₂ is estimated from the fuel burned; it is not a reported emission.`}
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
          {summary.isPending && <LoadingState label="Loading fuel figures" />}
          {summary.isError && (
            <ErrorState error={summary.error} onRetry={() => void summary.refetch()} />
          )}
          {totals && summary.data && (
            <>
              <section
                aria-label="Fuel figures"
                className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4"
              >
                <StatCard
                  label="Fuel burned"
                  value={formatDecimal(totals.fuel_consumed_m3)}
                  unit="m³"
                  note="Every operating mode, port included"
                />
                <StatCard
                  label="Hours at sea"
                  value={formatDecimal(totals.operating_hours)}
                  unit="h"
                  note="Transit, DP and standby; port hours left out"
                />
                <StatCard
                  label="Fuel per hour at sea"
                  value={formatDecimal(totals.fuel_m3_per_operating_hour)}
                  unit="m³/h"
                  note="Fuel at sea ÷ hours at sea · lower is better"
                />
                <StatCard
                  label="CO₂ (estimated)"
                  value={formatDecimal(totals.co2_estimated_t)}
                  unit="t"
                  note="Fuel × 0.85 t/m³ (assumed density) × 3.206 t CO₂ per t (EU MRV default factor)"
                />
              </section>
              <div className="grid grid-cols-1 gap-3 2xl:grid-cols-2">
                <ShareTable
                  title="By operating mode"
                  description="Each mode's hours include port time; its fuel per hour is its own, not the fleet figure."
                  labelHeader="Mode"
                  headers={["Fuel m³", "Hours", "m³/h"]}
                  rows={summary.data.by_mode.map((row) => ({
                    key: row.operating_mode,
                    label: OPERATING_MODES[row.operating_mode],
                    cells: [
                      formatDecimal(row.fuel_consumed_m3),
                      formatDecimal(row.operating_hours),
                      formatDecimal(row.fuel_m3_per_hour),
                    ],
                    share: row.share_pct,
                  }))}
                />
                {trend.isPending && <LoadingState label="Loading the fuel trend" />}
                {trend.isError && (
                  <ErrorState error={trend.error} onRetry={() => void trend.refetch()} />
                )}
                {trend.data && <FuelTrendChart data={trend.data} />}
              </div>
            </>
          )}
          <FuelRecords
            start={period.start}
            end={period.end}
            vessel={vessel}
            canExport={hasPermission(user, "reports:export")}
            showCosts={hasPermission(user, "costs:read")}
          />
        </>
      )}
    </div>
  );
}
