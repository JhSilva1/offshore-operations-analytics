import { Download } from "lucide-react";
import { Link } from "react-router";

import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { Pagination } from "../../components/ui/Pagination.tsx";
import { SearchField } from "../../components/ui/SearchField.tsx";
import { StatusBadge } from "../../components/ui/StatusBadge.tsx";
import { EmptyState, ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { BUTTON_SECONDARY, FIELD, LINK } from "../../components/ui/styles.ts";
import { API_BASE } from "../../lib/api.ts";
import { formatDateTimeUtc } from "../../lib/dates.ts";
import { toQuery, useListParams } from "../../lib/useListParams.ts";
import { hasPermission, useSession } from "../auth/session.ts";
import { useVesselOptions } from "../equipment/api.ts";
import { PAGE_SIZE, useHseEvents } from "./api.ts";
import { HseTabs } from "./HseTabs.tsx";
import { EVENT_TYPES, SEVERITIES } from "./model.ts";

const FILTERS = [
  "search",
  "event_type",
  "severity",
  "status",
  "vessel_code",
  "start",
  "end",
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

export function HseEventsPage() {
  const { data: user } = useSession();
  const list = useListParams(FILTERS, "-occurred_at");
  const { filters } = list;
  const vessels = useVesselOptions();
  const filterQuery = toQuery({ ...filters, sort: list.sort });
  const events = useHseEvents(
    `${filterQuery}&${toQuery({ page: list.page, page_size: PAGE_SIZE })}`,
  );
  const backwards = Boolean(filters.start && filters.end && filters.end < filters.start);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Health, safety and environment"
        description="Every event reported on board, latest first. Simulated records."
        actions={
          hasPermission(user, "reports:export") && (
            <a
              href={`${API_BASE}/hse/events/export.csv?${filterQuery}`}
              className={BUTTON_SECONDARY}
            >
              <Download aria-hidden="true" className="size-4" />
              Export CSV
            </a>
          )
        }
      />
      <HseTabs />

      <form
        role="search"
        aria-label="Filter HSE events"
        onSubmit={(event) => event.preventDefault()}
        className="grid grid-cols-1 gap-3 rounded-lg border border-ocean-800 bg-navy-900 px-4 py-3 sm:grid-cols-2 lg:grid-cols-7"
      >
        <SearchField
          id="hse-search"
          label="Text or code"
          value={filters.search}
          onSearch={(text) => list.setFilter("search", text)}
        />
        <Choice
          id="hse-type"
          label="Type"
          all="All types"
          value={filters.event_type}
          onChange={(value) => list.setFilter("event_type", value)}
          options={Object.entries(EVENT_TYPES)}
        />
        <Choice
          id="hse-severity"
          label="Severity"
          all="All severities"
          value={filters.severity}
          onChange={(value) => list.setFilter("severity", value)}
          options={Object.entries(SEVERITIES).map(([code, { label }]) => [code, label])}
        />
        <Choice
          id="hse-status"
          label="Investigation"
          all="All"
          value={filters.status}
          onChange={(value) => list.setFilter("status", value)}
          options={[
            ["open", "Open"],
            ["closed", "Closed"],
          ]}
        />
        <Choice
          id="hse-vessel"
          label="Vessel"
          all="All vessels"
          value={filters.vessel_code}
          onChange={(value) => list.setFilter("vessel_code", value)}
          options={(vessels.data?.items ?? []).map((v) => [v.code, `${v.code} · ${v.name}`])}
        />
        {(["start", "end"] as const).map((key) => (
          <div key={key}>
            <label htmlFor={`hse-${key}`} className="text-xs text-ink-muted">
              {key === "start" ? "From" : "To (included)"}
            </label>
            <input
              id={`hse-${key}`}
              type="date"
              value={filters[key]}
              onChange={(event) => list.setFilter(key, event.target.value)}
              className={FIELD}
            />
          </div>
        ))}
        {backwards && (
          <p role="alert" className="text-sm text-critical sm:col-span-2 lg:col-span-7">
            The end date is before the start date.
          </p>
        )}
      </form>

      {!backwards && events.isPending && <LoadingState label="Loading HSE events" />}
      {!backwards && events.isError && (
        <ErrorState error={events.error} onRetry={() => void events.refetch()} />
      )}
      {!backwards && events.data && events.data.total === 0 && (
        <EmptyState title="No event matches these filters" />
      )}
      {!backwards && events.data && events.data.total > 0 && (
        <section aria-label="HSE events" className="rounded-lg border border-ocean-800 bg-navy-900">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <caption className="sr-only">HSE events, latest first</caption>
              <thead className="text-xs text-ink-muted">
                <tr>
                  {["Event", "When (UTC)", "Vessel", "Type", "Severity", "Investigation"].map(
                    (h) => (
                      <th
                        key={h}
                        scope="col"
                        className="whitespace-nowrap px-3 py-2 text-left font-medium"
                      >
                        {h}
                      </th>
                    ),
                  )}
                </tr>
              </thead>
              <tbody className="divide-y divide-ocean-800/60 align-top text-ink">
                {events.data.items.map((e) => (
                  <tr key={e.code}>
                    <th scope="row" className="max-w-md px-3 py-2 text-left font-normal">
                      <span className="font-mono text-xs text-ink-muted">{e.code}</span>
                      <span className="block">{e.title}</span>
                      {(e.mission_code || e.equipment_code) && (
                        <span className="flex gap-3 text-xs">
                          {e.mission_code && (
                            <Link
                              to={`/missions/${e.mission_code}`}
                              className={`${LINK} font-mono`}
                            >
                              {e.mission_code}
                            </Link>
                          )}
                          {e.equipment_code && (
                            <Link
                              to={`/equipment/${e.equipment_code}`}
                              className={`${LINK} font-mono`}
                            >
                              {e.equipment_code}
                            </Link>
                          )}
                        </span>
                      )}
                    </th>
                    <td className="whitespace-nowrap px-3 py-2">
                      {formatDateTimeUtc(e.occurred_at)}
                    </td>
                    <td className="whitespace-nowrap px-3 py-2">
                      <Link to={`/fleet/${e.vessel_code}`} className={`${LINK} font-mono`}>
                        {e.vessel_code}
                      </Link>
                    </td>
                    <td className="whitespace-nowrap px-3 py-2">
                      {EVENT_TYPES[e.event_type]}
                      {e.lost_days !== null && (
                        <span className="block text-xs text-ink-muted">
                          {e.lost_days} days lost
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-2">
                      <StatusBadge {...SEVERITIES[e.severity]} />
                    </td>
                    <td className="whitespace-nowrap px-3 py-2">
                      {e.status === "open" ? (
                        <span className="text-warn">Open</span>
                      ) : (
                        <span className="text-ink-muted">
                          Closed {formatDateTimeUtc(e.closed_at)}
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
              total={events.data.total}
              onPage={list.setPage}
            />
          </div>
        </section>
      )}
    </div>
  );
}
