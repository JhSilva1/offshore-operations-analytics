import { CheckCheck, Download, Eye } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { Pagination } from "../../components/ui/Pagination.tsx";
import { SearchField } from "../../components/ui/SearchField.tsx";
import { StatusBadge } from "../../components/ui/StatusBadge.tsx";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  describeError,
} from "../../components/ui/states.tsx";
import { BUTTON_PRIMARY, BUTTON_SECONDARY, FIELD, LINK } from "../../components/ui/styles.ts";
import { API_BASE } from "../../lib/api.ts";
import { formatDateTimeUtc } from "../../lib/dates.ts";
import { toQuery, useListParams } from "../../lib/useListParams.ts";
import { hasPermission, useSession } from "../auth/session.ts";
import { useVesselOptions } from "../equipment/api.ts";
import { PAGE_SIZE, useAlertAction, useAlertSummary, useAlerts } from "./api.ts";
import { RULES, SEVERITIES, STATE_FILTERS } from "./model.ts";
import type { Alert } from "./model.ts";

const FILTERS = ["state", "severity", "rule_code", "vessel_code", "search"] as const;

function Choice(props: {
  id: string;
  label: string;
  all: string;
  value: string;
  options: readonly (readonly [string, string])[];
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
        {props.all && <option value="">{props.all}</option>}
        {props.options.map(([value, text]) => (
          <option key={value} value={value}>
            {text}
          </option>
        ))}
      </select>
    </div>
  );
}

function Links({ alert }: { alert: Alert }) {
  const links: [string, string][] = [];
  if (alert.vessel_code) links.push([`/fleet/${alert.vessel_code}`, alert.vessel_code]);
  if (alert.equipment_code)
    links.push([`/equipment/${alert.equipment_code}`, alert.equipment_code]);
  if (alert.order_code) links.push([`/maintenance/orders/${alert.order_code}`, alert.order_code]);
  return (
    <>
      {links.map(([to, text]) => (
        <Link key={to} to={to} className={`${LINK} font-mono`}>
          {text}
        </Link>
      ))}
    </>
  );
}

function Actions({ alert }: { alert: Alert }) {
  const action = useAlertAction();
  const [resolving, setResolving] = useState(false);
  const [note, setNote] = useState("");
  const busy = action.isPending;
  const error = action.isError ? describeError(action.error).title : null;

  if (resolving) {
    return (
      <form
        className="w-full space-y-2"
        onSubmit={(event) => {
          event.preventDefault();
          action.mutate(
            { id: alert.id, action: "resolve", note: note.trim() },
            { onSuccess: () => setResolving(false) },
          );
        }}
      >
        <label htmlFor={`note-${alert.id}`} className="text-xs text-ink-muted">
          What was done (optional)
        </label>
        <textarea
          id={`note-${alert.id}`}
          value={note}
          maxLength={500}
          rows={2}
          onChange={(event) => setNote(event.target.value)}
          className={FIELD}
        />
        <div className="flex gap-2">
          <button type="submit" disabled={busy} className={BUTTON_PRIMARY}>
            {busy ? "Resolving…" : "Resolve alert"}
          </button>
          <button type="button" onClick={() => setResolving(false)} className={BUTTON_SECONDARY}>
            Cancel
          </button>
        </div>
        {error && (
          <p role="alert" className="text-sm text-critical">
            {error}
          </p>
        )}
      </form>
    );
  }
  return (
    <div className="flex flex-wrap items-center gap-2">
      {alert.state === "open" && (
        <button
          type="button"
          disabled={busy}
          onClick={() => action.mutate({ id: alert.id, action: "acknowledge" })}
          className={BUTTON_SECONDARY}
        >
          <Eye aria-hidden="true" className="size-4" />
          Acknowledge
          <span className="sr-only">: {alert.title}</span>
        </button>
      )}
      <button type="button" onClick={() => setResolving(true)} className={BUTTON_SECONDARY}>
        <CheckCheck aria-hidden="true" className="size-4" />
        Resolve…
        <span className="sr-only">: {alert.title}</span>
      </button>
      {error && (
        <p role="alert" className="text-sm text-critical">
          {error}
        </p>
      )}
    </div>
  );
}

function Handling({ alert }: { alert: Alert }) {
  if (alert.state === "resolved") {
    const who = alert.resolved_by === "rule" ? "the rule" : alert.resolved_by;
    return (
      <p className="text-sm text-ink-muted">
        Resolved by {who ?? "a removed user"} on {formatDateTimeUtc(alert.resolved_at)}
        {alert.resolution_note && <span className="text-ink"> · “{alert.resolution_note}”</span>}
      </p>
    );
  }
  if (alert.state === "acknowledged") {
    return (
      <p className="text-sm text-ink-muted">
        Acknowledged by {alert.acknowledged_by ?? "a removed user"} on{" "}
        {formatDateTimeUtc(alert.acknowledged_at)}
      </p>
    );
  }
  return <p className="text-sm text-warn">Waiting for someone to acknowledge it</p>;
}

export function AlertsPage() {
  const { data: user } = useSession();
  const canWrite = hasPermission(user, "alerts:write");
  const list = useListParams(FILTERS, "-severity");
  const { filters } = list;
  const state = filters.state || "unresolved";
  const vessels = useVesselOptions();
  const summary = useAlertSummary(true);
  const filterQuery = toQuery({ ...filters, state, sort: list.sort });
  const alerts = useAlerts(`${filterQuery}&${toQuery({ page: list.page, page_size: PAGE_SIZE })}`);
  const counts = summary.data;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Alerts"
        description="Raised by four fixed rules after each data load (sensor anomalies, overdue maintenance, budget overruns, failed equipment). Simulated data."
        actions={
          hasPermission(user, "reports:export") && (
            <a href={`${API_BASE}/alerts/export.csv?${filterQuery}`} className={BUTTON_SECONDARY}>
              <Download aria-hidden="true" className="size-4" />
              Export CSV
            </a>
          )
        }
      />

      {counts && (
        <section
          aria-label="Alerts not resolved"
          className="flex flex-wrap gap-x-6 gap-y-2 text-sm"
        >
          <span className="text-ink">
            <span className="font-mono text-warn">{counts.open}</span> waiting ·{" "}
            <span className="font-mono">{counts.acknowledged}</span> acknowledged
          </span>
          {(["critical", "warning", "info"] as const).map((severity) => (
            <span key={severity} className="inline-flex items-center gap-2 text-ink-muted">
              <StatusBadge {...SEVERITIES[severity]} />
              <span className="font-mono text-ink">{counts.by_severity[severity]}</span>
            </span>
          ))}
        </section>
      )}

      <form
        role="search"
        aria-label="Filter alerts"
        onSubmit={(event) => event.preventDefault()}
        className="grid grid-cols-1 gap-3 rounded-lg border border-ocean-800 bg-navy-900 px-4 py-3 sm:grid-cols-2 lg:grid-cols-5"
      >
        <SearchField
          id="alert-search"
          label="Text in the title"
          value={filters.search}
          onSearch={(text) => list.setFilter("search", text)}
        />
        <Choice
          id="alert-state"
          label="State"
          all=""
          value={state}
          onChange={(value) => list.setFilter("state", value === "unresolved" ? "" : value)}
          options={STATE_FILTERS}
        />
        <Choice
          id="alert-severity"
          label="Severity"
          all="All severities"
          value={filters.severity}
          onChange={(value) => list.setFilter("severity", value)}
          options={Object.entries(SEVERITIES).map(([code, { label }]) => [code, label] as const)}
        />
        <Choice
          id="alert-rule"
          label="Rule"
          all="All rules"
          value={filters.rule_code}
          onChange={(value) => list.setFilter("rule_code", value)}
          options={Object.entries(RULES)}
        />
        <Choice
          id="alert-vessel"
          label="Vessel"
          all="All vessels"
          value={filters.vessel_code}
          onChange={(value) => list.setFilter("vessel_code", value)}
          options={(vessels.data?.items ?? []).map(
            (v) => [v.code, `${v.code} · ${v.name}`] as const,
          )}
        />
      </form>

      {alerts.isPending && <LoadingState label="Loading alerts" />}
      {alerts.isError && <ErrorState error={alerts.error} onRetry={() => void alerts.refetch()} />}
      {alerts.data && alerts.data.total === 0 && (
        <EmptyState
          title={
            list.isFiltered ? "No alert matches these filters" : "Nothing waits: no alert is open"
          }
          action={
            list.isFiltered && (
              <button type="button" onClick={list.clear} className={BUTTON_SECONDARY}>
                Clear filters
              </button>
            )
          }
        />
      )}
      {alerts.data && alerts.data.total > 0 && (
        <section aria-label="Alerts" className="rounded-lg border border-ocean-800 bg-navy-900">
          <ul className="divide-y divide-ocean-800/60">
            {alerts.data.items.map((alert) => (
              <li key={alert.id} className="space-y-2 px-4 py-4">
                <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-muted">
                  <StatusBadge {...SEVERITIES[alert.severity]} />
                  <span>{RULES[alert.rule_code]}</span>
                  <span>Raised {formatDateTimeUtc(alert.triggered_at)}</span>
                  <span className="flex gap-3">
                    <Links alert={alert} />
                  </span>
                </div>
                <h2 className="text-sm font-semibold text-ink">{alert.title}</h2>
                <p className="text-sm text-ink-muted">{alert.message}</p>
                <Handling alert={alert} />
                {canWrite && alert.state !== "resolved" && <Actions alert={alert} />}
              </li>
            ))}
          </ul>
          <div className="border-t border-ocean-800">
            <Pagination
              page={list.page}
              pageSize={PAGE_SIZE}
              total={alerts.data.total}
              onPage={list.setPage}
            />
          </div>
        </section>
      )}
    </div>
  );
}
