import type { MonthlyPoint, MonthlyTrend } from "../../types/api.ts";
import { formatDecimal, formatMonth } from "./format.ts";

type Column = { key: keyof MonthlyPoint; label: string; cost: boolean };

const COLUMNS: Column[] = [
  { key: "fleet_utilization_pct", label: "Utilization %", cost: false },
  { key: "fuel_consumed_m3", label: "Fuel m³", cost: false },
  { key: "co2_estimated_t", label: "CO₂ t", cost: false },
  { key: "total_operating_cost_usd", label: "Cost USD", cost: true },
  { key: "actual_usd", label: "Actual USD", cost: true },
  { key: "budget_usd", label: "Budget USD", cost: true },
];

/** The same monthly values as a table: exact numbers, readable without the charts. Cost columns
 * are left out for roles without costs:read instead of showing empty cells. */
export function MonthlyTable({ data }: { data: MonthlyTrend }) {
  const columns = COLUMNS.filter((column) => !(column.cost && data.costs_restricted));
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
              {columns.map((column) => (
                <th key={column.key} scope="col" className="px-3 py-2 text-right font-medium">
                  {column.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-ocean-800/60 text-ink">
            {data.months.map((row) => (
              <tr key={row.month}>
                <th scope="row" className="px-3 py-2 text-left font-normal">
                  {formatMonth(row.month)}
                </th>
                {columns.map((column) => (
                  <td key={column.key} className="px-3 py-2 text-right font-mono">
                    {formatDecimal(row[column.key])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}
