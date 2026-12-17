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
import { PAGE_SIZE, useCostLines } from "./api.ts";
import { COST_CATEGORIES } from "./model.ts";

const FILTERS = ["category", "cost_center", "source", "head_office"] as const;

function Choice(props: {
  id: string;
  label: string;
  value: string;
  options: [string, string][];
  onChange: (value: string) => void;
}) {
  return (
    <div>
      <label htmlFor={props.id} className="text-xs text-ink-muted">
        {props.label}
      </label>
      <select
        id={props.id}
        value={props.value}
        onChange={(e) => props.onChange(e.target.value)}
        className={FIELD}
      >
        {props.options.map(([value, text]) => (
          <option key={value} value={value}>
            {text}
          </option>
        ))}
      </select>
    </div>
  );
}

/** The cost ledger of the period: filters, server-side sort, pages and CSV. */
export function CostLines({
  start,
  end,
  vessel,
  costCenters,
  canExport,
}: {
  start: string;
  end: string;
  vessel: string | null;
  costCenters: string[];
  canExport: boolean;
}) {
  const list = useListParams(FILTERS, "-incurred_on");
  const { filters } = list;
  const filterQuery = toQuery({ start, end, vessel_code: vessel, ...filters, sort: list.sort });
  const lines = useCostLines(
    `${filterQuery}&${toQuery({ page: list.page, page_size: PAGE_SIZE })}`,
  );

  return (
    <section aria-labelledby="ledger-title" className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 id="ledger-title" className="text-base font-semibold text-ink">
          Cost ledger
        </h2>
        {canExport && (
          <a
            href={`${API_BASE}/costs/lines/export.csv?${filterQuery}`}
            className={BUTTON_SECONDARY}
          >
            <Download aria-hidden="true" className="size-4" />
            Export CSV
          </a>
        )}
      </div>
      <form
        aria-label="Filter the ledger"
        onSubmit={(event) => event.preventDefault()}
        className="grid grid-cols-1 gap-3 rounded-lg border border-ocean-800 bg-navy-900 px-4 py-3 sm:grid-cols-2 lg:grid-cols-4"
      >
        <Choice
          id="line-category"
          label="Category"
          value={filters.category}
          onChange={(value) => list.setFilter("category", value)}
          options={[["", "All categories"], ...Object.entries(COST_CATEGORIES)]}
        />
        <Choice
          id="line-center"
          label="Cost center"
          value={filters.cost_center}
          onChange={(value) => list.setFilter("cost_center", value)}
          options={[["", "All cost centers"], ...costCenters.map((c): [string, string] => [c, c])]}
        />
        <Choice
          id="line-owner"
          label="Vessel or head office"
          value={filters.head_office}
          onChange={(value) => list.setFilter("head_office", value)}
          options={[
            ["", "Both"],
            ["false", "Only vessel lines"],
            ["true", "Only head office lines"],
          ]}
        />
        <Choice
          id="line-source"
          label="Source"
          value={filters.source}
          onChange={(value) => list.setFilter("source", value)}
          options={[
            ["", "All sources"],
            ["generated", "Generated (simulated data)"],
            ["manual", "Entered by hand"],
          ]}
        />
      </form>

      {lines.isPending && <LoadingState label="Loading the ledger" />}
      {lines.isError && <ErrorState error={lines.error} onRetry={() => void lines.refetch()} />}
      {lines.data && lines.data.total === 0 && (
        <EmptyState title="No cost lines match these filters" />
      )}
      {lines.data && lines.data.total > 0 && (
        <div className="rounded-lg border border-ocean-800 bg-navy-900">
          <div className="overflow-x-auto">
            <table className="w-full whitespace-nowrap text-sm">
              <caption className="sr-only">Cost ledger, sortable</caption>
              <thead className="text-xs text-ink-muted">
                <tr>
                  <SortHeader
                    field="incurred_on"
                    label="Day"
                    sort={list.sort}
                    onSort={list.setSort}
                  />
                  <th scope="col" className="px-3 py-2 text-left font-medium">
                    Vessel
                  </th>
                  <SortHeader
                    field="category_code"
                    label="Category"
                    sort={list.sort}
                    onSort={list.setSort}
                  />
                  <SortHeader
                    field="cost_center"
                    label="Cost center"
                    sort={list.sort}
                    onSort={list.setSort}
                  />
                  <SortHeader
                    field="amount"
                    label="Amount USD"
                    sort={list.sort}
                    onSort={list.setSort}
                    align="right"
                  />
                  <th scope="col" className="px-3 py-2 text-left font-medium">
                    Description
                  </th>
                  <th scope="col" className="px-3 py-2 text-left font-medium">
                    From
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-ocean-800/60 text-ink">
                {lines.data.items.map((line, index) => (
                  <tr key={`${line.incurred_on}-${index}`}>
                    <th scope="row" className="px-3 py-2 text-left font-normal">
                      {formatDate(line.incurred_on)}
                    </th>
                    <td className="px-3 py-2">
                      {line.vessel_code ? (
                        <Link to={`/fleet/${line.vessel_code}`} className={`${LINK} font-mono`}>
                          {line.vessel_code}
                        </Link>
                      ) : (
                        <span className="text-ink-muted">Head office</span>
                      )}
                    </td>
                    <td className="px-3 py-2 text-ink-muted">
                      {COST_CATEGORIES[line.category_code]}
                    </td>
                    <td className="px-3 py-2 font-mono text-ink-muted">{line.cost_center}</td>
                    <td className="px-3 py-2 text-right font-mono">{formatDecimal(line.amount)}</td>
                    <td
                      className="max-w-xs truncate px-3 py-2 text-ink-muted"
                      title={line.description ?? undefined}
                    >
                      {line.description ?? "—"}
                    </td>
                    <td className="px-3 py-2 text-ink-muted">
                      {line.maintenance_order_code ? (
                        <Link
                          to={`/maintenance/orders/${line.maintenance_order_code}`}
                          className={`${LINK} font-mono`}
                        >
                          {line.maintenance_order_code}
                        </Link>
                      ) : line.from_fuel_record ? (
                        "Fuel record"
                      ) : (
                        "—"
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="border-t border-ocean-800">
            <Pagination
              page={list.page}
              pageSize={PAGE_SIZE}
              total={lines.data.total}
              onPage={list.setPage}
            />
          </div>
        </div>
      )}
    </section>
  );
}
