"use client";

import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { WorkloadTrendPoint } from "@/types/chart";

interface WorkloadTrendChartProps {
  data: WorkloadTrendPoint[];
  height?: number;
}

export function WorkloadTrendChart({ data, height = 260 }: WorkloadTrendChartProps) {
  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
          <XAxis dataKey="time" tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" />
          <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" />
          <Tooltip
            contentStyle={{
              backgroundColor: "hsl(var(--card))",
              borderColor: "hsl(var(--border))",
              borderRadius: "6px",
              fontSize: "12px",
            }}
          />
          <Legend wrapperStyle={{ fontSize: "11px" }} />
          <ReferenceLine y={75} stroke="#dc2626" strokeDasharray="4 4" label={{ value: "Alert Threshold", fontSize: 10, fill: "#dc2626" }} />
          <Line type="monotone" dataKey="fatigue" stroke="#dc2626" strokeWidth={2} dot={false} name="Fatigue Index" />
          <Line type="monotone" dataKey="ergonomic_load" stroke="#2563eb" strokeWidth={2} dot={false} name="Ergonomic Load" />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
