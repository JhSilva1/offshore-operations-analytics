import type { ReactNode } from "react";

export type ShareRow = { key: string; label: ReactNode; cells: string[]; share: string | null };

/**
 * A breakdown as a table: each row's values and its share of the total as a bar and a number.
 * The bar repeats the number, so nothing depends on seeing the color.
 */
export function ShareTable({
  title,
  description,
  labelHeader,
  headers,
  rows,
}: {
  title: string;
  description?: string;
  labelHeader: string;
  headers: string[];
  rows: ShareRow[];
}) {
  return (
    <section aria-label={title} className="rounded-lg border border-ocean-800 bg-navy-900">
      <div className="px-4 py-3">
        <h3 className="text-sm font-semibold text-ink">{title}</h3>
        {description && <p className="mt-0.5 text-xs text-ink-muted">{description}</p>}
      </div>
      <div className="overflow-x-auto border-t border-ocean-800">
        <table className="w-full whitespace-nowrap text-sm">
          <caption className="sr-only">{title}</caption>
          <thead className="text-xs text-ink-muted">
            <tr>
              <th scope="col" className="px-3 py-2 text-left font-medium">
                {labelHeader}
              </th>
              {headers.map((header) => (
                <th key={header} scope="col" className="px-3 py-2 text-right font-medium">
                  {header}
                </th>
              ))}
              <th scope="col" className="w-40 px-3 py-2 text-left font-medium">
                Share
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-ocean-800/60 text-ink">
            {rows.map((row) => (
              <tr key={row.key}>
                <th scope="row" className="px-3 py-2 text-left font-normal">
                  {row.label}
                </th>
                {row.cells.map((cell, index) => (
                  <td key={headers[index]} className="px-3 py-2 text-right font-mono">
                    {cell}
                  </td>
                ))}
                <td className="px-3 py-2">
                  <div className="flex items-center gap-2">
                    <div aria-hidden="true" className="h-2 w-24 rounded-sm bg-ocean-800">
                      <div
                        className="h-2 rounded-sm bg-series-1"
                        style={{ width: `${Math.min(100, Number(row.share ?? 0))}%` }}
                      />
                    </div>
                    <span className="font-mono text-xs text-ink-muted">
                      {row.share === null ? "—" : `${row.share}%`}
                    </span>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
