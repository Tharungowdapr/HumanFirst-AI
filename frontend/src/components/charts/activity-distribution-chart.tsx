"use client";

import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import type { ActivityDistributionPoint } from "@/types/chart";

interface ActivityDistributionChartProps {
  data: ActivityDistributionPoint[];
  height?: number;
}

export function ActivityDistributionChart({ data, height = 240 }: ActivityDistributionChartProps) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
      <div className="w-full sm:w-1/2" style={{ height }}>
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              dataKey="minutes"
              nameKey="activity"
              innerRadius={52}
              outerRadius={80}
              paddingAngle={2}
            >
              {data.map((entry) => (
                <Cell key={entry.activity} fill={entry.fill} />
              ))}
            </Pie>
            <Tooltip
              contentStyle={{
                backgroundColor: "hsl(var(--card))",
                borderColor: "hsl(var(--border))",
                borderRadius: "6px",
                fontSize: "12px",
              }}
            />
          </PieChart>
        </ResponsiveContainer>
      </div>
      <div className="grid w-full gap-2 sm:w-1/2">
        {data.map((item) => (
          <div key={item.activity} className="flex items-center justify-between text-xs">
            <div className="flex items-center gap-2">
              <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: item.fill }} />
              <span className="capitalize text-foreground">{item.activity}</span>
            </div>
            <span className="font-mono tabular-nums text-muted-foreground">
              {item.percentage.toFixed(1)}% ({item.minutes}m)
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
