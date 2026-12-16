import { Database, RefreshCw, Server } from "lucide-react";
import type { LucideIcon } from "lucide-react";

import { useHealth } from "./useHealth.ts";

type Tone = "ok" | "warn" | "critical" | "pending";

const TONE_STYLES: Record<Tone, { dot: string; text: string }> = {
  ok: { dot: "bg-ok", text: "text-ok" },
  warn: { dot: "bg-warn", text: "text-warn" },
  critical: { dot: "bg-critical", text: "text-critical" },
  pending: { dot: "bg-ink-muted animate-pulse", text: "text-ink-muted" },
};

function StatusRow({
  icon: Icon,
  label,
  value,
  tone,
}: {
  icon: LucideIcon;
  label: string;
  value: string;
  tone: Tone;
}) {
  const style = TONE_STYLES[tone];
  return (
    <div className="flex items-center justify-between gap-4 py-3">
      <dt className="flex items-center gap-3 text-sm text-ink-muted">
        <Icon aria-hidden="true" className="size-4" />
        {label}
      </dt>
      <dd className={`flex items-center gap-2 font-mono text-sm ${style.text}`}>
        <span aria-hidden="true" className={`size-2 rounded-full ${style.dot}`} />
        {value}
      </dd>
    </div>
  );
}

export function SystemStatusCard() {
  const { data, isPending, isError, isFetching, refetch, dataUpdatedAt } = useHealth();

  let api: { value: string; tone: Tone };
  let database: { value: string; tone: Tone };

  if (isPending) {
    api = { value: "checking", tone: "pending" };
    database = { value: "checking", tone: "pending" };
  } else if (isError) {
    api = { value: "unreachable", tone: "critical" };
    database = { value: "unknown", tone: "pending" };
  } else {
    api = { value: "online", tone: "ok" };
    database =
      data.database === "ok"
        ? { value: "connected", tone: "ok" }
        : { value: "unavailable", tone: "warn" };
  }

  const checkedAt = dataUpdatedAt ? new Date(dataUpdatedAt).toLocaleTimeString() : "never";

  return (
    <section
      aria-labelledby="system-status-title"
      className="rounded-xl border border-ocean-800 bg-navy-900 p-6"
    >
      <header className="flex items-start justify-between gap-4">
        <div>
          <h2 id="system-status-title" className="text-base font-semibold text-ink">
            System status
          </h2>
          <p className="mt-1 text-sm text-ink-muted">Backend API and PostgreSQL connection</p>
        </div>
        <button
          type="button"
          onClick={() => void refetch()}
          disabled={isFetching}
          className="flex shrink-0 items-center gap-2 whitespace-nowrap rounded-md border border-ocean-800 px-3 py-1.5 text-sm text-ink-muted transition-colors hover:border-accent hover:text-accent disabled:cursor-wait disabled:opacity-60"
        >
          <RefreshCw aria-hidden="true" className={`size-4 ${isFetching ? "animate-spin" : ""}`} />
          Check now
        </button>
      </header>

      <dl aria-live="polite" className="mt-4 divide-y divide-ocean-800/70">
        <StatusRow icon={Server} label="API" value={api.value} tone={api.tone} />
        <StatusRow icon={Database} label="Database" value={database.value} tone={database.tone} />
      </dl>

      {isError && (
        <p role="alert" className="mt-4 rounded-md bg-critical/10 px-3 py-2 text-sm text-critical">
          The API did not answer. Check that the backend container is running: docker compose ps
        </p>
      )}

      <p className="mt-4 text-xs text-ink-muted">Last checked: {checkedAt}</p>
    </section>
  );
}
