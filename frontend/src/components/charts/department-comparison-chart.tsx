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
import type { DepartmentComparisonPoint } from "@/types/chart";

interface DepartmentComparisonChartProps {
  data: DepartmentComparisonPoint[];
  height?: number;
}

export function DepartmentComparisonChart({ data, height = 260 }: DepartmentComparisonChartProps) {
  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
          <XAxis dataKey="department" tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" />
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
          <Bar dataKey="avg_fatigue" fill="#d97706" radius={[3, 3, 0, 0]} name="Avg Fatigue" />
          <Bar dataKey="avg_ergonomic" fill="#2563eb" radius={[3, 3, 0, 0]} name="Avg Ergonomic" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
