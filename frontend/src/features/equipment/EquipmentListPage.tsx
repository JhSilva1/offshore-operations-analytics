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
import { formatDecimal } from "../dashboard/format.ts";
import { PAGE_SIZE, useEquipmentList, useVesselOptions } from "./api.ts";
import { CRITICALITIES, EQUIPMENT_STATUSES, EQUIPMENT_TYPES } from "./model.ts";

const FILTERS = ["search", "vessel_code", "equipment_type", "status", "criticality"] as const;

function Select({
  id,
  label,
  value,
  onChange,
  options,
  all,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: [string, string][];
  all: string;
}) {
  return (
    <div>
      <label htmlFor={id} className="text-xs text-ink-muted">
        {label}
      </label>
      <select id={id} value={value} onChange={(e) => onChange(e.target.value)} className={FIELD}>
        <option value="">{all}</option>
        {options.map(([code, text]) => (
          <option key={code} value={code}>
            {text}
          </option>
        ))}
      </select>
    </div>
  );
}

export function EquipmentListPage() {
  const { data: user } = useSession();
  const list = useListParams(FILTERS, "code");
  const vessels = useVesselOptions();
  const filterQuery = toQuery({ ...list.filters, sort: list.sort });
  const equipment = useEquipmentList(
    `${filterQuery}&${toQuery({ page: list.page, page_size: PAGE_SIZE })}`,
  );
  const now = Date.now();

  return (
    <div className="space-y-6">
      <PageHeader
        title="Equipment"
        description="Engines, generators, pumps and other machinery on each vessel, with their status and next maintenance."
        actions={
          hasPermission(user, "reports:export") && (
            <a
              href={`${API_BASE}/equipment/export.csv?${filterQuery}`}
              className={BUTTON_SECONDARY}
            >
              <Download aria-hidden="true" className="size-4" />
              Export CSV
            </a>
          )
        }
      />

      <form
        role="search"
        aria-label="Filter equipment"
        onSubmit={(event) => event.preventDefault()}
        className="grid grid-cols-1 gap-3 rounded-lg border border-ocean-800 bg-navy-900 px-4 py-3 sm:grid-cols-2 lg:grid-cols-5"
      >
        <SearchField
          id="equipment-search"
          label="Code or name"
          value={list.filters.search}
          onSearch={(text) => list.setFilter("search", text)}
        />
        <Select
          id="equipment-vessel"
          label="Vessel"
          all="All vessels"
          value={list.filters.vessel_code}
          onChange={(value) => list.setFilter("vessel_code", value)}
          options={(vessels.data?.items ?? []).map((v) => [v.code, `${v.code} · ${v.name}`])}
        />
        <Select
          id="equipment-type"
          label="Type"
          all="All types"
          value={list.filters.equipment_type}
          onChange={(value) => list.setFilter("equipment_type", value)}
          options={Object.entries(EQUIPMENT_TYPES)}
        />
        <Select
          id="equipment-status"
          label="Status"
          all="All statuses"
          value={list.filters.status}
          onChange={(value) => list.setFilter("status", value)}
          options={Object.entries(EQUIPMENT_STATUSES).map(([code, { label }]) => [code, label])}
        />
        <Select
          id="equipment-criticality"
          label="Criticality"
          all="All levels"
          value={list.filters.criticality}
          onChange={(value) => list.setFilter("criticality", value)}
          options={Object.entries(CRITICALITIES)}
        />
      </form>

      {equipment.isPending && <LoadingState label="Loading equipment" />}
      {equipment.isError && (
        <ErrorState error={equipment.error} onRetry={() => void equipment.refetch()} />
      )}
      {equipment.data && equipment.data.total === 0 && (
        <EmptyState
          title="No equipment matches these filters"
          action={
            <button type="button" onClick={list.clear} className={BUTTON_SECONDARY}>
              Clear filters
            </button>
          }
        />
      )}
      {equipment.data && equipment.data.total > 0 && (
        <section aria-label="Equipment" className="rounded-lg border border-ocean-800 bg-navy-900">
          <div className="overflow-x-auto">
            <table className="w-full whitespace-nowrap text-sm">
              <caption className="sr-only">Equipment, sortable</caption>
              <thead className="text-xs text-ink-muted">
                <tr>
                  <SortHeader
                    field="code"
                    label="Equipment"
                    sort={list.sort}
                    onSort={list.setSort}
                  />
                  <th scope="col" className="px-3 py-2 text-left font-medium">
                    Vessel
                  </th>
                  <th scope="col" className="px-3 py-2 text-left font-medium">
                    Type
                  </th>
                  <SortHeader
                    field="criticality"
                    label="Criticality"
                    sort={list.sort}
                    onSort={list.setSort}
                  />
                  <SortHeader
                    field="status"
                    label="Status"
                    sort={list.sort}
                    onSort={list.setSort}
                  />
                  <SortHeader
                    field="operating_hours"
                    label="Hours run"
                    sort={list.sort}
                    onSort={list.setSort}
                    align="right"
                  />
                  <SortHeader
                    field="next_maintenance_due_at"
                    label="Next maintenance"
                    sort={list.sort}
                    onSort={list.setSort}
                  />
                </tr>
              </thead>
              <tbody className="divide-y divide-ocean-800/60 text-ink">
                {equipment.data.items.map((item) => {
                  const due = item.next_maintenance_due_at;
                  const overdue = due !== null && new Date(due).getTime() < now;
                  return (
                    <tr key={item.code}>
                      <th scope="row" className="px-3 py-2 text-left font-normal">
                        <Link to={`/equipment/${item.code}`} className={`${LINK} font-mono`}>
                          {item.code}
                        </Link>
                        <span className="ml-2 text-ink-muted">{item.name}</span>
                      </th>
                      <td className="px-3 py-2">
                        <Link to={`/fleet/${item.vessel_code}`} className={`${LINK} font-mono`}>
                          {item.vessel_code}
                        </Link>
                      </td>
                      <td className="px-3 py-2 text-ink-muted">
                        {EQUIPMENT_TYPES[item.equipment_type]}
                      </td>
                      <td className="px-3 py-2">{CRITICALITIES[item.criticality]}</td>
                      <td className="px-3 py-2">
                        <StatusBadge {...EQUIPMENT_STATUSES[item.status]} />
                      </td>
                      <td className="px-3 py-2 text-right font-mono">
                        {formatDecimal(item.operating_hours)}
                      </td>
                      <td className="px-3 py-2">
                        {formatDate(due)}
                        {overdue && (
                          <span className="ml-2 rounded bg-warn/10 px-1.5 py-0.5 text-xs text-warn">
                            Past due
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <div className="border-t border-ocean-800">
            <Pagination
              page={list.page}
              pageSize={PAGE_SIZE}
              total={equipment.data.total}
              onPage={list.setPage}
            />
          </div>
        </section>
      )}
    </div>
  );
}
