import { Download, Plus, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router";

import { fieldAria } from "../../components/ui/Field.tsx";
import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { Pagination } from "../../components/ui/Pagination.tsx";
import { SortHeader } from "../../components/ui/SortHeader.tsx";
import { StatusBadge } from "../../components/ui/StatusBadge.tsx";
import { EmptyState, ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { BUTTON_PRIMARY, BUTTON_SECONDARY, FIELD, LINK } from "../../components/ui/styles.ts";
import { API_BASE } from "../../lib/api.ts";
import { useDebounced } from "../../lib/useDebounced.ts";
import { toQuery, useListParams } from "../../lib/useListParams.ts";
import { hasPermission, useSession } from "../auth/session.ts";
import { formatDecimal } from "../dashboard/format.ts";
import { PAGE_SIZE, useVessels } from "./api.ts";
import { VESSEL_STATUSES, VESSEL_TYPES } from "./model.ts";

const FILTERS = ["search", "vessel_type", "status"] as const;

export function FleetListPage() {
  const { data: user } = useSession();
  const list = useListParams(FILTERS, "code");
  const [typed, setTyped] = useState(list.filters.search);
  const search = useDebounced(typed);
  const { setFilter } = list;
  // Send the search once typing has settled (and not a stale value right after "Clear filters").
  useEffect(() => {
    if (search === typed && search !== list.filters.search) setFilter("search", search);
  }, [search, typed, list.filters.search, setFilter]);

  const filterQuery = toQuery({
    search: list.filters.search,
    vessel_type: list.filters.vessel_type,
    status: list.filters.status,
    sort: list.sort,
  });
  const vessels = useVessels(
    `${filterQuery}&${toQuery({ page: list.page, page_size: PAGE_SIZE })}`,
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Fleet"
        description="Every simulated vessel, its type and status. Open a vessel for its equipment, maintenance and current mission."
        actions={
          <>
            {hasPermission(user, "reports:export") && (
              <a
                href={`${API_BASE}/vessels/export.csv?${filterQuery}`}
                className={BUTTON_SECONDARY}
              >
                <Download aria-hidden="true" className="size-4" />
                Export CSV
              </a>
            )}
            {hasPermission(user, "vessels:write") && (
              <Link to="/fleet/new" className={BUTTON_PRIMARY}>
                <Plus aria-hidden="true" className="size-4" />
                New vessel
              </Link>
            )}
          </>
        }
      />

      <form
        role="search"
        aria-label="Filter vessels"
        onSubmit={(event) => event.preventDefault()}
        className="grid grid-cols-1 gap-3 rounded-lg border border-ocean-800 bg-navy-900 px-4 py-3 sm:grid-cols-3"
      >
        <div>
          <label htmlFor="vessel-search" className="text-xs text-ink-muted">
            Code or name
          </label>
          <div className="relative">
            <Search
              aria-hidden="true"
              className="pointer-events-none absolute left-2.5 top-1/2 mt-0.5 size-4 -translate-y-1/2 text-ink-muted"
            />
            <input
              {...fieldAria("vessel-search")}
              type="search"
              value={typed}
              onChange={(event) => setTyped(event.target.value)}
              className={`${FIELD} pl-8`}
            />
          </div>
        </div>
        <div>
          <label htmlFor="vessel-type" className="text-xs text-ink-muted">
            Type
          </label>
          <select
            id="vessel-type"
            value={list.filters.vessel_type}
            onChange={(event) => list.setFilter("vessel_type", event.target.value)}
            className={FIELD}
          >
            <option value="">All types</option>
            {Object.entries(VESSEL_TYPES).map(([code, name]) => (
              <option key={code} value={code}>
                {code} · {name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="vessel-status" className="text-xs text-ink-muted">
            Status
          </label>
          <select
            id="vessel-status"
            value={list.filters.status}
            onChange={(event) => list.setFilter("status", event.target.value)}
            className={FIELD}
          >
            <option value="">All statuses</option>
            {Object.entries(VESSEL_STATUSES).map(([code, { label }]) => (
              <option key={code} value={code}>
                {label}
              </option>
            ))}
          </select>
        </div>
      </form>

      {vessels.isPending && <LoadingState label="Loading vessels" />}
      {vessels.isError && (
        <ErrorState error={vessels.error} onRetry={() => void vessels.refetch()} />
      )}
      {vessels.data && vessels.data.total === 0 && (
        <EmptyState
          title="No vessel matches these filters"
          action={
            <button
              type="button"
              onClick={() => {
                setTyped("");
                list.clear();
              }}
              className={BUTTON_SECONDARY}
            >
              Clear filters
            </button>
          }
        />
      )}
      {vessels.data && vessels.data.total > 0 && (
        <section aria-label="Vessels" className="rounded-lg border border-ocean-800 bg-navy-900">
          <div className="overflow-x-auto">
            <table className="w-full whitespace-nowrap text-sm">
              <caption className="sr-only">Vessels, sortable</caption>
              <thead className="text-xs text-ink-muted">
                <tr>
                  <SortHeader field="code" label="Vessel" sort={list.sort} onSort={list.setSort} />
                  <th scope="col" className="px-3 py-2 text-left font-medium">
                    Type
                  </th>
                  <SortHeader
                    field="status"
                    label="Status"
                    sort={list.sort}
                    onSort={list.setSort}
                  />
                  <SortHeader
                    field="build_year"
                    label="Built"
                    sort={list.sort}
                    onSort={list.setSort}
                    align="right"
                  />
                  <SortHeader
                    field="deadweight_t"
                    label="Deadweight t"
                    sort={list.sort}
                    onSort={list.setSort}
                    align="right"
                  />
                  <th scope="col" className="px-3 py-2 text-right font-medium">
                    Crew
                  </th>
                  <th scope="col" className="px-3 py-2 text-left font-medium">
                    Home port
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-ocean-800/60 text-ink">
                {vessels.data.items.map((vessel) => (
                  <tr key={vessel.code}>
                    <th scope="row" className="px-3 py-2 text-left font-normal">
                      <Link to={`/fleet/${vessel.code}`} className={`${LINK} font-mono`}>
                        {vessel.code}
                      </Link>
                      <span className="ml-2 text-ink-muted">{vessel.name}</span>
                    </th>
                    <td className="px-3 py-2 text-ink-muted">{vessel.vessel_type}</td>
                    <td className="px-3 py-2">
                      <StatusBadge {...VESSEL_STATUSES[vessel.status]} />
                    </td>
                    <td className="px-3 py-2 text-right font-mono">{vessel.build_year}</td>
                    <td className="px-3 py-2 text-right font-mono">
                      {formatDecimal(vessel.deadweight_t)}
                    </td>
                    <td className="px-3 py-2 text-right font-mono">{vessel.crew_capacity}</td>
                    <td className="px-3 py-2 text-ink-muted">{vessel.home_port}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="border-t border-ocean-800">
            <Pagination
              page={list.page}
              pageSize={PAGE_SIZE}
              total={vessels.data.total}
              onPage={list.setPage}
            />
          </div>
        </section>
      )}
    </div>
  );
}
