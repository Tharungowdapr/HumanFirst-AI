"use client";

import { useQuery } from "@tanstack/react-query";
import { useParams } from "next/navigation";
import { Line, LineChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Activity, AlertTriangle, Clock, FlaskConical, Lightbulb, ShieldCheck, Sparkles } from "lucide-react";
import { apiClient } from "@/lib/api-client";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { PageHeader } from "@/components/layout/page-header";
import { ScoreBar } from "@/components/explainability/score-bar";
import { formatRelativeTime, formatTimestamp } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import type { Assessment, Explanation } from "@/types/hf";

interface WorkerDetail {
  worker: {
    id: string; display_name: string; employee_id: string | null;
    is_simulated: boolean; activity_profile: string | null; created_at: string;
  };
  latest_assessment: Assessment | null;
  assessments: Assessment[];
  sensors: Array<{ timestamp: string; metric_type: string; value: number; quality_score: number; is_simulated: boolean }>;
  source_label: string;
}

interface WorkerHistory {
  breaks: Array<{ id: string; started_at: string; ended_at: string | null; break_type: string; source: string }>;
  alerts: Array<{ id: string; title: string; severity: string; status: string; triggered_at: string; is_simulated: boolean }>;
  recommendations: Array<{ id: string; title: string; status: string; priority: number; created_at: string }>;
}

function humanize(value: string): string {
  const text = value.replace(/[_-]+/g, " ").toLowerCase().trim();
  return text ? text.charAt(0).toUpperCase() + text.slice(1) : "—";
}

const riskVariant = (level?: string): "critical" | "warning" | "safe" =>
  level === "high" || level === "elevated" ? "critical" : level === "moderate" ? "warning" : "safe";

const riskTone = (level?: string): "emerald" | "amber" | "red" =>
  level === "high" || level === "elevated" ? "red" : level === "moderate" ? "amber" : "emerald";

const EXPLANATION_STEPS = [
  "1 Measurements",
  "2 Features",
  "3 Prediction",
  "4 Rules",
  "5 Reason codes",
];

function formatValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (Array.isArray(value)) return value.length ? value.map(formatValue).join(", ") : "None";
  if (typeof value === "number") return Number.isInteger(value) ? String(value) : value.toFixed(2);
  if (typeof value === "object") {
    return Object.entries(value as Record<string, unknown>)
      .map(([key, item]) => `${humanize(key)}: ${formatValue(item)}`)
      .join(" · ");
  }
  return String(value);
}

function KeyValueRows({ values }: { values: Record<string, unknown> }) {
  const entries = Object.entries(values);
  if (!entries.length) return <p className="text-xs text-muted-foreground">No values recorded.</p>;
  return (
    <dl className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 gap-y-1.5 text-xs">
      {entries.map(([key, value]) => (
        <div key={key} className="col-span-2 grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 border-b border-border/60 pb-1.5 last:border-0 last:pb-0">
          <dt className="truncate text-muted-foreground">{humanize(key)}</dt>
          <dd className="max-w-[60%] break-words text-right font-medium tabular-nums">{formatValue(value)}</dd>
        </div>
      ))}
    </dl>
  );
}

export default function WorkerDetailPage() {
  const { workerId } = useParams<{ workerId: string }>();
  const detailQ = useQuery({
    queryKey: ["worker-detail", workerId],
    queryFn: () => apiClient.get<WorkerDetail>(`/workers/${workerId}`),
    enabled: Boolean(workerId),
  });
  const historyQ = useQuery({
    queryKey: ["worker-history", workerId],
    queryFn: () => apiClient.get<WorkerHistory>(`/workers/${workerId}/history`),
    enabled: Boolean(workerId),
  });
  const detail = detailQ.data;

  const sensorTrend = (detail?.sensors ?? [])
    .filter((s) => s.metric_type === "heart_rate")
    .slice(0, 60)
    .reverse()
    .map((s, i) => ({ index: i, value: s.value, quality: s.quality_score }));

  if (detailQ.isLoading) {
    return <div className="space-y-4">{[1, 2, 3].map((i) => <Skeleton key={i} className="h-32 w-full" />)}</div>;
  }
  if (detailQ.isError || !detail) {
    return <EmptyState title="Worker unavailable" description="The record could not be loaded. You may not have access to this worker." />;
  }

  const a = detail.latest_assessment;
  const explanation = a?.explanation as Explanation | undefined;
  const prediction = explanation?.model_prediction ?? {};
  const probabilities = (prediction.probabilities ?? {}) as Record<string, unknown>;
  const topProbabilities = Object.entries(probabilities)
    .sort((left, right) => Number(right[1]) - Number(left[1]))
    .slice(0, 3);
  const predictionRows: Record<string, unknown> = {
    activity_class: prediction.activity_class,
    confidence: prediction.confidence,
    is_confident: prediction.is_confident,
    model_version: prediction.model_version,
  };

  return (
    <>
      <PageHeader
        title={detail.worker.display_name}
        description={`${detail.worker.employee_id ?? "No employee ID"} · Profile and assessment history assembled from persisted records.`}
        badge={detail.worker.is_simulated ? <Badge variant="simulated"><FlaskConical className="mr-1 h-3 w-3" />SIMULATED</Badge> : <Badge variant="outline">REAL / ADAPTER</Badge>}
      />

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4" aria-label="Latest assessment summary">
        <Card className="group border-t-2 border-t-primary/25 transition-all hover:border-primary/40">
          <CardHeader className="flex flex-row items-start justify-between gap-2 pb-2">
            <CardDescription className="text-[11px] font-medium uppercase tracking-wider">Current activity</CardDescription>
            <Activity className="h-3.5 w-3.5 text-primary" />
          </CardHeader>
          <CardContent>
            <p className="text-xl font-semibold capitalize">{a?.activity_class ?? "unknown"}</p>
            <p className="mt-2 border-t border-border/60 pt-2 text-[11px] text-muted-foreground">
              Confidence {a?.activity_confidence != null ? `${(a.activity_confidence * 100).toFixed(0)}%` : "unavailable"}
            </p>
          </CardContent>
        </Card>
        <Card className="group border-t-2 border-t-primary/25 transition-all hover:border-primary/40">
          <CardHeader className="flex flex-row items-start justify-between gap-2 pb-2">
            <CardDescription className="text-[11px] font-medium uppercase tracking-wider">Heuristic indicator</CardDescription>
            <AlertTriangle className="h-3.5 w-3.5 text-amber-500" />
          </CardHeader>
          <CardContent>
            <div className="flex items-center gap-2">
              <p className="text-2xl font-semibold tabular-nums">{a?.risk_score?.toFixed(0) ?? "—"}<span className="text-xs font-normal text-muted-foreground"> /100</span></p>
              {a?.risk_level ? <Badge variant={riskVariant(a.risk_level)} className="text-[10px]">{a.risk_level}</Badge> : null}
            </div>
            <ScoreBar
              value={a?.risk_score ?? 0}
              tone={riskTone(a?.risk_level)}
              className="mt-2"
            />
            <p className="mt-2 text-[11px] text-muted-foreground">Not a calibrated probability or clinical score.</p>
          </CardContent>
        </Card>
        <Card className="group border-t-2 border-t-primary/25 transition-all hover:border-primary/40">
          <CardHeader className="flex flex-row items-start justify-between gap-2 pb-2">
            <CardDescription className="text-[11px] font-medium uppercase tracking-wider">Data quality</CardDescription>
            <ShieldCheck className="h-3.5 w-3.5 text-primary" />
          </CardHeader>
          <CardContent>
            <p className="text-xl font-semibold capitalize">{a?.data_quality ?? "unknown"}</p>
            <p className="mt-2 border-t border-border/60 pt-2 text-[11px] text-muted-foreground">Model: {a?.model_version ?? "unavailable"}</p>
          </CardContent>
        </Card>
        <Card className="group border-t-2 border-t-primary/25 transition-all hover:border-primary/40">
          <CardHeader className="flex flex-row items-start justify-between gap-2 pb-2">
            <CardDescription className="text-[11px] font-medium uppercase tracking-wider">Last assessment</CardDescription>
            <Clock className="h-3.5 w-3.5 text-primary" />
          </CardHeader>
          <CardContent>
            <p className="text-sm font-medium">{a ? formatRelativeTime(a.assessed_at) : "—"}</p>
            <p className="mt-2 border-t border-border/60 pt-2 text-[11px] text-muted-foreground">{detail.assessments.length} history records</p>
          </CardContent>
        </Card>
      </section>

      <section className="mt-4 space-y-4">
        <Card>
          <CardHeader>
            <CardTitle>Recent sensor trend</CardTitle>
            <CardDescription>Heart-rate-like values from the active source. Zero values with quality 0 indicate missing telemetry.</CardDescription>
          </CardHeader>
          <CardContent className="h-56">
            {sensorTrend.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={sensorTrend} margin={{ left: -20, right: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="index" fontSize={10} tick={{ fill: "#888" }} />
                  <YAxis fontSize={10} domain={[0, 180]} />
                  <Tooltip formatter={(v) => [`${v} bpm`, "Heart rate (simulated or adapter)"]} />
                  <Line type="monotone" dataKey="value" stroke="#be123c" dot={false} strokeWidth={1.5} />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <EmptyState icon={Activity} title="No telemetry" description="Sensor readings will appear once a device or simulator emits data." />
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Why this indicator was produced</CardTitle>
            <CardDescription>Observations → engineered features → activity prediction → rules → reason codes. No raw JSON.</CardDescription>
          </CardHeader>
          <CardContent>
            {explanation ? (
              <div className="grid gap-5 lg:grid-cols-2">
                <div className="flex flex-wrap gap-1.5 lg:col-span-2">
                  {EXPLANATION_STEPS.map((step, index) => (
                    <span
                      key={step}
                      className={cn(
                        "rounded-md border px-2 py-1 text-[10px] font-medium",
                        index === EXPLANATION_STEPS.length - 1
                          ? "border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300"
                          : "border-border bg-muted/30 text-muted-foreground"
                      )}
                    >
                      {step}
                    </span>
                  ))}
                </div>
                <div className="space-y-5">
                  <section>
                    <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-foreground">
                      <Activity className="h-3.5 w-3.5 text-primary" /> Observed measurements
                    </p>
                    <KeyValueRows values={explanation.observed_measurements as Record<string, unknown>} />
                  </section>
                  <section>
                    <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-foreground">
                      <Sparkles className="h-3.5 w-3.5 text-primary" /> Derived features
                    </p>
                    <KeyValueRows values={explanation.derived_features} />
                  </section>
                  <section>
                    <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-foreground">
                      <ShieldCheck className="h-3.5 w-3.5 text-primary" /> Model prediction
                    </p>
                    <KeyValueRows values={predictionRows} />
                    {topProbabilities.length ? (
                      <div className="mt-3 space-y-2">
                        {topProbabilities.map(([activity, probability]) => (
                          <div key={activity}>
                            <div className="flex items-center justify-between gap-2 text-[10px] text-muted-foreground">
                              <span className="truncate capitalize">{humanize(activity)}</span>
                              <span className="font-medium tabular-nums text-foreground">{(Number(probability) * 100).toFixed(0)}%</span>
                            </div>
                            <ScoreBar value={Number(probability)} max={1} className="mt-1 h-1" />
                          </div>
                        ))}
                      </div>
                    ) : null}
                  </section>
                </div>

                <div className="space-y-5">
                  <section>
                    <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-foreground">
                      <Lightbulb className="h-3.5 w-3.5 text-amber-500" /> Triggered rules
                    </p>
                    {explanation.rule_indicators?.length ? (
                      <ul className="space-y-2">
                        {explanation.rule_indicators.map((rule, index) => {
                          const name = String(rule.rule ?? `Rule ${index + 1}`);
                          const points = Number(rule.points ?? 0);
                          return (
                            <li key={`${name}-${index}`} className="rounded-md border border-border bg-muted/30 p-2.5">
                              <div className="flex items-center justify-between gap-2">
                                <p className="text-xs font-medium">{humanize(name)}</p>
                                <Badge variant={points > 0 ? "warning" : "secondary"}>+{formatValue(points)}</Badge>
                              </div>
                              <p className="mt-1 text-[11px] leading-4 text-muted-foreground">
                                {humanize(String(rule.metric ?? "metric"))}: {formatValue(rule.value)} · threshold {formatValue(rule.threshold)}
                              </p>
                            </li>
                          );
                        })}
                      </ul>
                    ) : (
                      <p className="text-xs text-muted-foreground">No rules triggered for this window. The score starts at a neutral baseline.</p>
                    )}
                  </section>

                  <section>
                    <p className="mb-2 text-xs font-semibold text-foreground">Reason codes</p>
                    {a?.reason_codes?.length ? (
                      <div className="flex flex-wrap gap-1.5">
                        {a.reason_codes.map((code) => (
                          <Badge key={code} variant="outline" className="text-[10px]">{humanize(code)}</Badge>
                        ))}
                      </div>
                    ) : (
                      <p className="text-xs text-muted-foreground">None. No operational flag was raised.</p>
                    )}
                  </section>

                  <section>
                    <p className="mb-2 text-xs font-semibold text-foreground">Recommended actions</p>
                    {explanation.recommended_actions?.length ? (
                      <ul className="list-inside list-disc space-y-1 text-xs text-muted-foreground">
                        {explanation.recommended_actions.map((action, index) => (
                          <li key={`${action}-${index}`}>{action}</li>
                        ))}
                      </ul>
                    ) : (
                      <p className="text-xs text-muted-foreground">None generated automatically. A supervisor decides whether to act.</p>
                    )}
                  </section>
                </div>

                <div className="flex items-start gap-3 rounded-lg border border-amber-500/30 bg-amber-500/5 p-3 lg:col-span-2">
                  <span className="rounded-md bg-amber-500/10 p-1.5 text-amber-600 dark:text-amber-400">
                    <ShieldCheck className="h-4 w-4" />
                  </span>
                  <p className="text-xs leading-5 text-muted-foreground">
                    {explanation.disclaimer ?? "Operational decision support only."}
                  </p>
                </div>
              </div>
            ) : (
              <EmptyState title="No explanation available" description="Explanations are generated when the inference pipeline processes a sensor window." />
            )}
          </CardContent>
        </Card>
      </section>

      <section className="mt-4 grid gap-4 xl:grid-cols-3">
        <Card>
          <CardHeader><CardTitle>Recorded breaks</CardTitle><CardDescription>From persisted break records.</CardDescription></CardHeader>
          <CardContent>
            {historyQ.data?.breaks.length ? (
              <ul className="space-y-2">{historyQ.data.breaks.map((b) => (
                <li key={b.id} className="flex items-center justify-between text-xs">
                  <span className="flex items-center gap-1.5"><Clock className="h-3 w-3 text-muted-foreground" />{b.break_type}</span>
                  <span className="text-muted-foreground">{formatTimestamp(b.started_at)}</span>
                </li>
              ))}</ul>
            ) : <EmptyState title="No recorded breaks" description="Break records are created by simulation presets or supervisors." />}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Alert history</CardTitle></CardHeader>
          <CardContent>
            {historyQ.data?.alerts.length ? (
              <ul className="space-y-2">{historyQ.data.alerts.slice(0, 8).map((al) => (
                <li key={al.id} className="rounded border border-border p-2 text-xs">
                  <div className="flex items-center justify-between"><span className="font-medium">{al.title}</span><Badge variant={al.severity === "high" ? "critical" : "warning"}>{al.severity}</Badge></div>
                  <p className="mt-0.5 text-[10px] text-muted-foreground">{al.status} · {formatRelativeTime(al.triggered_at)}</p>
                </li>
              ))}</ul>
            ) : <EmptyState icon={AlertTriangle} title="No alerts" description="Alerts appear when rules detect sustained indicators or data-quality issues." />}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Recommendations</CardTitle></CardHeader>
          <CardContent>
            {historyQ.data?.recommendations.length ? (
              <ul className="space-y-2">{historyQ.data.recommendations.slice(0, 8).map((r) => (
                <li key={r.id} className="text-xs">
                  <p className="font-medium">{r.title}</p>
                  <p className="text-[10px] text-muted-foreground">{r.status} · priority {r.priority}</p>
                </li>
              ))}</ul>
            ) : <EmptyState title="No recommendations" description="Proposals are generated alongside elevated indicators." />}
          </CardContent>
        </Card>
      </section>
    </>
  );
}
