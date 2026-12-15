"use client";

import Link from "next/link";
import {
  Bar, BarChart, CartesianGrid, Cell, Pie, PieChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import {
  AlertTriangle, ArrowUpRight, CheckCircle2, ClipboardCheck, FlaskConical,
  GitBranch, ShieldCheck, Terminal,
} from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/layout/page-header";
import { ScoreBar } from "@/components/explainability/score-bar";
import {
  COVERAGE_CHARTS, QUALITY_CAVEAT, QUALITY_VERIFIED_AT,
  SMOKE_SNAPSHOT, TEST_SUITES, TOTAL_TESTS, VERIFICATION_CHECKS,
} from "@/lib/quality-metrics";
import { cn } from "@/lib/utils";

const TOOLTIP_STYLE = {
  background: "hsl(var(--popover))",
  border: "1px solid hsl(var(--border))",
  borderRadius: "0.5rem",
  color: "hsl(var(--popover-foreground))",
  fontSize: "11px",
} as const;

const TEST_MIX = TEST_SUITES.map((suite) => ({
  name: suite.name.replace(" unit", "").replace(" API", ""),
  value: suite.tests,
}));
const TEST_COLORS = ["#2563eb", "#0f766e", "#b45309", "#7c3aed"];

const coverageTone = (value: number) =>
  value >= 75 ? "emerald" : value >= 60 ? "primary" : "amber";

export default function QualityPage() {
  return (
    <>
      <PageHeader
        title="Quality & verification"
        description="Evidence behind the MVP: automated tests, measured coverage, CI checks and a repeatable API smoke workflow."
        badge={<Badge variant="secondary">Verified {QUALITY_VERIFIED_AT}</Badge>}
        actions={
          <Button variant="outline" size="sm" asChild>
            <Link href="/simulation"><FlaskConical className="mr-1 h-3.5 w-3.5" />Run the demo</Link>
          </Button>
        }
      />

      <Card className="hero-surface border-primary/25 bg-transparent">
        <CardContent className="p-5 lg:p-6">
          <Badge variant="outline" className="text-[10px] uppercase tracking-wider">Engineering evidence</Badge>
          <h2 className="mt-3 max-w-3xl text-xl font-semibold leading-snug tracking-tight sm:text-2xl">
            {TOTAL_TESTS} automated checks across four layers, with coverage reported from the real source files.
          </h2>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-muted-foreground">
            These are locally verified results mirrored from the final report — not target values, simulated telemetry,
            or production SLA claims. Every command is reproducible from the repository.
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            {["4 test layers", "3 coverage reports", "1 browser walkthrough", "No new chart dependency"].map((fact) => (
              <span key={fact} className="rounded-md border border-border/80 bg-background/60 px-2.5 py-1 text-[11px] text-muted-foreground">
                {fact}
              </span>
            ))}
          </div>
        </CardContent>
      </Card>

      <section className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-4" aria-label="Quality headline metrics">
        {[
          { label: "Automated checks", value: TOTAL_TESTS, note: "Backend + ML + frontend + e2e", icon: ClipboardCheck },
          { label: "Coverage reports", value: 3, note: "Backend, ML and frontend", icon: GitBranch },
          { label: "E2E workflows", value: 9, note: "Chromium browser, including console regression", icon: Terminal },
          { label: "Console errors", value: 0, note: "Final Overview → reset walkthrough", icon: ShieldCheck },
        ].map((metric) => (
          <Card key={metric.label} className="group border-t-2 border-t-primary/25 transition-all hover:border-primary/40">
            <CardHeader className="flex flex-row items-start justify-between gap-2 pb-2">
              <CardDescription className="text-[11px] font-medium uppercase tracking-wider">{metric.label}</CardDescription>
              <span className="rounded-md bg-primary/10 p-1.5 text-primary">
                <metric.icon className="h-3.5 w-3.5" />
              </span>
            </CardHeader>
            <CardContent>
              <p className="text-3xl font-semibold tracking-tight tabular-nums">{metric.value}</p>
              <p className="mt-2 border-t border-border/60 pt-2 text-[11px] leading-4 text-muted-foreground">{metric.note}</p>
            </CardContent>
          </Card>
        ))}
      </section>

      <section className="mt-4 grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader>
            <CardTitle>Test suites</CardTitle>
            <CardDescription>Pass counts are verified; coverage is measured where the layer has unit instrumentation.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {TEST_SUITES.map((suite) => (
              <div key={suite.name} className="rounded-lg border border-border bg-muted/20 p-3">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-500" />
                      <p className="text-xs font-semibold">{suite.name}</p>
                      <Badge variant="safe" className="text-[9px]">passed</Badge>
                    </div>
                    <p className="mt-1 text-[11px] text-muted-foreground">{suite.layer}</p>
                  </div>
                  <div className="text-right">
                    <p className="text-lg font-semibold tabular-nums">{suite.tests}</p>
                    <p className="text-[10px] uppercase tracking-wider text-muted-foreground">checks</p>
                  </div>
                </div>
                <div className="mt-2 flex items-center gap-3">
                  <ScoreBar
                    value={suite.coverage ?? 100}
                    tone={suite.coverage === null ? "indigo" : coverageTone(suite.coverage)}
                    className="flex-1"
                  />
                  <span className="w-14 shrink-0 text-right text-[11px] font-medium tabular-nums text-muted-foreground">
                    {suite.coverage === null ? "browser" : `${suite.coverage.toFixed(1)}%`}
                  </span>
                </div>
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-2">
                  <code className="text-[10px] text-muted-foreground">{suite.command}</code>
                  <span className="text-[10px] text-muted-foreground">{suite.note}</span>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Checks by layer</CardTitle>
            <CardDescription>Share of the {TOTAL_TESTS} automated checks.</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={TEST_MIX} dataKey="value" nameKey="name" innerRadius={48} outerRadius={78} paddingAngle={2}>
                    {TEST_MIX.map((entry, index) => (
                      <Cell key={entry.name} fill={TEST_COLORS[index % TEST_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={TOOLTIP_STYLE} formatter={(v) => [`${v} checks`, "Layer"]} />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <div className="mt-2 grid grid-cols-2 gap-2">
              {TEST_MIX.map((entry, index) => (
                <div key={entry.name} className="flex items-center gap-1.5 text-[10px] text-muted-foreground">
                  <span className="h-2 w-2 rounded-sm" style={{ background: TEST_COLORS[index % TEST_COLORS.length] }} />
                  <span className="truncate capitalize">{entry.name}</span>
                  <span className="ml-auto font-medium tabular-nums text-foreground">{entry.value}</span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </section>

      <section className="mt-4 grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Coverage by package</CardTitle>
            <CardDescription>Statement coverage from the three instrumented packages.</CardDescription>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={COVERAGE_CHARTS} layout="vertical" margin={{ top: 4, right: 16, left: 8, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" domain={[0, 100]} tickFormatter={(v: number) => `${v}%`} fontSize={10} />
                <YAxis type="category" dataKey="name" width={72} fontSize={10} />
                <Tooltip contentStyle={TOOLTIP_STYLE} formatter={(v) => [`${Number(v).toFixed(1)}%`, "Statement coverage"]} />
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
          <CardHeader>
            <CardTitle>Verification gates</CardTitle>
            <CardDescription>What was actually run before this build was signed off.</CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2">
              {VERIFICATION_CHECKS.map((check) => (
                <li key={check.label} className="flex items-start gap-2 rounded-md border border-border bg-muted/20 p-2.5">
                  {check.status === "passed" ? (
                    <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-500" />
                  ) : (
                    <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-500" />
                  )}
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <p className="text-xs font-medium">{check.label}</p>
                      <Badge variant={check.status === "passed" ? "safe" : "warning"} className="text-[9px]">{check.status}</Badge>
                    </div>
                    <p className="mt-0.5 text-[11px] text-muted-foreground">{check.detail}</p>
                  </div>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </section>

      <Card className="mt-4">
        <CardHeader>
          <CardTitle>Smoke workflow snapshot</CardTitle>
          <CardDescription>End-to-end API proof: simulated ingest → indicators → alerts → human approval → reset.</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {[
              { label: "Simulation session", value: SMOKE_SNAPSHOT.sessionId, note: `${SMOKE_SNAPSHOT.events} events generated` },
              { label: "Human approval", value: SMOKE_SNAPSHOT.approvalId, note: "Explicit supervisor decision, audited" },
              { label: "Generated signals", value: `${SMOKE_SNAPSHOT.alerts} alerts`, note: `${SMOKE_SNAPSHOT.openAlerts} open · ${SMOKE_SNAPSHOT.recommendations} proposals` },
              { label: "Reset", value: `${SMOKE_SNAPSHOT.workersRemoved} workers`, note: "Session data removed and confirmed" },
            ].map((item) => (
              <div key={item.label} className="metric-tile">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">{item.label}</p>
                <p className="mt-2 break-all font-mono text-[11px] font-semibold">{item.value}</p>
                <p className="mt-2 border-t border-border/60 pt-2 text-[11px] text-muted-foreground">{item.note}</p>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      <Card className="mt-4 border-amber-500/30 bg-amber-500/5">
        <CardContent className="flex items-start gap-3 p-4">
          <span className="rounded-lg bg-amber-500/10 p-2 text-amber-600 dark:text-amber-400">
            <AlertTriangle className="h-4 w-4" />
          </span>
          <div>
            <p className="text-sm font-semibold">Read the numbers honestly</p>
            <p className="mt-1 max-w-3xl text-xs leading-5 text-muted-foreground">{QUALITY_CAVEAT}</p>
            <Button variant="ghost" size="sm" className={cn("mt-2 px-0 text-[11px]")} asChild>
              <Link href="/model">Compare model metrics <ArrowUpRight className="ml-1 h-3 w-3" /></Link>
            </Button>
          </div>
        </CardContent>
      </Card>
    </>
  );
}
