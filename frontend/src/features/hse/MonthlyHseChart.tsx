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
import { formatDecimal, formatMonth } from "../dashboard/format.ts";
import type { HseMonth } from "./model.ts";

const START_SIZE = { width: 320, height: 240 };
const SHORT_MONTH = new Intl.DateTimeFormat("en-US", {
  month: "short",
  year: "2-digit",
  timeZone: "UTC",
});

type Point = HseMonth & { label: string; injuries: number };

/** Near misses and injuries per month: two counts on one axis (observations, ten times more
 * frequent, are left out so the injuries stay readable; they are in the table). */
export function MonthlyHseChart({ months }: { months: HseMonth[] }) {
  const points: Point[] = months.map((month) => ({
    ...month,
    label: SHORT_MONTH.format(new Date(`${month.month}T00:00:00Z`)),
    injuries: month.first_aid + month.recordable_injuries,
  }));
  return (
    <ChartPanel
      title="Near misses and injuries"
      description="Events per month; injuries include first aid"
    >
      <ResponsiveContainer width="100%" height="100%" initialDimension={START_SIZE}>
        <BarChart data={points} barGap={2}>
          <CartesianGrid vertical={false} stroke={GRID} strokeDasharray="3 3" />
          <XAxis dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={{ stroke: GRID }} />
          <YAxis
            tick={AXIS_TICK}
            tickLine={false}
            axisLine={false}
            width={40}
            allowDecimals={false}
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
                    { label: "Near misses", value: String(point.near_misses), color: SERIES_1 },
                    { label: "Injuries", value: String(point.injuries), color: SERIES_2 },
                    { label: "Recordable", value: String(point.recordable_injuries) },
                    { label: "Hours worked", value: formatDecimal(point.worked_hours) },
                  ]}
                />
              ) : null;
            }}
          />
          <Bar dataKey="near_misses" name="Near misses" fill={SERIES_1} radius={[4, 4, 0, 0]} />
          <Bar dataKey="injuries" name="Injuries" fill={SERIES_2} radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </ChartPanel>
  );
}
