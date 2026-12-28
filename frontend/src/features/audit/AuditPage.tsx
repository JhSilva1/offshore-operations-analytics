import { Download } from "lucide-react";
import { Link } from "react-router";

import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { Pagination } from "../../components/ui/Pagination.tsx";
import { SearchField } from "../../components/ui/SearchField.tsx";
import { EmptyState, ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { BUTTON_SECONDARY, FIELD, LINK } from "../../components/ui/styles.ts";
import { API_BASE } from "../../lib/api.ts";
import { formatDateTimeUtc } from "../../lib/dates.ts";
import { toQuery, useListParams } from "../../lib/useListParams.ts";
import { hasPermission, useSession } from "../auth/session.ts";
import { PAGE_SIZE, useAuditEntries, useAuditFacets } from "./api.ts";
import type { AuditEntry } from "./api.ts";

const FILTERS = ["user", "action", "entity_type", "start", "end"] as const;

const ACTION_LABELS: Record<string, string> = {
  LOGIN: "Sign-in",
  LOGIN_FAILED: "Failed sign-in",
  LOGOUT: "Sign-out",
  CREATE: "Create",
  UPDATE: "Update",
  DELETE: "Delete",
  EXPORT: "Export",
  AI_QUERY: "Assistant question",
};

const readable = (value: string) => value.replaceAll("_", " ");

/** A link to the page of the entity, where the portal has one. */
function Entity({ entry }: { entry: AuditEntry }) {
  if (!entry.entity_type) return <span className="text-ink-muted">—</span>;
  const label = entry.entity_label;
  const to =
    entry.entity_type === "vessel" && label
      ? `/fleet/${label}`
      : entry.entity_type === "maintenance_order" && label
        ? `/maintenance/orders/${label}`
        : null;
  return (
    <span>
      <span className="text-ink-muted">{readable(entry.entity_type)}</span>{" "}
      {to ? (
        <Link to={to} className={`${LINK} font-mono`}>
          {label}
        </Link>
      ) : (
        label && <span className="font-mono">{label}</span>
      )}
    </span>
  );
}

function Changes({ changes }: { changes: AuditEntry["changes"] }) {
  if (!changes || Object.keys(changes).length === 0)
    return <span className="text-ink-muted">—</span>;
  return (
    <details>
      <summary className="cursor-pointer whitespace-nowrap text-ink-muted hover:text-ink">
        {Object.keys(changes).length} {Object.keys(changes).length === 1 ? "field" : "fields"}
      </summary>
      <pre className="mt-2 max-w-md overflow-x-auto whitespace-pre-wrap rounded bg-navy-950 p-2 text-xs text-ink">
        {JSON.stringify(changes, null, 2)}
      </pre>
    </details>
  );
}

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

/** The audit trail: append-only, read only here, for roles with audit:read. */
export function AuditPage() {
  const { data: user } = useSession();
  const list = useListParams(FILTERS, "-occurred_at");
  const { filters } = list;
  const facets = useAuditFacets();
  const filterQuery = toQuery({ ...filters, sort: list.sort });
  const entries = useAuditEntries(
    `${filterQuery}&${toQuery({ page: list.page, page_size: PAGE_SIZE })}`,
  );
  const backwards = Boolean(filters.start && filters.end && filters.end < filters.start);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Audit log"
        description="Who did what and when: sign-ins, changes, exports and assistant questions. Times in UTC. The log is append-only: the database refuses to change or delete a row."
        actions={
          hasPermission(user, "reports:export") && (
            <a href={`${API_BASE}/audit/export.csv?${filterQuery}`} className={BUTTON_SECONDARY}>
              <Download aria-hidden="true" className="size-4" />
              Export CSV
            </a>
          )
        }
      />

      <form
        role="search"
        aria-label="Filter the audit log"
        onSubmit={(event) => event.preventDefault()}
        className="grid grid-cols-1 gap-3 rounded-lg border border-ocean-800 bg-navy-900 px-4 py-3 sm:grid-cols-2 lg:grid-cols-5"
      >
        <SearchField
          id="audit-user"
          label="User email or name"
          value={filters.user}
          onSearch={(text) => list.setFilter("user", text)}
        />
        <Choice
          id="audit-action"
          label="Action"
          all="All actions"
          value={filters.action}
          onChange={(value) => list.setFilter("action", value)}
          options={(facets.data?.actions ?? []).map((a) => [a, ACTION_LABELS[a] ?? a])}
        />
        <Choice
          id="audit-entity"
          label="Entity"
          all="All entities"
          value={filters.entity_type}
          onChange={(value) => list.setFilter("entity_type", value)}
          options={(facets.data?.entity_types ?? []).map((t) => [t, readable(t)])}
        />
        {(["start", "end"] as const).map((key) => (
          <div key={key}>
            <label htmlFor={`audit-${key}`} className="text-xs text-ink-muted">
              {key === "start" ? "From" : "To (included)"}
            </label>
            <input
              id={`audit-${key}`}
              type="date"
              value={filters[key]}
              onChange={(event) => list.setFilter(key, event.target.value)}
              className={FIELD}
            />
          </div>
        ))}
        {backwards && (
          <p role="alert" className="text-sm text-critical sm:col-span-2 lg:col-span-5">
            The end date is before the start date.
          </p>
        )}
      </form>

      {!backwards && entries.isPending && <LoadingState label="Loading the audit log" />}
      {!backwards && entries.isError && (
        <ErrorState error={entries.error} onRetry={() => void entries.refetch()} />
      )}
      {!backwards && entries.data && entries.data.total === 0 && (
        <EmptyState
          title="No entry matches these filters"
          action={
            list.isFiltered && (
              <button type="button" onClick={list.clear} className={BUTTON_SECONDARY}>
                Clear filters
              </button>
            )
          }
        />
      )}
      {!backwards && entries.data && entries.data.total > 0 && (
        <section
          aria-label="Audit entries"
          className="rounded-lg border border-ocean-800 bg-navy-900"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <caption className="sr-only">Audit log, latest first</caption>
              <thead className="text-xs text-ink-muted">
                <tr>
                  {["When (UTC)", "User", "Action", "Entity", "IP address", "Details"].map((h) => (
                    <th
                      key={h}
                      scope="col"
                      className="whitespace-nowrap px-3 py-2 text-left font-medium"
                    >
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-ocean-800/60 align-top text-ink">
                {entries.data.items.map((entry) => (
                  <tr key={entry.id}>
                    <td className="whitespace-nowrap px-3 py-2">
                      {formatDateTimeUtc(entry.occurred_at)}
                    </td>
                    <th scope="row" className="px-3 py-2 text-left font-normal">
                      {entry.user_email ? (
                        <span title={entry.user_name ?? undefined}>{entry.user_email}</span>
                      ) : (
                        <span className="text-ink-muted">No user</span>
                      )}
                    </th>
                    <td className="whitespace-nowrap px-3 py-2">
                      <span className={entry.action === "LOGIN_FAILED" ? "text-warn" : "text-ink"}>
                        {ACTION_LABELS[entry.action] ?? entry.action}
                      </span>
                    </td>
                    <td className="px-3 py-2">
                      <Entity entry={entry} />
                    </td>
                    <td className="whitespace-nowrap px-3 py-2 font-mono text-ink-muted">
                      {entry.ip_address ?? "—"}
                    </td>
                    <td className="px-3 py-2">
                      <Changes changes={entry.changes} />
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
              total={entries.data.total}
              onPage={list.setPage}
            />
          </div>
        </section>
      )}
    </div>
  );
}
