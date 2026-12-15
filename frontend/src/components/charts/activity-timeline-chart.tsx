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
import type { ActivityTimelinePoint } from "@/types/chart";

interface ActivityTimelineChartProps {
  data: ActivityTimelinePoint[];
  height?: number;
}

export function ActivityTimelineChart({ data, height = 260 }: ActivityTimelineChartProps) {
  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
          <XAxis dataKey="timestamp" tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" />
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
          <Area type="monotone" dataKey="assembly" stackId="1" stroke="#2563eb" fill="#2563eb" fillOpacity={0.2} name="Assembly" />
          <Area type="monotone" dataKey="lifting" stackId="1" stroke="#d97706" fill="#d97706" fillOpacity={0.2} name="Lifting" />
          <Area type="monotone" dataKey="walking" stackId="1" stroke="#0d9488" fill="#0d9488" fillOpacity={0.2} name="Walking" />
          <Area type="monotone" dataKey="resting" stackId="1" stroke="#64748b" fill="#64748b" fillOpacity={0.15} name="Resting" />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
