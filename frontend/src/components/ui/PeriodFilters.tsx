import { RotateCcw } from "lucide-react";

import type { MonthRange } from "../../features/dashboard/period.ts";
import { FIELD } from "./styles.ts";

export type VesselOption = { code: string; name: string };

/** One row of filters above the figures: first and last month (whole months) and one vessel.
 * Used with `usePeriodParams` on the dashboard, reliability, fuel and cost pages. */
export function PeriodFilters({
  range,
  vessel,
  vessels,
  problem,
  onChange,
  onReset,
}: {
  range: MonthRange;
  vessel: string | null;
  vessels: VesselOption[];
  problem: string | null;
  onChange: (range: MonthRange, vessel: string | null) => void;
  onReset: () => void;
}) {
  return (
    <form
      aria-label="Filters"
      onSubmit={(event) => event.preventDefault()}
      className="flex flex-wrap items-end gap-4 rounded-lg border border-ocean-800 bg-navy-900 px-4 py-3"
    >
      <div>
        <label htmlFor="from-month" className="text-xs text-ink-muted">
          First month
        </label>
        <input
          id="from-month"
          type="month"
          value={range.from}
          onChange={(event) =>
            event.target.value && onChange({ ...range, from: event.target.value }, vessel)
          }
          className={FIELD}
        />
      </div>
      <div>
        <label htmlFor="to-month" className="text-xs text-ink-muted">
          Last month
        </label>
        <input
          id="to-month"
          type="month"
          value={range.to}
          onChange={(event) =>
            event.target.value && onChange({ ...range, to: event.target.value }, vessel)
          }
          className={FIELD}
        />
      </div>
      <div className="min-w-48">
        <label htmlFor="vessel" className="text-xs text-ink-muted">
          Vessel
        </label>
        <select
          id="vessel"
          value={vessel ?? ""}
          onChange={(event) => onChange(range, event.target.value || null)}
          className={FIELD}
        >
          <option value="">Whole fleet</option>
          {vessels.map((row) => (
            <option key={row.code} value={row.code}>
              {row.code} · {row.name}
            </option>
          ))}
        </select>
      </div>
      <button
        type="button"
        onClick={onReset}
        className="flex items-center gap-2 rounded-md border border-ocean-800 px-3 py-1.5 text-sm text-ink-muted transition-colors hover:border-accent hover:text-accent"
      >
        <RotateCcw aria-hidden="true" className="size-4" />
        Last 12 months
      </button>
      {problem && (
        <p role="alert" className="w-full text-sm text-critical">
          {problem}
        </p>
      )}
    </form>
  );
}
