import { Link } from "react-router";

import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { PeriodFilters } from "../../components/ui/PeriodFilters.tsx";
import { StatCard } from "../../components/ui/StatCard.tsx";
import { ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { LINK } from "../../components/ui/styles.ts";
import { formatDateTimeUtc } from "../../lib/dates.ts";
import { formatDay, formatDecimal, formatMonth, lastDay } from "../dashboard/format.ts";
import { usePeriodParams } from "../dashboard/usePeriodParams.ts";
import { useVesselOptions } from "../equipment/api.ts";
import { useHseSummary } from "./api.ts";
import { HseTabs } from "./HseTabs.tsx";
import { MonthlyHseChart } from "./MonthlyHseChart.tsx";

const RATE_NOTE = "per 200,000 hours worked";

/** HSE rates of the period, from the reference queries (docs/kpi-catalog.md#hse-rates). */
export function HsePage() {
  const { range, vessel, period, problem, update, reset } = usePeriodParams();
  const vessels = useVesselOptions();
  const summary = useHseSummary({ ...period, vessel }, problem === null);
  const data = problem === null ? summary.data : undefined;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Health, safety and environment"
        description={`Events reported on board from ${formatDay(period.start)} to ${formatDay(lastDay(period.end))}, against the hours worked. Simulated data: the rates are no benchmark.`}
      />
      <HseTabs />
      <PeriodFilters
        range={range}
        vessel={vessel}
        vessels={vessels.data?.items ?? []}
        problem={problem}
        onChange={update}
        onReset={reset}
      />

      {problem === null && summary.isPending && <LoadingState label="Loading HSE rates" />}
      {problem === null && summary.isError && (
        <ErrorState error={summary.error} onRetry={() => void summary.refetch()} />
      )}
      {data && (
        <>
          <section
            aria-label="HSE indicators"
            className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5"
          >
            <StatCard
              label="Recordable injury rate"
              value={formatDecimal(data.rates.trir)}
              note={`${data.rates.recordable_injuries} medical treatment or lost-time injuries, ${RATE_NOTE} · lower is better`}
            />
            <StatCard
              label="Lost-time injury rate"
              value={formatDecimal(data.rates.ltir)}
              note={`${data.rates.lost_time_injuries} injuries, ${data.rates.lost_days} days lost · lower is better`}
            />
            <StatCard
              label="Near-miss rate"
              value={formatDecimal(data.rates.near_miss_rate)}
              note={`${data.rates.near_misses} near misses ${RATE_NOTE} · reporting them is good`}
            />
            <StatCard
              label="Days since a lost-time injury"
              value={
                data.days_since_lost_time_injury === null
                  ? "—"
                  : String(data.days_since_lost_time_injury)
              }
              note={
                data.last_lost_time_injury_at
                  ? `Last on ${formatDateTimeUtc(data.last_lost_time_injury_at)}, counted to today`
                  : "None on record"
              }
            />
            <StatCard
              label="Open investigations"
              value={String(data.open_investigations)}
              note="Events still open today"
            />
          </section>
          <p className="text-xs text-ink-muted">
            {formatDecimal(data.rates.worked_hours)} hours worked in the period (people on board ×
            12 h a day). Rates are counts × 200,000 ÷ hours worked; with few hours, one event moves
            a rate a lot.
          </p>

          <MonthlyHseChart months={data.months} />

          <details className="rounded-lg border border-ocean-800 bg-navy-900">
            <summary className="cursor-pointer px-4 py-3 text-sm text-ink-muted hover:text-ink">
              Month by month as a table
            </summary>
            <div className="overflow-x-auto border-t border-ocean-800">
              <table className="w-full whitespace-nowrap text-sm">
                <caption className="sr-only">HSE events and rates by month</caption>
                <thead className="text-xs text-ink-muted">
                  <tr>
                    {[
                      "Month",
                      "Hours worked",
                      "Observations",
                      "Near misses",
                      "First aid",
                      "Recordable",
                      "Lost-time",
                      "Damage and environment",
                      "Recordable rate",
                    ].map((h, i) => (
                      <th
                        key={h}
                        scope="col"
                        className={`px-3 py-2 font-medium ${i === 0 ? "text-left" : "text-right"}`}
                      >
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-ocean-800/60 font-mono text-ink">
                  {data.months.map((m) => (
                    <tr key={m.month}>
                      <th scope="row" className="px-3 py-2 text-left font-sans font-normal">
                        {formatMonth(m.month)}
                      </th>
                      <td className="px-3 py-2 text-right">{formatDecimal(m.worked_hours)}</td>
                      <td className="px-3 py-2 text-right">{m.observations}</td>
                      <td className="px-3 py-2 text-right">{m.near_misses}</td>
                      <td className="px-3 py-2 text-right">{m.first_aid}</td>
                      <td className="px-3 py-2 text-right">{m.recordable_injuries}</td>
                      <td className="px-3 py-2 text-right">{m.lost_time_injuries}</td>
                      <td className="px-3 py-2 text-right">{m.damage_and_environment}</td>
                      <td className="px-3 py-2 text-right">{formatDecimal(m.trir)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>

          {data.vessels.length > 0 && (
            <section
              aria-labelledby="hse-vessels"
              className="rounded-lg border border-ocean-800 bg-navy-900"
            >
              <h2 id="hse-vessels" className="px-4 pt-3 text-sm font-semibold text-ink">
                By vessel
              </h2>
              <p className="px-4 pb-3 text-xs text-ink-muted">
                Highest recordable injury rate first. Small crews work few hours, so a single injury
                gives them a high rate: compare the counts too.
              </p>
              <div className="overflow-x-auto border-t border-ocean-800">
                <table className="w-full whitespace-nowrap text-sm">
                  <caption className="sr-only">HSE rates by vessel</caption>
                  <thead className="text-xs text-ink-muted">
                    <tr>
                      {[
                        "Vessel",
                        "Hours worked",
                        "Events",
                        "Events per 200,000 h",
                        "Near misses",
                        "Recordable",
                        "Lost-time",
                        "Days lost",
                        "Recordable rate",
                      ].map((h, i) => (
                        <th
                          key={h}
                          scope="col"
                          className={`px-3 py-2 font-medium ${i === 0 ? "text-left" : "text-right"}`}
                        >
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-ocean-800/60 font-mono text-ink">
                    {data.vessels.map((v) => (
                      <tr key={v.vessel_code}>
                        <th scope="row" className="px-3 py-2 text-left font-sans font-normal">
                          <Link to={`/fleet/${v.vessel_code}`} className={`${LINK} font-mono`}>
                            {v.vessel_code}
                          </Link>{" "}
                          <span className="text-ink-muted">{v.vessel_name}</span>
                        </th>
                        <td className="px-3 py-2 text-right">{formatDecimal(v.worked_hours)}</td>
                        <td className="px-3 py-2 text-right">{v.events}</td>
                        <td className="px-3 py-2 text-right">{formatDecimal(v.events_rate)}</td>
                        <td className="px-3 py-2 text-right">{v.near_misses}</td>
                        <td className="px-3 py-2 text-right">{v.recordable_injuries}</td>
                        <td className="px-3 py-2 text-right">{v.lost_time_injuries}</td>
                        <td className="px-3 py-2 text-right">{v.lost_days}</td>
                        <td className="px-3 py-2 text-right">{formatDecimal(v.trir)}</td>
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
