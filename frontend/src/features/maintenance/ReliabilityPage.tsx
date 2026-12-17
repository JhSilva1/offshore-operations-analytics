import { Link } from "react-router";

import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { StatCard } from "../../components/ui/StatCard.tsx";
import { EmptyState, ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { PeriodFilters } from "../../components/ui/PeriodFilters.tsx";
import { LINK } from "../../components/ui/styles.ts";
import { useVesselOptions } from "../equipment/api.ts";
import { EQUIPMENT_TYPES } from "../equipment/model.ts";
import { formatDay, formatDecimal, lastDay } from "../dashboard/format.ts";
import { usePeriodParams } from "../dashboard/usePeriodParams.ts";
import { useReliability } from "./api.ts";
import { MaintenanceTabs } from "./MaintenanceTabs.tsx";

/** MTBF and MTTR for the fleet and per equipment item, from the KPI reference queries. */
export function ReliabilityPage() {
  const { range, vessel, period, problem, update, reset } = usePeriodParams();
  const vessels = useVesselOptions();
  const reliability = useReliability({ ...period, vessel }, problem === null);

  const data = problem === null ? reliability.data : undefined;
  return (
    <div className="space-y-6">
      <PageHeader
        title="Maintenance"
        description={`Reliability from ${formatDay(period.start)} to ${formatDay(lastDay(period.end))}: mean time between failures (MTBF) and mean time to repair (MTTR).`}
      />
      <MaintenanceTabs />

      <PeriodFilters
        range={range}
        vessel={vessel}
        vessels={vessels.data?.items ?? []}
        problem={problem}
        onChange={update}
        onReset={reset}
      />

      {problem === null && reliability.isPending && <LoadingState label="Loading reliability" />}
      {problem === null && reliability.isError && (
        <ErrorState error={reliability.error} onRetry={() => void reliability.refetch()} />
      )}
      {data && (
        <>
          <section aria-label="Fleet reliability" className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <StatCard
              label="MTBF"
              value={formatDecimal(data.fleet.mtbf_h)}
              unit="h"
              note={`${formatDecimal(data.fleet.run_hours)} run hours ÷ ${data.fleet.failures} failures · higher is better`}
            />
            <StatCard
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
