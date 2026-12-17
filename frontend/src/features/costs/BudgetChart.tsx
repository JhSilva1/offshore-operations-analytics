import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  AXIS_TICK,
  ChartPanel,
  GRID,
  SERIES_1,
  SERIES_2,
  TooltipBox,
} from "../dashboard/charts.tsx";
import {
  formatDecimal,
  formatMonth,
  formatSignedPercent,
  formatUsdCompact,
} from "../dashboard/format.ts";
import type { CostMonthly } from "./model.ts";

const START_SIZE = { width: 320, height: 240 };
const SHORT_MONTH = new Intl.DateTimeFormat("en-US", {
  month: "short",
  year: "2-digit",
  timeZone: "UTC",
});

type Point = CostMonthly["months"][number] & { label: string; actual: number; budget: number };

/** Cost tied to vessels against their budget, month by month: two bars on one USD axis. */
export function BudgetChart({ data }: { data: CostMonthly }) {
  const points: Point[] = data.months.map((month) => ({
    ...month,
    label: SHORT_MONTH.format(new Date(`${month.month}T00:00:00Z`)),
    actual: Number(month.actual_usd),
    budget: Number(month.budget_usd),
  }));
  return (
    <ChartPanel
      title="Cost against budget"
      description="Cost tied to vessels and their budget per month, USD"
    >
      <ResponsiveContainer width="100%" height="100%" initialDimension={START_SIZE}>
        <BarChart data={points} barGap={2}>
          <CartesianGrid vertical={false} stroke={GRID} strokeDasharray="3 3" />
          <XAxis dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={{ stroke: GRID }} />
          <YAxis
            tick={AXIS_TICK}
            tickLine={false}
            axisLine={false}
            width={56}
            tickFormatter={formatUsdCompact}
          />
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
              const point = active
                ? (payload as readonly { payload?: Point }[] | undefined)?.[0]?.payload
                : undefined;
              return point ? (
                <TooltipBox
                  title={formatMonth(point.month)}
                  rows={[
                    {
                      label: "Actual",
                      value: `${formatDecimal(point.actual_usd)} USD`,
                      color: SERIES_1,
                    },
                    {
                      label: "Budget",
                      value: `${formatDecimal(point.budget_usd)} USD`,
                      color: SERIES_2,
                    },
                    { label: "Variance", value: formatSignedPercent(point.budget_variance_pct) },
                    {
                      label: "All cost (head office too)",
                      value: `${formatDecimal(point.total_operating_cost_usd)} USD`,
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
    </ChartPanel>
  );
}
