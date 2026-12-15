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
import type { SensorQualityPoint } from "@/types/chart";

interface SensorQualityChartProps {
  data: SensorQualityPoint[];
  height?: number;
}

export function SensorQualityChart({ data, height = 240 }: SensorQualityChartProps) {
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
          <Line type="monotone" dataKey="signal_quality" stroke="#16a34a" strokeWidth={2} dot={false} name="Signal Quality (%)" />
          <Line type="monotone" dataKey="packet_loss" stroke="#dc2626" strokeWidth={1.5} dot={false} name="Packet Loss (%)" />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
