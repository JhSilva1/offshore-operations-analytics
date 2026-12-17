import { Link, useSearchParams } from "react-router";

import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { EmptyState, ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { FIELD, LINK } from "../../components/ui/styles.ts";
import { useVesselOptions } from "../equipment/api.ts";
import { EQUIPMENT_TYPES } from "../equipment/model.ts";
import { formatDay, formatDecimal, lastDay } from "../dashboard/format.ts";
import { defaultRange, isMonth, rangeProblem, toApiPeriod } from "../dashboard/period.ts";
import { useReliability } from "./api.ts";
import { MaintenanceTabs } from "./MaintenanceTabs.tsx";

function Figure({
  label,
  value,
  unit,
  note,
}: {
  label: string;
  value: string;
  unit?: string;
  note: string;
}) {
  return (
    <div className="rounded-lg border border-ocean-800 bg-navy-900 px-4 py-4">
      <p className="text-sm text-ink-muted">{label}</p>
      <p className="mt-1 font-mono text-2xl font-semibold text-ink">
        {value}
        {unit && value !== "—" && (
          <span className="ml-1 text-sm font-normal text-ink-muted">{unit}</span>
        )}
      </p>
      <p className="mt-1 text-xs text-ink-muted">{note}</p>
    </div>
  );
}

/** MTBF and MTTR for the fleet and per equipment item, from the KPI reference queries. */
export function ReliabilityPage() {
  const [params, setParams] = useSearchParams();
  const fallback = defaultRange(new Date());
  const from = params.get("from");
  const to = params.get("to");
  const range = { from: isMonth(from) ? from : fallback.from, to: isMonth(to) ? to : fallback.to };
  const vessel = params.get("vessel") || null;
  const problem = rangeProblem(range);
  const period = toApiPeriod(range);
  const vessels = useVesselOptions();
  const reliability = useReliability({ ...period, vessel }, problem === null);

  function update(next: Partial<{ from: string; to: string; vessel: string }>) {
    const values = { from: range.from, to: range.to, vessel: vessel ?? "", ...next };
    const search = new URLSearchParams({ from: values.from, to: values.to });
    if (values.vessel) search.set("vessel", values.vessel);
    setParams(search, { replace: true });
  }

  const data = problem === null ? reliability.data : undefined;
  return (
    <div className="space-y-6">
      <PageHeader
        title="Maintenance"
        description={`Reliability from ${formatDay(period.start)} to ${formatDay(lastDay(period.end))}: mean time between failures (MTBF) and mean time to repair (MTTR).`}
      />
      <MaintenanceTabs />

      <form
        aria-label="Filters"
        onSubmit={(event) => event.preventDefault()}
        className="flex flex-wrap items-end gap-4 rounded-lg border border-ocean-800 bg-navy-900 px-4 py-3"
      >
        <div>
          <label htmlFor="rel-from" className="text-xs text-ink-muted">
            First month
          </label>
          <input
            id="rel-from"
            type="month"
            value={range.from}
            onChange={(e) => e.target.value && update({ from: e.target.value })}
            className={FIELD}
          />
        </div>
        <div>
          <label htmlFor="rel-to" className="text-xs text-ink-muted">
            Last month
          </label>
          <input
            id="rel-to"
            type="month"
            value={range.to}
            onChange={(e) => e.target.value && update({ to: e.target.value })}
            className={FIELD}
          />
        </div>
        <div className="min-w-48">
          <label htmlFor="rel-vessel" className="text-xs text-ink-muted">
            Vessel
          </label>
          <select
            id="rel-vessel"
            value={vessel ?? ""}
            onChange={(e) => update({ vessel: e.target.value })}
            className={FIELD}
          >
            <option value="">Whole fleet</option>
            {(vessels.data?.items ?? []).map((v) => (
              <option key={v.code} value={v.code}>
                {v.code} · {v.name}
              </option>
            ))}
          </select>
        </div>
        {problem && (
          <p role="alert" className="w-full text-sm text-critical">
            {problem}
          </p>
        )}
      </form>

      {problem === null && reliability.isPending && <LoadingState label="Loading reliability" />}
      {problem === null && reliability.isError && (
        <ErrorState error={reliability.error} onRetry={() => void reliability.refetch()} />
      )}
      {data && (
        <>
          <section aria-label="Fleet reliability" className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <Figure
              label="MTBF"
              value={formatDecimal(data.fleet.mtbf_h)}
              unit="h"
              note={`${formatDecimal(data.fleet.run_hours)} run hours ÷ ${data.fleet.failures} failures · higher is better`}
            />
            <Figure
              label="MTTR"
              value={formatDecimal(data.fleet.mttr_h)}
              unit="h"
              note={`Average downtime of ${data.fleet.repairs} completed corrective orders · lower is better`}
            />
          </section>

          {data.equipment.length === 0 ? (
            <EmptyState title="No equipment ran in this period" />
          ) : (
            <section
              aria-labelledby="rel-table"
              className="rounded-lg border border-ocean-800 bg-navy-900"
            >
              <div className="px-4 py-3">
                <h2 id="rel-table" className="text-sm font-semibold text-ink">
                  By equipment, most failures first
                </h2>
                <p className="mt-0.5 text-xs text-ink-muted">
                  The {data.equipment.length} items with the most failures, then the longest
                  repairs. Same definitions as the fleet figures above.
                </p>
              </div>
              <div className="overflow-x-auto border-t border-ocean-800">
                <table className="w-full whitespace-nowrap text-sm">
                  <caption className="sr-only">Reliability by equipment</caption>
                  <thead className="text-xs text-ink-muted">
                    <tr>
                      {["Equipment", "Vessel", "Type"].map((h) => (
                        <th key={h} scope="col" className="px-3 py-2 text-left font-medium">
                          {h}
                        </th>
                      ))}
                      {["Run hours", "Failures", "MTBF h", "Repairs", "MTTR h"].map((h) => (
                        <th key={h} scope="col" className="px-3 py-2 text-right font-medium">
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-ocean-800/60 text-ink">
                    {data.equipment.map((row) => (
                      <tr key={row.equipment_code}>
                        <th scope="row" className="px-3 py-2 text-left font-normal">
                          <Link
                            to={`/equipment/${row.equipment_code}`}
                            className={`${LINK} font-mono`}
                          >
                            {row.equipment_code}
                          </Link>
                          <span className="ml-2 text-ink-muted">{row.equipment_name}</span>
                        </th>
                        <td className="px-3 py-2 font-mono">{row.vessel_code}</td>
                        <td className="px-3 py-2 text-ink-muted">
                          {EQUIPMENT_TYPES[row.equipment_type as keyof typeof EQUIPMENT_TYPES] ??
                            row.equipment_type}
                        </td>
                        <td className="px-3 py-2 text-right font-mono">
                          {formatDecimal(row.run_hours)}
                        </td>
                        <td className="px-3 py-2 text-right font-mono">{row.failures}</td>
                        <td className="px-3 py-2 text-right font-mono">
                          {formatDecimal(row.mtbf_h)}
                        </td>
                        <td className="px-3 py-2 text-right font-mono">{row.repairs}</td>
                        <td className="px-3 py-2 text-right font-mono">
                          {formatDecimal(row.mttr_h)}
                        </td>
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
