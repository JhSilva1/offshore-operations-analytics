import type { MonthlyTrend } from "../../types/api.ts";
import { formatDecimal, formatMonth } from "./format.ts";

/** The same monthly values as a table: exact numbers, readable without the charts. */
export function MonthlyTable({ data }: { data: MonthlyTrend }) {
  const cell = "px-3 py-2 text-right font-mono";
  return (
    <details className="rounded-lg border border-ocean-800 bg-navy-900">
      <summary className="cursor-pointer px-4 py-3 text-sm text-ink-muted hover:text-ink">
        Monthly values as a table
      </summary>
      <div className="overflow-x-auto border-t border-ocean-800">
        <table className="w-full whitespace-nowrap text-sm">
          <caption className="sr-only">Monthly values</caption>
          <thead className="text-xs text-ink-muted">
            <tr>
              <th scope="col" className="px-3 py-2 text-left font-medium">
                Month
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                Utilization %
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                Fuel m³
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                CO₂ t
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                Cost USD
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                Actual USD
              </th>
              <th scope="col" className="px-3 py-2 text-right font-medium">
                Budget USD
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-ocean-800/60 text-ink">
            {data.months.map((row) => (
              <tr key={row.month}>
                <th scope="row" className="px-3 py-2 text-left font-normal">
                  {formatMonth(row.month)}
                </th>
                <td className={cell}>{formatDecimal(row.fleet_utilization_pct)}</td>
                <td className={cell}>{formatDecimal(row.fuel_consumed_m3)}</td>
                <td className={cell}>{formatDecimal(row.co2_estimated_t)}</td>
                <td className={cell}>{formatDecimal(row.total_operating_cost_usd)}</td>
                <td className={cell}>{formatDecimal(row.actual_usd)}</td>
                <td className={cell}>{formatDecimal(row.budget_usd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}
