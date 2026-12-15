"use client";

import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { SimulationThroughputPoint } from "@/types/chart";

interface SimulationThroughputChartProps {
  data: SimulationThroughputPoint[];
  height?: number;
}

export function SimulationThroughputChart({ data, height = 220 }: SimulationThroughputChartProps) {
  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
          <XAxis dataKey="time" tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" />
          <YAxis tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" />
          <Tooltip
            contentStyle={{
              backgroundColor: "hsl(var(--card))",
              borderColor: "hsl(var(--border))",
              borderRadius: "6px",
              fontSize: "12px",
            }}
          />
          <Legend wrapperStyle={{ fontSize: "11px" }} />
          <Area
            type="monotone"
            dataKey="events_per_sec"
            stroke="#4f46e5"
            fill="#4f46e5"
            fillOpacity={0.18}
            name="Events / sec"
          />
          <Area
            type="monotone"
            dataKey="latency_ms"
            stroke="#0d9488"
            fill="#0d9488"
            fillOpacity={0.12}
            name="Latency (ms)"
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
