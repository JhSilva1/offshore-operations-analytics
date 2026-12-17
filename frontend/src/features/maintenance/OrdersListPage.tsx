import { Download, Plus, X } from "lucide-react";
import { Link } from "react-router";

import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { Pagination } from "../../components/ui/Pagination.tsx";
import { SearchField } from "../../components/ui/SearchField.tsx";
import { SortHeader } from "../../components/ui/SortHeader.tsx";
import { StatusBadge } from "../../components/ui/StatusBadge.tsx";
import { EmptyState, ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { BUTTON_PRIMARY, BUTTON_SECONDARY, FIELD, LINK } from "../../components/ui/styles.ts";
import { API_BASE } from "../../lib/api.ts";
import { formatDate } from "../../lib/dates.ts";
import { toQuery, useListParams } from "../../lib/useListParams.ts";
import { hasPermission, useSession } from "../auth/session.ts";
import { useVesselOptions } from "../equipment/api.ts";
import { PAGE_SIZE, useOrders } from "./api.ts";
import { MaintenanceTabs } from "./MaintenanceTabs.tsx";
import { MAINTENANCE_TYPES, ORDER_STATUSES, PRIORITIES } from "./model.ts";

const FILTERS = [
  "search",
  "vessel_code",
  "equipment_code",
  "maintenance_type",
  "status",
  "priority",
  "overdue",
  "opened_from",
  "opened_to",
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

export function OrdersListPage() {
  const { data: user } = useSession();
  const list = useListParams(FILTERS, "-opened_at");
  const vessels = useVesselOptions();
  const { filters } = list;
  const filterQuery = toQuery({ ...filters, sort: list.sort });
  const orders = useOrders(`${filterQuery}&${toQuery({ page: list.page, page_size: PAGE_SIZE })}`);
  const canWrite = hasPermission(user, "maintenance:write");
  const newOrder = filters.equipment_code
    ? `/maintenance/new?equipment_code=${filters.equipment_code}`
    : "/maintenance/new";

  return (
    <div className="space-y-6">
      <PageHeader
        title="Maintenance"
        description="Work orders on the equipment: what is open, what is late, and what was done."
        actions={
          <>
            {hasPermission(user, "reports:export") && (
              <a
                href={`${API_BASE}/maintenance/orders/export.csv?${filterQuery}`}
                className={BUTTON_SECONDARY}
              >
                <Download aria-hidden="true" className="size-4" />
                Export CSV
              </a>
            )}
            {canWrite && (
              <Link to={newOrder} className={BUTTON_PRIMARY}>
                <Plus aria-hidden="true" className="size-4" />
                New order
              </Link>
            )}
          </>
        }
      />
      <MaintenanceTabs />

      <form
        role="search"
        aria-label="Filter orders"
        onSubmit={(event) => event.preventDefault()}
        className="space-y-3 rounded-lg border border-ocean-800 bg-navy-900 px-4 py-3"
      >
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <SearchField
            id="order-search"
            label="Code or title"
            value={filters.search}
            onSearch={(text) => list.setFilter("search", text)}
          />
          <Choice
            id="order-vessel"
            label="Vessel"
            all="All vessels"
            value={filters.vessel_code}
            onChange={(value) => list.setFilter("vessel_code", value)}
            options={(vessels.data?.items ?? []).map((v) => [v.code, `${v.code} · ${v.name}`])}
          />
          <Choice
            id="order-type"
            label="Type"
            all="All types"
            value={filters.maintenance_type}
            onChange={(value) => list.setFilter("maintenance_type", value)}
            options={Object.entries(MAINTENANCE_TYPES)}
          />
          <Choice
            id="order-status"
            label="Status"
            all="All statuses"
            value={filters.status}
            onChange={(value) => list.setFilter("status", value)}
            options={Object.entries(ORDER_STATUSES).map(([code, { label }]) => [code, label])}
          />
          <Choice
            id="order-priority"
            label="Priority"
            all="All priorities"
            value={filters.priority}
            onChange={(value) => list.setFilter("priority", value)}
            options={Object.entries(PRIORITIES)}
          />
        </div>
        <div className="flex flex-wrap items-end gap-4">
          <div>
            <label htmlFor="opened-from" className="text-xs text-ink-muted">
              Opened from
            </label>
            <input
              id="opened-from"
              type="date"
              value={filters.opened_from}
              onChange={(event) => list.setFilter("opened_from", event.target.value)}
              className={FIELD}
            />
          </div>
          <div>
            <label htmlFor="opened-to" className="text-xs text-ink-muted">
              Opened before
            </label>
            <input
              id="opened-to"
              type="date"
              value={filters.opened_to}
              onChange={(event) => list.setFilter("opened_to", event.target.value)}
              className={FIELD}
            />
          </div>
          <label className="flex items-center gap-2 pb-2 text-sm text-ink">
            <input
              type="checkbox"
              checked={filters.overdue === "true"}
              onChange={(event) => list.setFilter("overdue", event.target.checked ? "true" : "")}
              className="size-4 accent-accent"
            />
            Only overdue
          </label>
          {filters.equipment_code && (
            <span className="mb-1.5 inline-flex items-center gap-2 rounded-full border border-ocean-800 px-3 py-1 text-sm text-ink">
              Equipment <span className="font-mono">{filters.equipment_code}</span>
              <button
                type="button"
                aria-label={`Remove the equipment filter ${filters.equipment_code}`}
                onClick={() => list.setFilter("equipment_code", "")}
                className="text-ink-muted hover:text-ink"
              >
                <X aria-hidden="true" className="size-4" />
              </button>
            </span>
          )}
        </div>
      </form>

      {orders.isPending && <LoadingState label="Loading orders" />}
      {orders.isError && <ErrorState error={orders.error} onRetry={() => void orders.refetch()} />}
      {orders.data && orders.data.total === 0 && (
        <EmptyState
          title={list.isFiltered ? "No order matches these filters" : "No maintenance orders yet"}
          action={
            list.isFiltered && (
              <button type="button" onClick={list.clear} className={BUTTON_SECONDARY}>
                Clear filters
              </button>
            )
          }
        />
      )}
      {orders.data && orders.data.total > 0 && (
        <section aria-label="Orders" className="rounded-lg border border-ocean-800 bg-navy-900">
          <div className="overflow-x-auto">
            <table className="w-full whitespace-nowrap text-sm">
              <caption className="sr-only">Maintenance orders, sortable</caption>
              <thead className="text-xs text-ink-muted">
                <tr>
                  <SortHeader field="code" label="Order" sort={list.sort} onSort={list.setSort} />
                  <th scope="col" className="px-3 py-2 text-left font-medium">
                    Equipment
                  </th>
                  <th scope="col" className="px-3 py-2 text-left font-medium">
                    Type
                  </th>
                  <SortHeader
                    field="priority"
                    label="Priority"
                    sort={list.sort}
                    onSort={list.setSort}
                  />
                  <SortHeader
                    field="status"
                    label="Status"
                    sort={list.sort}
                    onSort={list.setSort}
                  />
                  <SortHeader field="due_date" label="Due" sort={list.sort} onSort={list.setSort} />
                  <SortHeader
                    field="opened_at"
                    label="Opened"
                    sort={list.sort}
                    onSort={list.setSort}
                  />
                </tr>
              </thead>
              <tbody className="divide-y divide-ocean-800/60 text-ink">
                {orders.data.items.map((order) => (
                  <tr key={order.code}>
                    <th scope="row" className="max-w-md px-3 py-2 text-left font-normal">
                      <Link
                        to={`/maintenance/orders/${order.code}`}
                        className={`${LINK} font-mono`}
                      >
                        {order.code}
                      </Link>
                      <span
                        title={order.title}
                        className="ml-2 inline-block max-w-56 truncate align-bottom text-ink-muted"
                      >
                        {order.title}
                      </span>
                    </th>
                    <td className="px-3 py-2">
                      <Link
                        to={`/equipment/${order.equipment_code}`}
                        className={`${LINK} font-mono`}
                      >
                        {order.equipment_code}
                      </Link>
                    </td>
                    <td className="px-3 py-2 text-ink-muted">
                      {MAINTENANCE_TYPES[order.maintenance_type]}
                    </td>
                    <td className="px-3 py-2">{PRIORITIES[order.priority]}</td>
                    <td className="px-3 py-2">
                      <StatusBadge {...ORDER_STATUSES[order.status]} />
                    </td>
                    <td className="px-3 py-2">
                      {formatDate(order.due_date)}
                      {order.overdue && (
                        <span className="ml-2 rounded bg-warn/10 px-1.5 py-0.5 text-xs text-warn">
                          {order.days_overdue} {order.days_overdue === 1 ? "day" : "days"} late
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-2 text-ink-muted">{formatDate(order.opened_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="border-t border-ocean-800">
            <Pagination
              page={list.page}
              pageSize={PAGE_SIZE}
              total={orders.data.total}
              onPage={list.setPage}
            />
          </div>
        </section>
      )}
    </div>
  );
}
