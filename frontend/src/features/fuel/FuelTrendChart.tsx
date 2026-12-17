import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { AXIS_TICK, ChartPanel, GRID, SERIES_1, TooltipBox } from "../dashboard/charts.tsx";
import { formatCompact, formatDay, formatDecimal, formatMonth } from "../dashboard/format.ts";
import type { FuelDaily, FuelMonthly, FuelTotals } from "./model.ts";

const START_SIZE = { width: 320, height: 240 };
const SHORT_DAY = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  timeZone: "UTC",
});
const SHORT_MONTH = new Intl.DateTimeFormat("en-US", {
  month: "short",
  year: "2-digit",
  timeZone: "UTC",
});

type Point = FuelTotals & { time: number; title: string; value: number };

function rows(point: Point) {
  return [
    { label: "Fuel", value: `${formatDecimal(point.fuel_consumed_m3)} m³` },
    { label: "Hours at sea", value: `${formatDecimal(point.operating_hours)} h` },
    {
      label: "m³ per hour at sea",
      value:
        point.fuel_m3_per_operating_hour === null
          ? "—"
          : formatDecimal(point.fuel_m3_per_operating_hour),
    },
    { label: "CO₂ (estimate)", value: `${formatDecimal(point.co2_estimated_t)} t` },
  ];
}

function tooltip({ active, payload }: { active?: boolean; payload?: readonly unknown[] }) {
  const point = active
    ? (payload as readonly { payload?: Point }[] | undefined)?.[0]?.payload
    : undefined;
  return point ? <TooltipBox title={point.title} rows={rows(point)} /> : null;
}

/** Fuel burned per day (a line) for periods up to 366 days, otherwise per month (bars). */
export function FuelTrendChart({ data }: { data: FuelDaily | FuelMonthly }) {
  if ("days" in data) {
    const points: Point[] = data.days.map((day) => ({
      ...day,
      time: Date.parse(`${day.day}T00:00:00Z`),
      title: formatDay(day.day),
      value: Number(day.fuel_consumed_m3),
    }));
    return (
      <ChartPanel
        title="Fuel per day"
        description="Marine gas oil burned each day, m³ (hover for hours and CO₂)"
      >
        <ResponsiveContainer width="100%" height="100%" initialDimension={START_SIZE}>
          <LineChart data={points}>
            <CartesianGrid vertical={false} stroke={GRID} strokeDasharray="3 3" />
            <XAxis
              dataKey="time"
              type="number"
              scale="time"
              domain={["dataMin", "dataMax"]}
              tickFormatter={(time: number) => SHORT_DAY.format(new Date(time))}
              tick={AXIS_TICK}
              tickLine={false}
              axisLine={{ stroke: GRID }}
              minTickGap={24}
            />
            <YAxis
              tick={AXIS_TICK}
              tickLine={false}
              axisLine={false}
              width={48}
              tickFormatter={formatCompact}
            />
            <Tooltip cursor={{ stroke: GRID }} content={tooltip} />
            <Line
              dataKey="value"
              stroke={SERIES_1}
              strokeWidth={2}
              dot={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </ChartPanel>
    );
  }
  const points: Point[] = data.months.map((month) => ({
    ...month,
    time: Date.parse(`${month.month}T00:00:00Z`),
    title: formatMonth(month.month),
    value: Number(month.fuel_consumed_m3),
  }));
  return (
    <ChartPanel
      title="Fuel per month"
      description="Marine gas oil burned each month, m³ (hover for hours and CO₂)"
    >
      <ResponsiveContainer width="100%" height="100%" initialDimension={START_SIZE}>
        <BarChart data={points}>
          <CartesianGrid vertical={false} stroke={GRID} strokeDasharray="3 3" />
          <XAxis
            dataKey="time"
            tickFormatter={(time: number) => SHORT_MONTH.format(new Date(time))}
            tick={AXIS_TICK}
            tickLine={false}
            axisLine={{ stroke: GRID }}
          />
          <YAxis
            tick={AXIS_TICK}
            tickLine={false}
            axisLine={false}
            width={48}
            tickFormatter={formatCompact}
          />
          <Tooltip cursor={{ fill: "var(--color-ocean-800)", opacity: 0.4 }} content={tooltip} />
          <Bar dataKey="value" fill={SERIES_1} radius={[4, 4, 0, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </ChartPanel>
  );
}
