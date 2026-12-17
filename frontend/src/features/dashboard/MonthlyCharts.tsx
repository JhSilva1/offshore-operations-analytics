import { Lock } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { MonthlyPoint, MonthlyTrend } from "../../types/api.ts";
import { AXIS_TICK, ChartPanel, GRID, SERIES_1, SERIES_2, TooltipBox } from "./charts.tsx";
import { formatCompact, formatDecimal, formatMonth, formatUsdCompact } from "./format.ts";

type Row = MonthlyPoint & { label: string };

// First size before the browser measures the panel (and the size used in tests, which have no layout).
const START_SIZE = { width: 320, height: 240 };

const SHORT_MONTH = new Intl.DateTimeFormat("en-US", {
  month: "short",
  year: "2-digit",
  timeZone: "UTC",
});

function rows(data: MonthlyTrend): Row[] {
  return data.months.map((point) => ({
    ...point,
    label: SHORT_MONTH.format(new Date(`${point.month}T00:00:00Z`)),
  }));
}

/** Recharts needs numbers to draw; the exact strings stay in the tooltip and the table. */
const num = (value: string | null) => (value === null ? null : Number(value));

function hovered(payload: unknown): Row | undefined {
  const items = payload as { payload?: Row }[] | undefined;
  return items?.[0]?.payload;
}

const AXES = (format: (value: number) => string) => (
  <>
    <CartesianGrid vertical={false} stroke={GRID} strokeDasharray="3 3" />
    <XAxis dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={{ stroke: GRID }} />
    <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={56} tickFormatter={format} />
  </>
);

export function MonthlyCharts({ data }: { data: MonthlyTrend }) {
  const chartRows = rows(data);
  return (
    <div className="grid grid-cols-1 gap-3 xl:grid-cols-3">
      <ChartPanel
        title="Fleet utilization"
        description="Share of available vessel-hours on missions, %"
      >
        <ResponsiveContainer width="100%" height="100%" initialDimension={START_SIZE}>
          <LineChart
            data={chartRows.map((row) => ({ ...row, value: num(row.fleet_utilization_pct) }))}
          >
            {AXES((value) => `${value}%`)}
            <Tooltip
              cursor={{ stroke: GRID }}
              content={({ active, payload }) => {
                const row = active ? hovered(payload) : undefined;
                return row ? (
                  <TooltipBox
                    title={formatMonth(row.month)}
                    rows={[
                      {
                        label: "Utilization",
                        value: `${formatDecimal(row.fleet_utilization_pct)}%`,
                      },
                    ]}
                  />
                ) : null;
              }}
            />
            <Line
              dataKey="value"
              stroke={SERIES_1}
              strokeWidth={2}
              dot={{ r: 4, fill: SERIES_1 }}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </ChartPanel>

      <ChartPanel
        title="Fuel consumption"
        description="Marine gas oil burned per month, m³ (hover for CO₂)"
      >
        <ResponsiveContainer width="100%" height="100%" initialDimension={START_SIZE}>
          <BarChart data={chartRows.map((row) => ({ ...row, value: num(row.fuel_consumed_m3) }))}>
            {AXES(formatCompact)}
            <Tooltip
              cursor={{ fill: "var(--color-ocean-800)", opacity: 0.4 }}
              content={({ active, payload }) => {
                const row = active ? hovered(payload) : undefined;
                return row ? (
                  <TooltipBox
                    title={formatMonth(row.month)}
                    rows={[
                      { label: "Fuel", value: `${formatDecimal(row.fuel_consumed_m3)} m³` },
                      { label: "CO₂ (estimate)", value: `${formatDecimal(row.co2_estimated_t)} t` },
                    ]}
                  />
                ) : null;
              }}
            />
            <Bar dataKey="value" fill={SERIES_1} radius={[4, 4, 0, 0]} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </ChartPanel>

      <ChartPanel
        title="Cost against budget"
        description="Cost tied to vessels and their budget per month, USD"
      >
        {data.costs_restricted ? (
          <div className="flex h-full items-center justify-center gap-2 text-sm text-ink-muted">
            <Lock aria-hidden="true" className="size-4 text-warn" />
            <span>
              Needs the <code className="font-mono text-ink">costs:read</code> permission
            </span>
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%" initialDimension={START_SIZE}>
            <BarChart
              barGap={2}
              data={chartRows.map((row) => ({
                ...row,
                actual: num(row.actual_usd),
                budget: num(row.budget_usd),
              }))}
            >
              {AXES(formatUsdCompact)}
              <Legend
                verticalAlign="top"
                align="right"
                iconType="square"
                iconSize={8}
                wrapperStyle={{ fontSize: 12, color: "var(--color-ink-muted)", paddingBottom: 8 }}
              />
              <Tooltip
                cursor={{ fill: "var(--color-ocean-800)", opacity: 0.4 }}
                content={({ active, payload }) => {
                  const row = active ? hovered(payload) : undefined;
                  return row ? (
                    <TooltipBox
                      title={formatMonth(row.month)}
                      rows={[
                        {
                          label: "Actual",
                          value: `${formatDecimal(row.actual_usd)} USD`,
                          color: SERIES_1,
                        },
                        {
                          label: "Budget",
                          value: `${formatDecimal(row.budget_usd)} USD`,
                          color: SERIES_2,
                        },
                      ]}
                    />
                  ) : null;
                }}
              />
              <Bar
                name="Actual"
                dataKey="actual"
                fill={SERIES_1}
                radius={[4, 4, 0, 0]}
                isAnimationActive={false}
              />
              <Bar
                name="Budget"
                dataKey="budget"
                fill={SERIES_2}
                radius={[4, 4, 0, 0]}
                isAnimationActive={false}
              />
            </BarChart>
          </ResponsiveContainer>
        )}
      </ChartPanel>
    </div>
  );
}
