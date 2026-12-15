"use client";

import { useState } from "react";
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { Download, Gauge } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/layout/page-header";
import { SimulatedBadge } from "@/components/ui/simulated-badge";
import { useActivity, useWorkforce } from "@/hooks/use-api";
import { apiClient } from "@/lib/api-client";
import { getAccessToken } from "@/lib/auth";

const COLORS = ["#2563eb", "#0f766e", "#b45309", "#7c3aed", "#be123c", "#4338ca", "#0369a1", "#166534", "#a16207", "#6d28d9"];

export default function AnalyticsPage() {
  const [hours, setHours] = useState(24);
  const workforceQ = useWorkforce(hours);
  const activityQ = useActivity(hours);
  const w = workforceQ.data;
  const activity = activityQ.data;

  const distribution = Object.entries(activity?.distribution ?? {}).map(([name, value]) => ({ name, value }));
  const alertsBySeverity = Object.entries(w?.alerts.by_severity ?? {}).map(([name, value]) => ({ name, value }));

  const exportCsv = async () => {
    try {
      const base = process.env.NEXT_PUBLIC_API_URL ?? "";
      const token = getAccessToken();
      const response = await fetch(`${base}/api/v1/analytics/export.csv?hours=${hours}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : undefined,
      });
      if (!response.ok) throw new Error(`Export failed (${response.status})`);
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = "humanfirst-assessments.csv";
      anchor.click();
      URL.revokeObjectURL(url);
      toast.success("CSV exported");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Export failed");
    }
  };

  return (
    <>
      <PageHeader
        title="Workforce analytics"
        description="All figures are computed from persisted assessments, segments, alerts and break records. Indicators are heuristic, not calibrated predictions."
        badge={<SimulatedBadge />}
        actions={
          <>
            <select value={hours} onChange={(e) => setHours(Number(e.target.value))}
              className="h-9 rounded-md border border-input bg-card px-2 text-sm" aria-label="Time window">
              <option value={1}>Last hour</option>
              <option value={4}>Last 4 hours</option>
              <option value={24}>Last 24 hours</option>
              <option value={168}>Last 7 days</option>
            </select>
            <Button variant="outline" size="sm" onClick={() => void exportCsv()}>
              <Download className="h-3.5 w-3.5" /> Export CSV
            </Button>
          </>
        }
      />

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[
          { label: "Assessments", value: w?.overview.assessment_count },
          { label: "Recorded breaks", value: w?.breaks.recorded_breaks },
          { label: "Alerts (open)", value: w?.alerts.open },
          { label: "Risk levels observed", value: Object.keys(w?.risk_levels ?? {}).length },
        ].map((item) => (
          <Card key={item.label}>
            <CardHeader className="pb-2"><CardDescription>{item.label}</CardDescription></CardHeader>
            <CardContent><p className="text-2xl font-semibold tabular-nums">{item.value ?? "—"}</p></CardContent>
          </Card>
        ))}
      </section>

      <section className="mt-4 grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Workload indicator over time</CardTitle>
            <CardDescription>Mean heuristic score per minute bucket, 0–100.</CardDescription>
          </CardHeader>
          <CardContent className="h-64">
            {w?.trend.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={w.trend} margin={{ left: -20, right: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="timestamp" tickFormatter={(v: string) => v.slice(11, 16)} fontSize={10} />
                  <YAxis domain={[0, 100]} fontSize={10} />
                  <Tooltip formatter={(v) => [`${v}`, "Mean indicator"]} />
                  <Area type="monotone" dataKey="average_risk" stroke="#2563eb" fill="#2563eb22" />
                </AreaChart>
              </ResponsiveContainer>
            ) : <EmptyState title="No trend data" description="Run a simulation or ingest readings to populate." />}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Activity classification distribution</CardTitle>
            <CardDescription>Model outputs (Random Forest baseline) across activity segments.</CardDescription>
          </CardHeader>
          <CardContent className="h-64">
            {distribution.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={distribution} dataKey="value" nameKey="name" outerRadius={85} label={(e) => e.name}>
                    {distribution.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                  </Pie>
                  <Tooltip formatter={(v, n) => [`${v} segments`, String(n)]} />
                </PieChart>
              </ResponsiveContainer>
            ) : <EmptyState title="No classifications" description="Activity classes appear after inference runs." />}
          </CardContent>
        </Card>
      </section>

      <section className="mt-4 grid gap-4 xl:grid-cols-3">
        <Card>
          <CardHeader><CardTitle>Department comparison</CardTitle></CardHeader>
          <CardContent className="h-60">
            {w?.departments.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={w.departments} layout="vertical" margin={{ left: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                  <XAxis type="number" domain={[0, 100]} fontSize={10} />
                  <YAxis type="category" dataKey="department" fontSize={10} width={90} />
                  <Tooltip />
                  <Bar dataKey="average_risk" fill="#0f766e" radius={[0, 3, 3, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : <EmptyState title="No department data" description="Departments appear when simulated workers are provisioned." />}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Alert frequency & resolution</CardTitle></CardHeader>
          <CardContent className="h-60">
            {alertsBySeverity.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={alertsBySeverity} margin={{ left: -20 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="name" fontSize={10} />
                  <YAxis allowDecimals={false} fontSize={10} />
                  <Tooltip />
                  <Bar dataKey="value" fill="#b45309" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : <EmptyState title="No alerts" description="No alerts were triggered in this window." />}
            <p className="mt-2 text-[11px] text-muted-foreground">
              Open {w?.alerts.open ?? 0} · Acknowledged {w?.alerts.acknowledged ?? 0} · Resolved {w?.alerts.resolved ?? 0}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Metric definitions</CardTitle>
            <CardDescription>Read this before interpreting charts.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs text-muted-foreground">
            <p><strong className="text-foreground">Workload indicator</strong> — rule-based score from sustained activity, intensity, break recency and valid heart-rate deviation. Not a fatigue diagnosis.</p>
            <p><strong className="text-foreground">Activity class</strong> — output of a PAMAP2-trained Random Forest on a 2-second window.</p>
            <p><strong className="text-foreground">Data quality</strong> — good / degraded / missing, derived from channel completeness.</p>
            <p><strong className="text-foreground">Recorded breaks</strong> — only explicitly persisted break records; no inference of rest is assumed.</p>
            <div className="flex flex-wrap gap-1.5 pt-1">
              {Object.entries(w?.risk_levels ?? {}).map(([level, count]) => (
                <Badge key={level} variant="outline" className="capitalize">{level}: {count}</Badge>
              ))}
            </div>
          </CardContent>
        </Card>
      </section>
    </>
  );
}
