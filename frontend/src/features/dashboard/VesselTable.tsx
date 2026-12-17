import { ArrowDown, ArrowUp } from "lucide-react";
import { useState } from "react";

import type { VesselComparison, VesselRow } from "../../types/api.ts";
import { formatDecimal, formatSignedPercent } from "./format.ts";

type Column = {
  key: keyof VesselRow;
  label: string;
  numeric: boolean;
  cost?: boolean;
  format?: (value: string | null) => string;
};

const COLUMNS: Column[] = [
  { key: "vessel_code", label: "Vessel", numeric: false },
  { key: "vessel_type", label: "Type", numeric: false },
  { key: "status", label: "Status", numeric: false },
  { key: "fleet_utilization_pct", label: "Utilization %", numeric: true },
  { key: "fuel_consumed_m3", label: "Fuel m³", numeric: true },
  { key: "fuel_m3_per_operating_hour", label: "m³ per hour", numeric: true },
  { key: "total_operating_cost_usd", label: "Cost USD", numeric: true, cost: true },
  {
    key: "budget_variance_pct",
    label: "Budget variance",
    numeric: true,
    cost: true,
    format: formatSignedPercent,
  },
];

type Sort = { key: keyof VesselRow; descending: boolean };

function compare(a: VesselRow, b: VesselRow, { key, descending }: Sort, numeric: boolean): number {
  const left = a[key];
  const right = b[key];
  if (left === null) return 1; // empty values always last
  if (right === null) return -1;
  const order = numeric ? Number(left) - Number(right) : String(left).localeCompare(String(right));
  return descending ? -order : order;
}

/** Every vessel for the period, sortable by any column (click the header). */
export function VesselTable({ data }: { data: VesselComparison }) {
  const [sort, setSort] = useState<Sort>({ key: "vessel_code", descending: false });
  const column = COLUMNS.find((item) => item.key === sort.key) ?? COLUMNS[0]!;
  const sorted = [...data.vessels].sort((a, b) => compare(a, b, sort, column.numeric));
  const visible = COLUMNS.filter((item) => !(item.cost && data.costs_restricted));

  function toggle(key: keyof VesselRow, numeric: boolean) {
    setSort((current) =>
      current.key === key ? { key, descending: !current.descending } : { key, descending: numeric },
    );
  }

  return (
    <section
      aria-labelledby="vessels-title"
      className="rounded-lg border border-ocean-800 bg-navy-900"
    >
      <div className="px-4 py-3">
        <h2 id="vessels-title" className="text-sm font-semibold text-ink">
          Vessels in the period
        </h2>
        <p className="mt-0.5 text-xs text-ink-muted">
          {data.costs_restricted
            ? "Cost columns are hidden: they need the costs:read permission."
            : "Same definitions as the cards above, one vessel at a time."}
        </p>
      </div>
      <div className="overflow-x-auto border-t border-ocean-800">
        <table className="w-full whitespace-nowrap text-sm">
          <caption className="sr-only">Vessel comparison, sortable</caption>
          <thead className="text-xs text-ink-muted">
            <tr>
              {visible.map((item) => {
                const active = sort.key === item.key;
                return (
                  <th
                    key={item.key}
                    scope="col"
                    aria-sort={active ? (sort.descending ? "descending" : "ascending") : "none"}
                    className={`px-3 py-2 font-medium ${item.numeric ? "text-right" : "text-left"}`}
                  >
                    <button
                      type="button"
                      onClick={() => toggle(item.key, item.numeric)}
                      className={`inline-flex items-center gap-1 hover:text-ink ${active ? "text-ink" : ""}`}
                    >
                      {item.label}
                      {active &&
                        (sort.descending ? (
                          <ArrowDown aria-hidden="true" className="size-3" />
                        ) : (
                          <ArrowUp aria-hidden="true" className="size-3" />
                        ))}
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-ocean-800/60 text-ink">
            {sorted.map((row) => (
              <tr key={row.vessel_code}>
                {visible.map((item) =>
                  item.key === "vessel_code" ? (
                    <th key={item.key} scope="row" className="px-3 py-2 text-left font-normal">
                      <span className="font-mono">{row.vessel_code}</span>
                      <span className="ml-2 text-ink-muted">{row.vessel_name}</span>
                    </th>
                  ) : (
                    <td
                      key={item.key}
                      className={`px-3 py-2 ${item.numeric ? "text-right font-mono" : "text-ink-muted"}`}
                    >
                      {item.numeric
                        ? (item.format ?? formatDecimal)(row[item.key] as string | null)
                        : String(row[item.key])}
                    </td>
                  ),
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
