"use client";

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
import type { AlertFrequencyPoint } from "@/types/chart";

interface AlertFrequencyChartProps {
  data: AlertFrequencyPoint[];
  height?: number;
}

export function AlertFrequencyChart({ data, height = 240 }: AlertFrequencyChartProps) {
  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
          <XAxis dataKey="day" tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" />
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
          <Bar dataKey="critical" stackId="a" fill="#dc2626" name="Critical" />
          <Bar dataKey="warning" stackId="a" fill="#d97706" name="Warning" />
          <Bar dataKey="info" stackId="a" fill="#0284c7" radius={[3, 3, 0, 0]} name="Info" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
