"use client";

import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { SensorPoint } from "@/lib/api";
import { useLocale } from "@/lib/locale";

interface TelemetryChartProps {
  data: SensorPoint[];
}

function formatTime(timestamp: string) {
  try {
    return new Date(timestamp).toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  } catch {
    return timestamp;
  }
}

export function TelemetryChart({ data }: TelemetryChartProps) {
  const { t } = useLocale();
  const chartData = data.map((d) => ({ ...d, time: formatTime(d.timestamp) }));

  return (
    <div className="rounded-2xl bg-[var(--card)] p-5 ring-1 ring-[var(--card-border)]">
      <h2 className="mb-4 text-sm font-medium text-white/50">{t("chart.title")}</h2>

      {chartData.length === 0 ? (
        <div className="flex h-64 items-center justify-center text-sm text-white/30">
          {t("chart.empty")}
        </div>
      ) : (
        <ResponsiveContainer width="100%" height={320}>
          <LineChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1e2e24" />
            <XAxis
              dataKey="time"
              stroke="#4ade8050"
              tick={{ fill: "#86efac80", fontSize: 11 }}
              interval="preserveStartEnd"
            />
            <YAxis
              yAxisId="moisture"
              stroke="#22c55e80"
              tick={{ fill: "#86efac80", fontSize: 11 }}
              domain={[0, 100]}
              label={{
                value: t("chart.moisture"),
                angle: -90,
                position: "insideLeft",
                fill: "#22c55e80",
                fontSize: 11,
              }}
            />
            <YAxis
              yAxisId="light"
              orientation="right"
              stroke="#fbbf2480"
              tick={{ fill: "#fcd34d80", fontSize: 11 }}
              label={{
                value: t("chart.light"),
                angle: 90,
                position: "insideRight",
                fill: "#fbbf2480",
                fontSize: 11,
              }}
            />
            <YAxis
              yAxisId="uv"
              orientation="right"
              stroke="#a78bfa80"
              tick={{ fill: "#c4b5fd80", fontSize: 11 }}
              domain={[0, 20]}
              width={28}
              hide
            />
            <Tooltip
              contentStyle={{
                background: "#111916",
                border: "1px solid #1e2e24",
                borderRadius: "12px",
                fontSize: "13px",
              }}
              labelStyle={{ color: "#86efac" }}
            />
            <Legend wrapperStyle={{ fontSize: "13px" }} />
            <Line
              yAxisId="moisture"
              type="monotone"
              dataKey="moisture"
              name={t("chart.moisture")}
              stroke="#22c55e"
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4 }}
              connectNulls
            />
            <Line
              yAxisId="light"
              type="monotone"
              dataKey="light"
              name={t("chart.light")}
              stroke="#fbbf24"
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4 }}
              connectNulls
            />
            <Line
              yAxisId="uv"
              type="monotone"
              dataKey="uv"
              name={t("chart.uv")}
              stroke="#a78bfa"
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4 }}
              connectNulls
            />
          </LineChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}
