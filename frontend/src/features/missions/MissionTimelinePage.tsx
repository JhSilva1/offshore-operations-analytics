import { ChevronLeft, ChevronRight } from "lucide-react";
import type { CSSProperties } from "react";
import { Link, useSearchParams } from "react-router";

import { PageHeader } from "../../components/ui/PageHeader.tsx";
import { EmptyState, ErrorState, LoadingState } from "../../components/ui/states.tsx";
import { BUTTON_SECONDARY, FIELD, LINK } from "../../components/ui/styles.ts";
import { formatDate, formatDateTimeUtc } from "../../lib/dates.ts";
import { formatDay, lastDay } from "../dashboard/format.ts";
import { useVesselOptions } from "../equipment/api.ts";
import { useTimeline } from "./api.ts";
import { MissionsTabs } from "./MissionsTabs.tsx";
import {
  MISSION_STATUSES,
  MISSION_TYPES,
  addDays,
  pointPercent,
  spanPercent,
  weekTicks,
} from "./model.ts";
import type { MissionStatus, Timeline, TimelineBar } from "./model.ts";

const STEP_DAYS = 14;
const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/;

const BAR: Record<Exclude<MissionStatus, "cancelled">, string> = {
  completed: "bg-series-1 text-white",
  in_progress: "bg-accent text-navy-950",
  planned: "border border-dashed border-accent bg-accent/10 text-ink",
};

/** Diagonal stripes: the late part reads as "late" without relying on color alone. */
const LATE: CSSProperties = {
  backgroundImage:
    "repeating-linear-gradient(135deg, var(--color-warn) 0 3px, transparent 3px 6px)",
};

function describe(bar: TimelineBar): string {
  const late = bar.late ? ", late" : "";
  return `${bar.code}, ${MISSION_TYPES[bar.mission_type]}, ${MISSION_STATUSES[bar.status].label.toLowerCase()}, ${formatDateTimeUtc(bar.start)} to ${formatDateTimeUtc(bar.end)}${late}`;
}

function Legend() {
  const item = "inline-flex items-center gap-2";
  return (
    <ul aria-label="Legend" className="flex flex-wrap gap-x-5 gap-y-2 text-xs text-ink-muted">
      <li className={item}>
        <span aria-hidden="true" className="h-3 w-6 rounded-sm bg-series-1" /> Completed
      </li>
      <li className={item}>
        <span aria-hidden="true" className="h-3 w-6 rounded-sm bg-accent" /> In progress
      </li>
      <li className={item}>
        <span
          aria-hidden="true"
          className="h-3 w-6 rounded-sm border border-dashed border-accent bg-accent/10"
        />
        Planned
      </li>
      <li className={item}>
        <span aria-hidden="true" className="h-3 w-6 rounded-sm" style={LATE} /> Ended after the
        planned end
      </li>
      <li className={item}>
        <span aria-hidden="true" className="h-3 w-6 rounded-sm ring-2 ring-warn ring-inset" />
        Not ended by the planned end
      </li>
      <li className={item}>
        <span aria-hidden="true" className="h-3 w-0.5 bg-critical" /> Now
      </li>
    </ul>
  );
}

function Gantt({ data }: { data: Timeline }) {
  const ticks = weekTicks(data.start, data.end);
  const nowLeft = pointPercent(data.now, data.start, data.end);
  return (
    <div className="overflow-x-auto rounded-lg border border-ocean-800 bg-navy-900">
      <div className="min-w-[48rem]">
        <div className="flex border-b border-ocean-800 text-xs text-ink-muted">
          <div className="w-44 shrink-0 px-3 py-2">Vessel</div>
          <div className="relative h-8 flex-1" aria-hidden="true">
            {ticks.map((tick) => {
              const at = spanPercent(tick, addDays(tick, 1), data.start, data.end);
              return (
                <span
                  key={tick}
                  className="absolute top-2 whitespace-nowrap pl-1"
                  style={{ left: `${at?.left ?? 0}%` }}
                >
                  {formatDate(tick)}
                </span>
              );
            })}
          </div>
        </div>
        <ul aria-label="Vessels" className="relative">
          {data.lanes.map((lane) => (
            <li
              key={lane.vessel_code}
              className="flex border-b border-ocean-800/60 last:border-b-0"
            >
              <div className="w-44 shrink-0 truncate px-3 py-2 text-sm" title={lane.vessel_name}>
                <Link to={`/fleet/${lane.vessel_code}`} className={`${LINK} font-mono`}>
                  {lane.vessel_code}
                </Link>
              </div>
              <div className="relative h-10 flex-1">
                {ticks.map((tick) => {
                  const at = spanPercent(tick, addDays(tick, 1), data.start, data.end);
                  return (
                    <span
                      key={tick}
                      aria-hidden="true"
                      className="absolute inset-y-0 border-l border-ocean-800/60"
                      style={{ left: `${at?.left ?? 0}%` }}
                    />
                  );
                })}
                {lane.missions.length === 0 && <span className="sr-only">No missions</span>}
                {lane.missions.map((bar) => {
                  const span = spanPercent(bar.start, bar.end, data.start, data.end);
                  if (!span || bar.status === "cancelled") return null;
                  const late = bar.late
                    ? spanPercent(bar.planned_end, bar.end, data.start, data.end)
                    : null;
                  // The late part, placed inside the bar (percent of the bar's own width).
                  const lateInBar = late
                    ? {
                        left: ((late.left - span.left) / span.width) * 100,
                        width: (late.width / span.width) * 100,
                      }
                    : null;
                  return (
                    <Link
                      key={bar.code}
                      to={`/missions/${bar.code}`}
                      aria-label={describe(bar)}
                      title={describe(bar)}
                      className={`absolute top-2 bottom-2 flex min-w-0.5 items-center overflow-hidden rounded-sm px-1 text-[11px] font-medium leading-none hover:ring-2 hover:ring-ink ${BAR[bar.status]} ${bar.late && bar.status !== "completed" ? "ring-2 ring-warn ring-inset" : ""}`}
                      style={{ left: `${span.left}%`, width: `${span.width}%` }}
                    >
                      {lateInBar && (
                        <span
                          aria-hidden="true"
                          className="absolute inset-y-0"
                          style={{
                            ...LATE,
                            left: `${lateInBar.left}%`,
                            width: `${lateInBar.width}%`,
                          }}
                        />
                      )}
                      <span className="relative truncate rounded-sm bg-navy-950/75 px-1 py-0.5 text-ink">
                        {bar.code.replace("SIM-MS-", "")}
                      </span>
                    </Link>
                  );
                })}
              </div>
            </li>
          ))}
          {nowLeft !== null && (
            <li
              aria-hidden="true"
              className="pointer-events-none absolute inset-y-0 left-44 right-0"
            >
              <span
                className="absolute inset-y-0 w-0.5 bg-critical"
                style={{ left: `${nowLeft}%` }}
              />
            </li>
          )}
        </ul>
      </div>
    </div>
  );
}

function TimelineTable({ data }: { data: Timeline }) {
  const rows = data.lanes.flatMap((lane) => lane.missions.map((bar) => ({ lane, bar })));
  return (
    <details className="rounded-lg border border-ocean-800 bg-navy-900">
      <summary className="cursor-pointer px-4 py-3 text-sm text-ink-muted hover:text-ink">
        The same missions as a table
      </summary>
      <div className="overflow-x-auto border-t border-ocean-800">
        <table className="w-full whitespace-nowrap text-sm">
          <caption className="sr-only">Missions in the timeline window</caption>
          <thead className="text-xs text-ink-muted">
            <tr>
              {["Vessel", "Mission", "Type", "Status", "Start", "End", "Planned end"].map((h) => (
                <th key={h} scope="col" className="px-3 py-2 text-left font-medium">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-ocean-800/60 text-ink">
            {rows.map(({ lane, bar }) => (
              <tr key={bar.code}>
                <td className="px-3 py-2 font-mono">{lane.vessel_code}</td>
                <th scope="row" className="px-3 py-2 text-left font-normal">
                  <Link to={`/missions/${bar.code}`} className={`${LINK} font-mono`}>
                    {bar.code}
                  </Link>
                </th>
                <td className="px-3 py-2 text-ink-muted">{MISSION_TYPES[bar.mission_type]}</td>
                <td className="px-3 py-2">
                  {MISSION_STATUSES[bar.status].label}
                  {bar.late && <span className="ml-2 text-xs text-warn">late</span>}
                </td>
                <td className="px-3 py-2">{formatDate(bar.start)}</td>
                <td className="px-3 py-2">{formatDate(bar.end)}</td>
                <td className="px-3 py-2 text-ink-muted">{formatDate(bar.planned_end)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

/** A Gantt chart of six weeks: one lane per vessel, with what ran, runs and is planned. */
export function MissionTimelinePage() {
  const [params, setParams] = useSearchParams();
  const raw = params.get("start");
  const start = raw && ISO_DAY.test(raw) ? raw : null;
  const vessel = params.get("vessel") || null;
  const type = params.get("type") || null;
  const vessels = useVesselOptions();
  const timeline = useTimeline({ start, vessel, type });

  function set(key: string, value: string | null) {
    setParams(
      (current) => {
        const next = new URLSearchParams(current);
        if (value) next.set(key, value);
        else next.delete(key);
        return next;
      },
      { replace: true },
    );
  }

  const data = timeline.data;
  const shown = data?.lanes.reduce((count, lane) => count + lane.missions.length, 0) ?? 0;
  return (
    <div className="space-y-6">
      <PageHeader
        title="Missions"
        description={
          data
            ? `Timeline from ${formatDay(data.start)} to ${formatDay(lastDay(data.end))}, UTC. Select a bar to open the mission.`
            : "Timeline of the fleet's missions."
        }
      />
      <MissionsTabs />

      <form
        aria-label="Timeline filters"
        onSubmit={(event) => event.preventDefault()}
        className="flex flex-wrap items-end gap-4 rounded-lg border border-ocean-800 bg-navy-900 px-4 py-3"
      >
        <div className="flex gap-2">
          <button
            type="button"
            disabled={!data}
            onClick={() => data && set("start", addDays(data.start, -STEP_DAYS))}
            className={BUTTON_SECONDARY}
          >
            <ChevronLeft aria-hidden="true" className="size-4" />2 weeks earlier
          </button>
          <button type="button" onClick={() => set("start", null)} className={BUTTON_SECONDARY}>
            Today
          </button>
          <button
            type="button"
            disabled={!data}
            onClick={() => data && set("start", addDays(data.start, STEP_DAYS))}
            className={BUTTON_SECONDARY}
          >
            2 weeks later
            <ChevronRight aria-hidden="true" className="size-4" />
          </button>
        </div>
        <div className="min-w-48">
          <label htmlFor="timeline-vessel" className="text-xs text-ink-muted">
            Vessel
          </label>
          <select
            id="timeline-vessel"
            value={vessel ?? ""}
            onChange={(event) => set("vessel", event.target.value || null)}
            className={FIELD}
          >
            <option value="">All vessels</option>
            {(vessels.data?.items ?? []).map((v) => (
              <option key={v.code} value={v.code}>
                {v.code} · {v.name}
              </option>
            ))}
          </select>
        </div>
        <div className="min-w-44">
          <label htmlFor="timeline-type" className="text-xs text-ink-muted">
            Type
          </label>
          <select
            id="timeline-type"
            value={type ?? ""}
            onChange={(event) => set("type", event.target.value || null)}
            className={FIELD}
          >
            <option value="">All types</option>
            {Object.entries(MISSION_TYPES).map(([code, label]) => (
              <option key={code} value={code}>
                {label}
              </option>
            ))}
          </select>
        </div>
      </form>

      {timeline.isPending && <LoadingState label="Loading the timeline" />}
      {timeline.isError && (
        <ErrorState error={timeline.error} onRetry={() => void timeline.refetch()} />
      )}
      {data && (
        <section aria-label="Timeline" className="space-y-3">
          <Legend />
          <Gantt data={data} />
          {shown === 0 ? (
            <EmptyState title="No missions in these six weeks" />
          ) : (
            <TimelineTable data={data} />
          )}
        </section>
      )}
    </div>
  );
}
