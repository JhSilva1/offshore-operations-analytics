import { Download } from "lucide-react";
import { Link } from "react-router";

import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { Pagination } from "../../components/ui/Pagination.tsx";
import { SearchField } from "../../components/ui/SearchField.tsx";
import { SortHeader } from "../../components/ui/SortHeader.tsx";
import { StatusBadge } from "../../components/ui/StatusBadge.tsx";
import { EmptyState, ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { BUTTON_SECONDARY, FIELD, LINK } from "../../components/ui/styles.ts";
import { API_BASE } from "../../lib/api.ts";
import { formatDate } from "../../lib/dates.ts";
import { toQuery, useListParams } from "../../lib/useListParams.ts";
import { hasPermission, useSession } from "../auth/session.ts";
import { useVesselOptions } from "../equipment/api.ts";
import { PAGE_SIZE, useMissions } from "./api.ts";
import { MissionsTabs } from "./MissionsTabs.tsx";
import { MISSION_STATUSES, MISSION_TYPES, formatDelay } from "./model.ts";

const FILTERS = [
  "search",
  "vessel_code",
  "mission_type",
  "status",
  "start_from",
  "start_to",
] as const;

function Choice(props: {
  id: string;
  label: string;
  all: string;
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
        onChange={(event) => props.onChange(event.target.value)}
        className={FIELD}
      >
        <option value="">{props.all}</option>
        {props.options.map(([value, text]) => (
          <option key={value} value={value}>
            {text}
          </option>
        ))}
      </select>
    </div>
  );
}

function DateFilter(props: {
  id: string;
  label: string;
  value: string;
  onChange: (v: string) => void;
}) {
  return (
    <div>
      <label htmlFor={props.id} className="text-xs text-ink-muted">
        {props.label}
      </label>
      <input
        id={props.id}
        type="date"
        value={props.value}
        onChange={(event) => props.onChange(event.target.value)}
        className={FIELD}
      />
    </div>
  );
}

export function MissionsListPage() {
  const { data: user } = useSession();
  const list = useListParams(FILTERS, "-planned_start");
  const vessels = useVesselOptions();
  const { filters } = list;
  const filterQuery = toQuery({ ...filters, sort: list.sort });
  const missions = useMissions(
    `${filterQuery}&${toQuery({ page: list.page, page_size: PAGE_SIZE })}`,
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Missions"
        description="Jobs done by the simulated fleet: where each vessel went, when, and whether it finished on plan."
        actions={
          hasPermission(user, "reports:export") && (
            <a href={`${API_BASE}/missions/export.csv?${filterQuery}`} className={BUTTON_SECONDARY}>
              <Download aria-hidden="true" className="size-4" />
              Export CSV
            </a>
          )
        }
      />
      <MissionsTabs />

      <form
        role="search"
        aria-label="Filter missions"
        onSubmit={(event) => event.preventDefault()}
        className="grid grid-cols-1 gap-3 rounded-lg border border-ocean-800 bg-navy-900 px-4 py-3 sm:grid-cols-2 lg:grid-cols-6"
      >
        <SearchField
          id="mission-search"
          label="Code, origin or destination"
          value={filters.search}
          onSearch={(text) => list.setFilter("search", text)}
        />
        <Choice
          id="mission-vessel"
          label="Vessel"
          all="All vessels"
          value={filters.vessel_code}
          onChange={(value) => list.setFilter("vessel_code", value)}
          options={(vessels.data?.items ?? []).map((v) => [v.code, `${v.code} · ${v.name}`])}
        />
        <Choice
          id="mission-type"
          label="Type"
          all="All types"
          value={filters.mission_type}
          onChange={(value) => list.setFilter("mission_type", value)}
          options={Object.entries(MISSION_TYPES)}
        />
        <Choice
          id="mission-status"
          label="Status"
          all="All statuses"
          value={filters.status}
          onChange={(value) => list.setFilter("status", value)}
          options={Object.entries(MISSION_STATUSES).map(([code, { label }]) => [code, label])}
        />
        <DateFilter
          id="start-from"
          label="Planned start from"
          value={filters.start_from}
          onChange={(value) => list.setFilter("start_from", value)}
        />
        <DateFilter
          id="start-to"
          label="Planned start before"
          value={filters.start_to}
          onChange={(value) => list.setFilter("start_to", value)}
        />
      </form>

      {missions.isPending && <LoadingState label="Loading missions" />}
      {missions.isError && (
        <ErrorState error={missions.error} onRetry={() => void missions.refetch()} />
      )}
      {missions.data && missions.data.total === 0 && (
        <EmptyState
          title={list.isFiltered ? "No mission matches these filters" : "No missions yet"}
          action={
            list.isFiltered && (
              <button type="button" onClick={list.clear} className={BUTTON_SECONDARY}>
                Clear filters
              </button>
            )
          }
        />
      )}
      {missions.data && missions.data.total > 0 && (
        <section aria-label="Missions" className="rounded-lg border border-ocean-800 bg-navy-900">
          <div className="overflow-x-auto">
            <table className="w-full whitespace-nowrap text-sm">
              <caption className="sr-only">Missions, sortable</caption>
              <thead className="text-xs text-ink-muted">
                <tr>
                  <SortHeader field="code" label="Mission" sort={list.sort} onSort={list.setSort} />
                  <th scope="col" className="px-3 py-2 text-left font-medium">
                    Vessel
                  </th>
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
                    field="planned_start"
                    label="Planned start"
                    sort={list.sort}
                    onSort={list.setSort}
                  />
                  <SortHeader
                    field="planned_end"
                    label="Planned end"
                    sort={list.sort}
                    onSort={list.setSort}
                  />
                  <SortHeader
                    field="actual_end"
                    label="Ended"
                    sort={list.sort}
                    onSort={list.setSort}
                  />
                </tr>
              </thead>
              <tbody className="divide-y divide-ocean-800/60 text-ink">
                {missions.data.items.map((mission) => (
                  <tr key={mission.code}>
                    <th scope="row" className="max-w-md px-3 py-2 text-left font-normal">
                      <Link to={`/missions/${mission.code}`} className={`${LINK} font-mono`}>
                        {mission.code}
                      </Link>
                      <span
                        title={`${mission.origin} → ${mission.destination}`}
                        className="ml-2 inline-block max-w-56 truncate align-bottom text-ink-muted"
                      >
                        {mission.destination}
                      </span>
                    </th>
                    <td className="px-3 py-2">
                      <Link to={`/fleet/${mission.vessel_code}`} className={`${LINK} font-mono`}>
                        {mission.vessel_code}
                      </Link>
                    </td>
                    <td className="px-3 py-2 text-ink-muted">
                      {MISSION_TYPES[mission.mission_type]}
                    </td>
                    <td className="px-3 py-2">
                      <StatusBadge {...MISSION_STATUSES[mission.status]} />
                    </td>
                    <td className="px-3 py-2">{formatDate(mission.planned_start)}</td>
                    <td className="px-3 py-2">{formatDate(mission.planned_end)}</td>
                    <td className="px-3 py-2">
                      {formatDate(mission.actual_end)}
                      {mission.late && (
                        <span className="ml-2 rounded bg-warn/10 px-1.5 py-0.5 text-xs text-warn">
                          {formatDelay(mission.delay_hours)} late
                        </span>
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
              total={missions.data.total}
              onPage={list.setPage}
            />
          </div>
        </section>
      )}
    </div>
  );
}
