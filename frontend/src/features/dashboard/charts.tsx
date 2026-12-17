// Small chart pieces shared by the dashboard charts: colors from the @theme tokens, a recessive
// grid and axes, and one tooltip style.

import type { ReactNode } from "react";

export const SERIES_1 = "var(--color-series-1)";
export const SERIES_2 = "var(--color-series-2)";
export const GRID = "var(--color-ocean-800)";
export const AXIS_TICK = { fill: "var(--color-ink-muted)", fontSize: 12 };

export function ChartPanel({
  title,
  description,
  children,
}: {
  title: string;
  description: string;
  children: ReactNode;
}) {
  return (
    <section className="rounded-lg border border-ocean-800 bg-navy-900 px-4 py-4">
      <h3 className="text-sm font-semibold text-ink">{title}</h3>
      <p className="mt-0.5 text-xs text-ink-muted">{description}</p>
      <div className="mt-4 h-60">{children}</div>
    </section>
  );
}

type TooltipRow = { label: string; value: string; color?: string };

/** The hover box: month on top, one row per value, text in text colors, color only on the key. */
export function TooltipBox({ title, rows }: { title: string; rows: TooltipRow[] }) {
  return (
    <div className="rounded-md border border-ocean-800 bg-navy-950 px-3 py-2 text-xs shadow-lg">
      <p className="font-semibold text-ink">{title}</p>
      <dl className="mt-1 space-y-0.5">
        {rows.map((row) => (
          <div key={row.label} className="flex items-center justify-between gap-4">
            <dt className="flex items-center gap-1.5 text-ink-muted">
              {row.color && (
                <span
                  aria-hidden="true"
                  className="size-2 rounded-sm"
                  style={{ background: row.color }}
                />
              )}
              {row.label}
            </dt>
            <dd className="font-mono text-ink">{row.value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
