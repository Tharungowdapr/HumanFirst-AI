"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import {
  Activity, AlertTriangle, ArrowUpRight, BellRing, BookOpen, CheckCircle2,
  ChevronRight, Clock, Database, FlaskConical, Gauge, Radio, Server,
  ShieldCheck, Sparkles, TestTube2, Users, Wifi,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SimulatedBadge } from "@/components/ui/simulated-badge";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { PageHeader } from "@/components/layout/page-header";
import { PipelineFlow } from "@/components/explainability/pipeline-flow";
import { ScoreBar } from "@/components/explainability/score-bar";
import { useLiveEvents } from "@/components/live-event-provider";
import { GOAL_LINKS, PIPELINE_STEPS } from "@/components/navigation/nav-config";
import {
  useActivity, useOverview, useReadiness, useRecentEvents,
  useRecommendations, useWorkforce,
} from "@/hooks/use-api";
import { formatRelativeTime } from "@/lib/formatters";
import { COVERAGE_CHARTS, QUALITY_VERIFIED_AT, TEST_SUITES, TOTAL_TESTS } from "@/lib/quality-metrics";

const ACTIVITY_COLORS = ["#2563eb", "#0f766e", "#b45309", "#7c3aed", "#be123c", "#4338ca", "#0369a1", "#166534", "#a16207", "#6d28d9"];
const GOAL_ICONS: Record<string, LucideIcon> = {
  "/model": BookOpen,
  "/simulation": FlaskConical,
  "/alerts": BellRing,
};

const riskVariant = (level?: string): "critical" | "warning" | "safe" =>
  level === "high" || level === "elevated" ? "critical" : level === "moderate" ? "warning" : "safe";

const TOOLTIP_STYLE = {
  background: "hsl(var(--popover))",
  border: "1px solid hsl(var(--border))",
  borderRadius: "0.5rem",
  color: "hsl(var(--popover-foreground))",
  fontSize: "11px",
} as const;

export default function DashboardPage() {
  const [hours, setHours] = useState(24);
  const live = useLiveEvents();
  const overviewQ = useOverview(hours, 15000);
  const workforceQ = useWorkforce(hours, 15000);
  const activityQ = useActivity(hours, 15000);
  const eventsQ = useRecentEvents(15000);
  const recsQ = useRecommendations("pending", 15000);
  const readinessQ = useReadiness(15000);
  const o = overviewQ.data;
  const readiness = readinessQ.data;
  const distribution = Object.entries(activityQ.data?.distribution ?? {}).map(([name, value]) => ({ name, value }));
  const trend = workforceQ.data?.trend ?? [];

  const eventThroughput = useMemo(() => {
    const buckets = new Map<string, number>();
    for (const event of eventsQ.data?.items ?? []) {
      const minute = String(event.timestamp ?? "").slice(11, 16) || "unknown";
      buckets.set(minute, (buckets.get(minute) ?? 0) + 1);
    }
    return Array.from(buckets, ([time, events]) => ({ time, events })).slice(-8);
  }, [eventsQ.data]);

  const riskMix = useMemo(
    () => Object.entries(workforceQ.data?.risk_levels ?? {}).map(([name, value]) => ({ name, value })),
    [workforceQ.data]
  );

  const severityMix = useMemo(
    () => Object.entries(workforceQ.data?.alerts.by_severity ?? {}).map(([name, value]) => ({ name, value })),
    [workforceQ.data]
  );

  const serviceRows = [
    {
      label: "API", value: readinessQ.isError ? "degraded" : readiness?.status ?? "checking",
      icon: Server, ok: readiness?.status === "ready",
    },
    {
      label: "Database", value: readiness?.database ?? (readinessQ.isError ? "unavailable" : "checking"),
      icon: Database, ok: readiness?.database === "healthy",
    },
    {
      label: "Model", value: readiness?.model_loaded ? readiness.model_version : "unloaded",
      icon: Sparkles, ok: Boolean(readiness?.model_loaded),
    },
    {
      label: "Live channel", value: `WebSocket ${live.status}`,
      icon: Radio, ok: live.status === "connected",
    },
  ];

  const kpis = [
    {
      label: "Workers represented",
      value: o?.total_workers,
      help: "Synthetic profiles with at least one processed window.",
      icon: Users,
    },
    {
      label: "Open alerts",
      value: o?.open_alerts,
      help: "Heuristic flags awaiting human triage — not diagnoses.",
      icon: AlertTriangle,
    },
    {
      label: "Pending proposals",
      value: o?.pending_recommendations,
      help: "Schedule suggestions; none are applied automatically.",
      icon: ArrowUpRight,
    },
    {
      label: "Sensor availability",
      value: o ? `${(o.data_quality_score * 100).toFixed(0)}%` : undefined,
      help: "Share of windows with good or degraded quality.",
      icon: Wifi,
    },
  ];

  return (
    <>
      <PageHeader
        title="HumanFirst AI in one minute"
        description="A local MVP that turns simulated sensor windows into explainable activity and workload indicators, then asks a human before changing schedules."
        badge={<SimulatedBadge />}
        actions={
          <div className="flex items-center gap-2">
            <label htmlFor="window" className="text-xs text-muted-foreground">Window</label>
            <select
              id="window"
              value={hours}
              onChange={(e) => setHours(Number(e.target.value))}
              className="control h-8 px-2 text-xs"
            >
              <option value={1}>Last hour</option>
              <option value={4}>Last 4 hours</option>
              <option value={24}>Last 24 hours</option>
              <option value={168}>Last 7 days</option>
            </select>
          </div>
        }
      />

      <Card className="hero-surface border-primary/25 bg-transparent">
        <CardContent className="grid gap-6 p-5 lg:grid-cols-[1.25fr_1fr] lg:p-6">
          <div>
            <Badge variant="outline" className="text-[10px] uppercase tracking-wider">Goal-focused MVP</Badge>
            <h2 className="mt-3 text-xl font-semibold leading-snug tracking-tight sm:text-2xl">
              Simulated sensor windows → explainable indicators → human-approved decisions.
            </h2>
            <p className="mt-2 max-w-2xl text-sm leading-6 text-muted-foreground">
              Every number below comes from the persisted processing pipeline. There is no real wearable
              feed, and no risk value is a clinical or safety assessment.
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <Button size="sm" asChild>
                <Link href="/simulation"><FlaskConical className="mr-1 h-3.5 w-3.5" />Start a simulation</Link>
              </Button>
              <Button variant="outline" size="sm" asChild>
                <Link href="/model"><Sparkles className="mr-1 h-3.5 w-3.5" />See how the model works</Link>
              </Button>
            </div>
          </div>
          <div className="rounded-lg border border-border/80 bg-background/70 p-4 shadow-sm">
            <div className="flex items-center justify-between gap-2">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">Current state</p>
              <Badge variant="simulated" className="text-[10px]">Local demo</Badge>
            </div>
            <dl className="mt-3 space-y-2.5 text-xs">
              {[
                { label: "Live channel", value: `WebSocket ${live.status}`, icon: Radio },
                {
                  label: "Database",
                  value: overviewQ.isError ? "unavailable" : o ? "connected" : "checking",
                  icon: CheckCircle2,
                },
                { label: "Last record", value: o?.last_sensor_at ? formatRelativeTime(String(o.last_sensor_at)) : "none yet", icon: Clock },
                { label: "Assessments", value: `${o?.assessment_count ?? 0} in selected window`, icon: Activity },
              ].map((row) => (
                <div key={row.label} className="flex items-center justify-between gap-3 border-b border-border/50 pb-2 last:border-0 last:pb-0">
                  <dt className="flex items-center gap-1.5 text-muted-foreground"><row.icon className="h-3.5 w-3.5" />{row.label}</dt>
                  <dd className="truncate font-medium">{row.value}</dd>
                </div>
              ))}
            </dl>
          </div>
        </CardContent>
      </Card>

      <section className="mt-4 grid gap-3 md:grid-cols-3" aria-label="What you can do">
        {GOAL_LINKS.map((goal, index) => {
          const Icon = GOAL_ICONS[goal.href] ?? BookOpen;
          return (
            <Card key={goal.href} className="group transition-all hover:border-primary/40 hover:shadow-md">
              <CardContent className="flex h-full flex-col p-4">
                <div className="flex items-center justify-between">
                  <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary/10 text-primary transition-colors group-hover:bg-primary/15">
                    <Icon className="h-4 w-4" />
                  </span>
                  <span className="text-[10px] font-semibold tabular-nums text-muted-foreground">0{index + 1}</span>
                </div>
                <h3 className="mt-3 text-sm font-semibold">{goal.title}</h3>
                <p className="mt-1 flex-1 text-xs leading-5 text-muted-foreground">{goal.description}</p>
                <Button variant="ghost" size="sm" className="mt-3 w-full justify-between px-0 group-hover:text-primary" asChild>
                  <Link href={goal.href}>
                    Open step {index + 1}
                    <span className="flex h-6 w-6 items-center justify-center rounded-full border border-border bg-muted/40">
                      <ChevronRight className="h-3 w-3" />
                    </span>
                  </Link>
                </Button>
              </CardContent>
            </Card>
          );
        })}
      </section>

      <section className="mt-5" aria-label="Operations monitor">
        <div className="mb-2 flex flex-wrap items-end justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold">Operations monitor</h2>
            <p className="text-[11px] text-muted-foreground">Live service state and persisted pipeline signals.</p>
          </div>
          <Badge variant="outline" className="text-[10px]">Refreshes every 15s</Badge>
        </div>
        <div className="grid gap-4 xl:grid-cols-4">
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">Service state</CardTitle>
              <CardDescription>Public readiness probe + live channel.</CardDescription>
            </CardHeader>
            <CardContent>
              <ul className="space-y-2">
                {serviceRows.map((row) => (
                  <li key={row.label} className="flex items-center justify-between gap-2 border-b border-border/50 pb-2 last:border-0 last:pb-0">
                    <span className="flex items-center gap-1.5 text-[11px] text-muted-foreground">
                      <row.icon className="h-3.5 w-3.5" />{row.label}
                    </span>
                    <span className="flex items-center gap-1 text-[11px] font-medium">
                      {row.ok ? <CheckCircle2 className="h-3 w-3 text-emerald-500" /> : <AlertTriangle className="h-3 w-3 text-amber-500" />}
                      <span className="max-w-36 truncate">{row.value}</span>
                    </span>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">Event throughput</CardTitle>
              <CardDescription>Persisted assessments by minute.</CardDescription>
            </CardHeader>
            <CardContent className="h-40">
              {eventThroughput.length ? (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={eventThroughput} margin={{ top: 4, right: 4, left: -22, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="time" fontSize={10} />
                    <YAxis allowDecimals={false} fontSize={10} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} formatter={(v) => [`${v} assessments`, "Events"]} />
                    <Bar dataKey="events" fill="#2563eb" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <EmptyState icon={Activity} title="No events yet" description="Throughput appears after ingestion or simulation." />
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">Risk level mix</CardTitle>
              <CardDescription>Heuristic buckets, not clinical categories.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {riskMix.length ? riskMix.slice(0, 5).map((row, index) => (
                <div key={row.name}>
                  <div className="flex items-center justify-between gap-2 text-[11px]">
                    <span className="capitalize text-muted-foreground">{row.name}</span>
                    <span className="font-medium tabular-nums">{row.value}</span>
                  </div>
                  <ScoreBar
                    value={row.value}
                    max={Math.max(...riskMix.map((r) => r.value), 1)}
                    tone={index === 0 ? "red" : index === 1 ? "amber" : "primary"}
                    className="mt-1"
                  />
                </div>
              )) : (
                <p className="pt-6 text-center text-xs text-muted-foreground">No risk buckets yet.</p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">Alert severity</CardTitle>
              <CardDescription>Open and historical heuristic flags.</CardDescription>
            </CardHeader>
            <CardContent>
              {severityMix.length ? (
                <ul className="space-y-2">
                  {severityMix.map((row) => (
                    <li key={row.name} className="flex items-center justify-between gap-2 rounded-md border border-border bg-muted/20 px-2 py-1.5 text-[11px]">
                      <span className="capitalize text-muted-foreground">{row.name}</span>
                      <Badge variant={row.name === "critical" || row.name === "high" ? "critical" : "warning"}>
                        <span className="tabular-nums">{row.value}</span>
                      </Badge>
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState icon={BellRing} title="No alerts" description="Severity appears when indicators cross a rule threshold." />
              )}
              <p className="mt-3 border-t border-border/60 pt-2 text-[10px] text-muted-foreground">
                {workforceQ.data?.alerts.open ?? 0} open of {workforceQ.data?.alerts.total ?? 0} total · human triage only
              </p>
            </CardContent>
          </Card>
        </div>
      </section>

      <Card className="mt-5">
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 pb-3">
          <div>
            <CardTitle>How an indicator is produced</CardTitle>
            <CardDescription>Five visible steps. Nothing happens off-screen without a persisted record.</CardDescription>
          </div>
          <Badge variant="outline" className="text-[10px]">{PIPELINE_STEPS.length} steps</Badge>
        </CardHeader>
        <CardContent className="pb-4">
          <PipelineFlow steps={PIPELINE_STEPS} compact />
        </CardContent>
      </Card>

      <section className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-4" aria-label="Key indicators">
        {kpis.map((kpi) => (
          <Card key={kpi.label} className="group border-t-2 border-t-primary/25 transition-all hover:border-primary/40">
            <CardHeader className="flex flex-row items-start justify-between gap-2 pb-2">
              <CardDescription className="text-[11px] font-medium uppercase tracking-wider">{kpi.label}</CardDescription>
              <span className="rounded-md bg-primary/10 p-1.5 text-primary transition-colors group-hover:bg-primary/15">
                <kpi.icon className="h-3.5 w-3.5" />
              </span>
            </CardHeader>
            <CardContent>
              {overviewQ.isLoading ? <Skeleton className="h-9 w-24" /> : (
                <p className="text-3xl font-semibold tracking-tight tabular-nums">{kpi.value ?? "—"}</p>
              )}
              <p className="mt-2 border-t border-border/60 pt-2 text-[11px] leading-4 text-muted-foreground">{kpi.help}</p>
            </CardContent>
          </Card>
        ))}
      </section>

      <section className="mt-5 grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle>What the model is seeing</CardTitle>
              <CardDescription>
                Mean heuristic workload indicator (0–100, not a calibrated probability) across persisted assessments.
              </CardDescription>
            </div>
            <Badge variant="outline" className="text-[10px]">Mean / bucket</Badge>
          </CardHeader>
          <CardContent className="h-64">
            {trend.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={trend} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
                  <defs>
                    <linearGradient id="riskFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#2563eb" stopOpacity={0.25} />
                      <stop offset="100%" stopColor="#2563eb" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="timestamp" tickFormatter={(v: string) => v.slice(11, 16)} fontSize={10} />
                  <YAxis domain={[0, 100]} fontSize={10} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} formatter={(v) => [`${v}`, "Mean indicator"]} />
                  <Area type="monotone" dataKey="average_risk" stroke="#2563eb" fill="url(#riskFill)" strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <EmptyState
                icon={Activity}
                title="No assessments yet"
                description="Start a simulation to populate this chart."
                action={<Button size="sm" variant="outline" asChild><Link href="/simulation">Start simulation</Link></Button>}
              />
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle>Activity mix</CardTitle>
              <CardDescription>Share of classified activity segments in the selected window.</CardDescription>
            </div>
            <Badge variant="outline" className="text-[10px]">Top {Math.min(6, distribution.length)}</Badge>
          </CardHeader>
          <CardContent className="min-h-64">
            {distribution.length ? (
              <>
                <div className="h-48">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie data={distribution} dataKey="value" nameKey="name" innerRadius={46} outerRadius={72} paddingAngle={2}>
                        {distribution.map((entry, i) => <Cell key={entry.name} fill={ACTIVITY_COLORS[i % ACTIVITY_COLORS.length]} />)}
                      </Pie>
                      <Tooltip contentStyle={TOOLTIP_STYLE} formatter={(v, n) => [`${v} segments`, String(n)]} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
                <div className="mt-2 flex flex-wrap justify-center gap-x-3 gap-y-1">
                  {distribution.slice(0, 6).map((entry, i) => (
                    <span key={entry.name} className="flex items-center gap-1 text-[10px] capitalize text-muted-foreground">
                      <span className="h-2 w-2 rounded-sm" style={{ background: ACTIVITY_COLORS[i % ACTIVITY_COLORS.length] }} />
                      {entry.name}
                    </span>
                  ))}
                </div>
              </>
            ) : (
              <EmptyState
                icon={Sparkles}
                title="No activity segments"
                description="Activity classes appear once the model processes a sensor window."
              />
            )}
          </CardContent>
        </Card>
      </section>

      <section className="mt-5 grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle>Recent processing events</CardTitle>
              <CardDescription>Persisted assessments generated by the real inference path.</CardDescription>
            </div>
            <div className="flex items-center gap-2">
              <Badge variant="outline" className="text-[10px]">Persisted</Badge>
              <Button variant="ghost" size="sm" asChild>
                <Link href="/analytics">All analytics <ArrowUpRight className="ml-1 h-3 w-3" /></Link>
              </Button>
            </div>
          </CardHeader>
          <CardContent>
            {eventsQ.data?.items.length ? (
              <div className="divide-y divide-border">
                {eventsQ.data.items.slice(0, 8).map((e, index) => (
                  <div key={`${e.assessment_id ?? "event"}-${index}`} className="flex items-center justify-between gap-3 rounded px-1 py-2 text-xs transition-colors hover:bg-muted/30">
                    <div className="flex min-w-0 items-center gap-2">
                      <Activity className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
                      <span className="truncate font-medium capitalize">{e.activity}</span>
                      {e.is_simulated ? <FlaskConical className="h-3 w-3 shrink-0 text-indigo-500" aria-label="simulated" /> : null}
                    </div>
                    <span className="shrink-0 text-muted-foreground">{formatRelativeTime(e.timestamp)}</span>
                    <Badge variant={riskVariant(e.risk_level)} className="shrink-0" title="Heuristic indicator — not a clinical score">
                      {e.risk_level} {e.risk_score?.toFixed(0)}
                    </Badge>
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState
                icon={Activity}
                title="No events recorded"
                description="Sensor events will appear here after ingestion or simulation."
                action={<Button size="sm" variant="outline" asChild><Link href="/simulation">Start simulation</Link></Button>}
              />
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between gap-2">
            <div>
              <CardTitle>Proposals awaiting review</CardTitle>
              <CardDescription>Recommendations never auto-reassign workers.</CardDescription>
            </div>
            <Badge variant="outline" className="text-[10px]">Human review</Badge>
          </CardHeader>
          <CardContent>
            {recsQ.data?.items.length ? (
              <ul className="space-y-2">
                {recsQ.data.items.slice(0, 5).map((r) => (
                  <li key={r.id} className="rounded-lg border border-border bg-muted/20 p-2.5 transition-colors hover:border-primary/30">
                    <Link href="/scheduling" className="text-xs font-medium hover:text-primary">{r.title}</Link>
                    <p className="mt-0.5 line-clamp-2 text-[11px] text-muted-foreground">{r.rationale}</p>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState title="No pending proposals" description="Proposals appear when indicators warrant human review." />
            )}
            <Button variant="outline" size="sm" className="mt-3 w-full" asChild><Link href="/scheduling">Open scheduling</Link></Button>
          </CardContent>
        </Card>
      </section>

      <section className="mt-5" aria-label="Engineering monitor">
        <div className="mb-2 flex flex-wrap items-end justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold">Build &amp; quality monitor</h2>
            <p className="text-[11px] text-muted-foreground">
              Verified {QUALITY_VERIFIED_AT}. Static evidence from reproducible commands, not simulated telemetry.
            </p>
          </div>
          <Button variant="ghost" size="sm" className="px-0 text-[11px]" asChild>
            <Link href="/quality">Open quality report <ArrowUpRight className="ml-1 h-3 w-3" /></Link>
          </Button>
        </div>
        <div className="grid gap-4 xl:grid-cols-3">
          <Card>
            <CardHeader className="flex flex-row items-start justify-between gap-2 pb-2">
              <div>
                <CardTitle className="text-sm">Automated checks</CardTitle>
                <CardDescription>Four test layers, all passing locally.</CardDescription>
              </div>
              <TestTube2 className="h-4 w-4 text-primary" />
            </CardHeader>
            <CardContent>
              <p className="text-3xl font-semibold tracking-tight tabular-nums">{TOTAL_TESTS}</p>
              <ul className="mt-3 space-y-2">
                {TEST_SUITES.map((suite) => (
                  <li key={suite.name} className="flex items-center justify-between gap-2 border-b border-border/50 pb-1.5 text-[11px] last:border-0 last:pb-0">
                    <span className="text-muted-foreground">{suite.name}</span>
                    <span className="flex items-center gap-1.5 font-medium tabular-nums">
                      <CheckCircle2 className="h-3 w-3 text-emerald-500" />{suite.tests}
                    </span>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-start justify-between gap-2 pb-2">
              <div>
                <CardTitle className="text-sm">Coverage snapshot</CardTitle>
                <CardDescription>Statement coverage by instrumented package.</CardDescription>
              </div>
              <Gauge className="h-4 w-4 text-primary" />
            </CardHeader>
            <CardContent className="h-48">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={COVERAGE_CHARTS} layout="vertical" margin={{ top: 2, right: 12, left: 0, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                  <XAxis type="number" domain={[0, 100]} tickFormatter={(v: number) => `${v}%`} fontSize={10} />
                  <YAxis type="category" dataKey="name" width={62} fontSize={10} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} formatter={(v) => [`${Number(v).toFixed(1)}%`, "Coverage"]} />
                  <Bar dataKey="coverage" radius={[0, 4, 4, 0]}>
                    {COVERAGE_CHARTS.map((entry) => (
                      <Cell key={entry.name} fill={entry.coverage >= 75 ? "#059669" : entry.coverage >= 60 ? "#2563eb" : "#d97706"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">Release gates</CardTitle>
              <CardDescription>What was checked before this UI build.</CardDescription>
            </CardHeader>
            <CardContent>
              <ul className="space-y-2">
                {[
                  { label: "Typecheck", value: "clean" },
                  { label: "Production build", value: "compiled" },
                  { label: "Browser console", value: "0 errors" },
                  { label: "API smoke", value: "passed" },
                ].map((gate) => (
                  <li key={gate.label} className="flex items-center justify-between gap-2 rounded-md border border-border bg-muted/20 px-2 py-1.5 text-[11px]">
                    <span className="text-muted-foreground">{gate.label}</span>
                    <Badge variant="safe" className="text-[9px]">{gate.value}</Badge>
                  </li>
                ))}
              </ul>
              <p className="mt-3 border-t border-border/60 pt-2 text-[10px] leading-4 text-muted-foreground">
                Coverage is measured but not enforced as a CI threshold. See the quality page for exact commands and caveats.
              </p>
            </CardContent>
          </Card>
        </div>
      </section>

      <Card className="mt-5 border-emerald-500/30 bg-emerald-500/5">
        <CardContent className="flex items-start gap-3 p-4">
          <span className="rounded-lg bg-emerald-500/10 p-2 text-emerald-600 dark:text-emerald-400">
            <ShieldCheck className="h-4 w-4" />
          </span>
          <div>
            <p className="text-sm font-semibold">Decision support, not assessment</p>
            <p className="mt-1 max-w-3xl text-xs leading-5 text-muted-foreground">
              This is simulated operational decision support. Heuristic indicators are explainable but not clinical,
              occupational-safety, or production-wearable validation.
            </p>
          </div>
        </CardContent>
      </Card>
    </>
  );
}
