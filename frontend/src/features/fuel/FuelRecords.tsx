import { Download } from "lucide-react";
import { Link } from "react-router";

import { Pagination } from "../../components/ui/Pagination.tsx";
import { SortHeader } from "../../components/ui/SortHeader.tsx";
import { EmptyState, ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { BUTTON_SECONDARY, FIELD, LINK } from "../../components/ui/styles.ts";
import { API_BASE } from "../../lib/api.ts";
import { formatDate } from "../../lib/dates.ts";
import { toQuery, useListParams } from "../../lib/useListParams.ts";
import { formatDecimal } from "../dashboard/format.ts";
import { PAGE_SIZE, useFuelRecords } from "./api.ts";
import { OPERATING_MODES } from "./model.ts";
import type { OperatingMode } from "./model.ts";

/** The fuel records of the period (one per vessel, day and mode), with mode filter, sort, pages
 * and CSV. Price and cost are null from the API for roles without costs:read. */
export function FuelRecords({
  start,
  end,
  vessel,
  canExport,
  showCosts,
}: {
  start: string;
  end: string;
  vessel: string | null;
  canExport: boolean;
  showCosts: boolean;
}) {
  const list = useListParams(["mode"] as const, "-record_date");
  const filterQuery = toQuery({
    start,
    end,
    vessel_code: vessel,
    operating_mode: list.filters.mode,
    sort: list.sort,
  });
  const records = useFuelRecords(
    `${filterQuery}&${toQuery({ page: list.page, page_size: PAGE_SIZE })}`,
    true,
  );

  return (
    <section aria-labelledby="records-title" className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 id="records-title" className="text-base font-semibold text-ink">
          Fuel records
        </h2>
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label htmlFor="record-mode" className="text-xs text-ink-muted">
              Operating mode
            </label>
            <select
              id="record-mode"
              value={list.filters.mode}
              onChange={(event) => list.setFilter("mode", event.target.value)}
              className={FIELD}
            >
              <option value="">All modes</option>
              {Object.entries(OPERATING_MODES).map(([code, label]) => (
                <option key={code} value={code}>
                  {label}
                </option>
              ))}
            </select>
          </div>
          {canExport && (
            <a
              href={`${API_BASE}/fuel/records/export.csv?${filterQuery}`}
              className={BUTTON_SECONDARY}
            >
              <Download aria-hidden="true" className="size-4" />
              Export CSV
            </a>
          )}
        </div>
      </div>

      {records.isPending && <LoadingState label="Loading fuel records" />}
      {records.isError && (
        <ErrorState error={records.error} onRetry={() => void records.refetch()} />
      )}
      {records.data && records.data.total === 0 && (
        <EmptyState title="No fuel records in this period" />
      )}
      {records.data && records.data.total > 0 && (
        <div className="rounded-lg border border-ocean-800 bg-navy-900">
          <div className="overflow-x-auto">
            <table className="w-full whitespace-nowrap text-sm">
              <caption className="sr-only">Fuel records, sortable</caption>
              <thead className="text-xs text-ink-muted">
                <tr>
                  <SortHeader
                    field="record_date"
                    label="Day"
                    sort={list.sort}
                    onSort={list.setSort}
                  />
                  <SortHeader
                    field="vessel_code"
                    label="Vessel"
                    sort={list.sort}
                    onSort={list.setSort}
                  />
                  <SortHeader
                    field="operating_mode"
                    label="Mode"
                    sort={list.sort}
                    onSort={list.setSort}
                  />
                  <SortHeader
                    field="operating_hours"
                    label="Hours"
                    sort={list.sort}
                    onSort={list.setSort}
                    align="right"
                  />
                  <SortHeader
                    field="fuel_consumed_m3"
                    label="Fuel m³"
                    sort={list.sort}
                    onSort={list.setSort}
                    align="right"
                  />
                  <th scope="col" className="px-3 py-2 text-right font-medium">
                    Distance nm
                  </th>
                  <th scope="col" className="px-3 py-2 text-left font-medium">
                    Mission
                  </th>
                  {showCosts && (
                    <>
                      <th scope="col" className="px-3 py-2 text-right font-medium">
                        USD per m³
                      </th>
                      <th scope="col" className="px-3 py-2 text-right font-medium">
                        Cost USD
                      </th>
                    </>
                  )}
                </tr>
              </thead>
              <tbody className="divide-y divide-ocean-800/60 text-ink">
                {records.data.items.map((record) => (
                  <tr key={`${record.vessel_code}-${record.record_date}-${record.operating_mode}`}>
                    <th scope="row" className="px-3 py-2 text-left font-normal">
                      {formatDate(record.record_date)}
                    </th>
                    <td className="px-3 py-2">
                      <Link to={`/fleet/${record.vessel_code}`} className={`${LINK} font-mono`}>
                        {record.vessel_code}
                      </Link>
                    </td>
                    <td className="px-3 py-2 text-ink-muted">
                      {OPERATING_MODES[record.operating_mode as OperatingMode]}
                    </td>
                    <td className="px-3 py-2 text-right font-mono">
                      {formatDecimal(record.operating_hours)}
                    </td>
                    <td className="px-3 py-2 text-right font-mono">
                      {formatDecimal(record.fuel_consumed_m3)}
                    </td>
                    <td className="px-3 py-2 text-right font-mono">
                      {formatDecimal(record.distance_nm)}
                    </td>
                    <td className="px-3 py-2 font-mono text-ink-muted">
                      {record.mission_code ?? "—"}
                    </td>
                    {showCosts && (
                      <>
                        <td className="px-3 py-2 text-right font-mono">
                          {formatDecimal(record.fuel_price_usd_per_m3)}
                        </td>
                        <td className="px-3 py-2 text-right font-mono">
                          {formatDecimal(record.fuel_cost_usd)}
                        </td>
                      </>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="border-t border-ocean-800">
            <Pagination
              page={list.page}
              pageSize={PAGE_SIZE}
              total={records.data.total}
              onPage={list.setPage}
            />
          </div>
        </div>
      )}
    </section>
  );
}
