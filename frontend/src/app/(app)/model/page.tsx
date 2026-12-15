"use client";

import Link from "next/link";
import {
  AlertTriangle, ArrowUpRight, BookOpen, CheckCircle2, Database, FlaskConical,
  Gauge, Lightbulb, ShieldCheck, Sparkles,
} from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/layout/page-header";
import { PipelineFlow } from "@/components/explainability/pipeline-flow";
import { ScoreBar } from "@/components/explainability/score-bar";
import { StatusIndicator } from "@/components/ui/status-indicator";
import { PIPELINE_STEPS } from "@/components/navigation/nav-config";
import { useSettings } from "@/hooks/use-api";
import { cn } from "@/lib/utils";

// Mirrors the verified generated reports in ml/reports/ (2026-11-26).
const METRICS = {
  accuracy: 0.8576,
  macroPrecision: 0.8741,
  macroRecall: 0.8523,
  macroF1: 0.8531,
  weightedF1: 0.8566,
  meanLatencyMs: 111.184,
  p50LatencyMs: 110.434,
  p95LatencyMs: 129.473,
};

const DATASET = {
  source: "UCI PAMAP2",
  features: 73,
  windows: "15,207 total · 11,360 train · 3,847 test",
  split: "Subject-independent · train [101–106, 109] · test [107, 108]",
  activities: 10,
  version: "pamap2-rf-v1.0.0",
};

const PER_CLASS = [
  { activity: "cycling", f1: 0.9778, support: 480 },
  { activity: "running", f1: 0.9351, support: 200 },
  { activity: "walking", f1: 0.9323, support: 650 },
  { activity: "sitting", f1: 0.942, support: 350 },
  { activity: "ascending_stairs", f1: 0.887, support: 292 },
  { activity: "rope_jumping", f1: 0.8662, support: 87 },
  { activity: "nordic_walking", f1: 0.8588, support: 575 },
  { activity: "lying", f1: 0.8, support: 496 },
  { activity: "standing", f1: 0.669, support: 508 },
  { activity: "descending_stairs", f1: 0.6626, support: 209 },
];

const TOP_FEATURES = [
  { feature: "imu_chest_acc1_z__mean", shap: 0.014013 },
  { feature: "imu_chest_acc1_y__max", shap: 0.011226 },
  { feature: "imu_chest_acc1_y__energy", shap: 0.010717 },
  { feature: "heart_rate__energy", shap: 0.010624 },
  { feature: "heart_rate__mean", shap: 0.010429 },
];

const percent = (value: number) => `${(value * 100).toFixed(2)}%`;
const yesNo = (value: unknown) => (value ? "Yes" : "No");
const CLASS_ORDER = [...PER_CLASS].sort((a, b) => b.f1 - a.f1);
const MAX_SHAP = Math.max(...TOP_FEATURES.map((item) => item.shap));
// Random classifier baseline: expected F1 ~ 1/activities for balanced classes
const RANDOM_F1 = 1 / DATASET.activities; // ~0.1 for 10 classes

export default function ModelPage() {
  const settingsQ = useSettings();
  const ai = settingsQ.data?.ai ?? {};

  return (
    <>
      <PageHeader
        title="Model details"
        description="The activity classifier behind every indicator: what trained it, how it was tested, and how a decision is explained."
        badge={<Badge variant="secondary">{DATASET.version}</Badge>}
        actions={
          <Button variant="outline" size="sm" asChild>
            <Link href="/simulation"><FlaskConical className="mr-1 h-3.5 w-3.5" />Try it live</Link>
          </Button>
        }
      />

      <Card className="hero-surface border-primary/25 bg-transparent">
        <CardContent className="p-5 lg:p-6">
          <Badge variant="outline" className="text-[10px] uppercase tracking-wider">Plain-language summary</Badge>
          <h2 className="mt-3 max-w-3xl text-xl font-semibold leading-snug tracking-tight sm:text-2xl">
            The model reads 73 numbers from a 10-channel sensor window and names the activity. Rules then turn
            that activity into an explainable workload indicator — not a diagnosis.
          </h2>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-muted-foreground">
            A fitted scaler is applied before prediction and SHAP explanation. The same inference service runs
            for simulated and adapter-ingested data; only the source label changes.
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            {["10 labelled activities", "73 features per window", "Subject-independent holdout"].map((fact) => (
              <span key={fact} className="rounded-md border border-border/80 bg-background/60 px-2.5 py-1 text-[11px] text-muted-foreground">
                {fact}
              </span>
            ))}
          </div>
        </CardContent>
      </Card>

      <section className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Processing pipeline</CardTitle>
            <CardDescription>Every step is persisted or visible in the UI.</CardDescription>
          </CardHeader>
          <CardContent>
            <PipelineFlow steps={PIPELINE_STEPS} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Training data</CardTitle>
            <CardDescription>Verified from the generated ML reports.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            {[
              { icon: Database, label: "Source", value: DATASET.source },
              { icon: Sparkles, label: "Features", value: `${DATASET.features} (10 channels × 7 stats + 3 correlations)` },
              { icon: BookOpen, label: "Windows", value: DATASET.windows },
              { icon: Gauge, label: "Split", value: DATASET.split },
              { icon: CheckCircle2, label: "Activities", value: `${DATASET.activities} labelled classes` },
            ].map((row) => (
              <div key={row.label} className="flex items-start gap-2 rounded-md border border-border bg-muted/30 p-2.5">
                <row.icon className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary" />
                <div className="min-w-0">
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">{row.label}</p>
                  <p className="mt-0.5 text-xs text-foreground">{row.value}</p>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </section>

      <section className="mt-4">
        <Card>
          <CardHeader>
            <CardTitle>Held-out metrics</CardTitle>
            <CardDescription>
              Test subjects 107 and 108 were never used for training. Values are observations, not production guarantees.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {[
              { label: "Accuracy", value: percent(METRICS.accuracy), note: "All classes combined" },
              { label: "Macro F1", value: percent(METRICS.macroF1), note: "Primary metric" },
              { label: "Macro precision", value: percent(METRICS.macroPrecision), note: "Average across classes" },
              { label: "Macro recall", value: percent(METRICS.macroRecall), note: "Average across classes" },
              { label: "Weighted F1", value: percent(METRICS.weightedF1), note: "Support-weighted" },
              { label: "Mean latency", value: `${METRICS.meanLatencyMs.toFixed(1)} ms`, note: "Local, single window" },
              { label: "p50 latency", value: `${METRICS.p50LatencyMs.toFixed(1)} ms`, note: "Local, single window" },
              { label: "p95 latency", value: `${METRICS.p95LatencyMs.toFixed(1)} ms`, note: "Target <15 ms not met" },
            ].map((metric) => {
              const featured = metric.label === "Accuracy" || metric.label === "Macro F1";
              const warning = metric.label.includes("p95");
              return (
                <div
                  key={metric.label}
                  className={cn(
                    "metric-tile",
                    featured && "border-primary/40 bg-primary/5",
                    warning && "border-amber-500/40 bg-amber-500/5"
                  )}
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">{metric.label}</p>
                    {featured ? <Badge variant="secondary" className="text-[9px]">Headline</Badge> : null}
                    {warning ? <AlertTriangle className="h-3.5 w-3.5 text-amber-500" aria-label="Target not met" /> : null}
                  </div>
                  <p className="mt-2 text-2xl font-semibold tracking-tight tabular-nums">{metric.value}</p>
                  <p className="mt-0.5 text-[11px] text-muted-foreground">{metric.note}</p>
                </div>
              );
            })}
          </CardContent>
        </Card>
      </section>

      <section className="mt-4">
        <Card className="mt-3 border-primary/20 bg-primary/5">
          <CardHeader>
            <CardTitle>Random classifier benchmark</CardTitle>
            <CardDescription>Comparing against random guessing ({DATASET.activities} activities → expected F1 ≈ 1/{DATASET.activities}).</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {PER_CLASS.map((row) => (
              <div key={row.activity} className="metric-tile">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground"> {row.activity.replace(/_/g, " ")}</p>
                <p className="mt-1 break-words text-sm font-medium">SHAP: {row.f1.toFixed(3)} vs random {RANDOM_F1.toFixed(3)}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      </section>

      <section className="mt-4">
        <Card>
          <CardHeader>
            <CardTitle>ML pipeline &amp; data processing</CardTitle>
            <CardDescription>How the model turns raw sensor windows into activity predictions.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <div className="rounded-md border border-border bg-muted/30 p-3">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">Windowing</p>
                <p className="mt-1 text-xs leading-relaxed">
                  Raw sensor streams are segmented into fixed-width windows (typically 1–2 seconds
                  with overlap). Each window becomes a 73‑dimensional feature vector (10 channels × 7
                  statistical features + 3 correlation features).
                </p>
              </div>
              <div className="rounded-md border border-border bg-muted/30 p-3">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">Scaling</p>
                <p className="mt-1 text-xs leading-relaxed">
                  A fitted StandardScaler (trained on the training fold only) centres and scales each
                  feature. This step is critical — using a future‑fold scaler would inflate metrics.
                </p>
              </div>
              <div className="rounded-md border border-border bg-muted/30 p-3">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">Model inference</p>
                <p className="mt-1 text-xs leading-relaxed">
                  A Random Forest classifier (trained on subject‑independent holdout) predicts the
                  activity class. Inference runs locally; latency benchmarks report p95 &lt; 15 ms target
                  was not met experimentally.
                </p>
              </div>
            </div>
            <div className="mt-4 rounded-md border border-border bg-muted/30 p-3">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">Hold‑out evaluation</p>
              <p className="mt-1 text-xs leading-relaxed">
                Subjects 107 and 108 are excluded from training. Their windows form the test set.
                Metrics (accuracy, macro F1, precision, recall) are reported on this held‑out set only.
                Values are observations, not production guarantees.
              </p>
            </div>
          </CardContent>
        </Card>
      </section>

      <section className="mt-4 grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Per-class F1</CardTitle>
            <CardDescription>Sorted by F1. Standing and descending stairs are the weakest classes with similar sensor signatures.</CardDescription>
          </CardHeader>
          <CardContent>
            <table className="w-full text-left text-xs">
              <thead className="text-[10px] uppercase tracking-wider text-muted-foreground">
                <tr>
                  <th className="pb-2 font-medium">Activity</th>
                  <th className="pb-2 font-medium">F1</th>
                  <th className="pb-2 font-medium">Relative</th>
                  <th className="pb-2 text-right font-medium">Support</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {CLASS_ORDER.map((row) => (
                  <tr key={row.activity} className="transition-colors hover:bg-muted/20">
                    <td className="py-1.5 capitalize">{row.activity.replace(/_/g, " ")}</td>
                    <td className="py-1.5 font-medium tabular-nums">{row.f1.toFixed(3)}</td>
                    <td className="w-28 py-1.5">
                      <ScoreBar
                        value={row.f1}
                        tone={row.f1 >= 0.9 ? "emerald" : row.f1 >= 0.8 ? "primary" : "amber"}
                      />
                    </td>
                    <td className="py-1.5 text-right tabular-nums text-muted-foreground">{row.support}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Explainability</CardTitle>
            <CardDescription>SHAP shows which features moved the prediction; rules show why an indicator was raised.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">Top global features · mean |SHAP|</p>
              <div className="mt-3 space-y-3">
                {TOP_FEATURES.map((row, index) => (
                  <div key={row.feature} className="grid grid-cols-[1.25rem_minmax(0,1fr)_3rem] items-center gap-2 text-xs">
                    <span className="text-[10px] tabular-nums text-muted-foreground">{index + 1}</span>
                    <div className="min-w-0">
                      <p className="truncate font-mono text-[11px]" title={row.feature}>{row.feature}</p>
                      <ScoreBar value={row.shap} max={MAX_SHAP} tone="indigo" className="mt-1.5" />
                    </div>
                    <span className="text-right tabular-nums text-muted-foreground">{row.shap.toFixed(4)}</span>
                  </div>
                ))}
              </div>
            </div>
            <div className="rounded-md border border-border bg-muted/30 p-3 text-xs leading-5 text-muted-foreground">
              <p className="flex items-center gap-1.5 font-semibold text-foreground">
                <Lightbulb className="h-3.5 w-3.5 text-amber-500" /> How to read an individual explanation
              </p>
              <p className="mt-1">
                Open a worker profile to see observed measurements, derived features, SHAP-backed feature
                contributions, triggered rules and reason codes for that exact window.
              </p>
              <Button variant="ghost" size="sm" className="mt-2 justify-start px-0" asChild>
                <Link href="/workers">Open worker directory <ArrowUpRight className="ml-1 h-3 w-3" /></Link>
              </Button>
            </div>
          </CardContent>
        </Card>
      </section>

      <section className="mt-4">
        <Card>
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle>Runtime model state</CardTitle>
              <CardDescription>Read from the running backend, not hard-coded.</CardDescription>
            </div>
            <StatusIndicator status={ai.loaded ? "active" : "offline"} label={ai.loaded ? "Model loaded" : "Not loaded"} />
          </CardHeader>
          <CardContent className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { label: "Loaded", value: yesNo(ai.loaded) },
              { label: "Version", value: String(ai.model_version ?? "—") },
              { label: "Framework", value: String(ai.framework ?? "—") },
              { label: "Model class", value: String(ai.model_class ?? "—") },
              { label: "Features", value: String(ai.feature_count ?? "—") },
              { label: "Scaler loaded", value: yesNo(ai.scaler_loaded) },
              { label: "Classes", value: Array.isArray(ai.classes) ? String(ai.classes.length) : "—" },
              { label: "Configured version", value: String(ai.model_version_configured ?? "—") },
            ].map((item) => (
              <div key={item.label} className="metric-tile">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">{item.label}</p>
                <p className="mt-1 break-words text-sm font-medium">{item.value}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      </section>

      <Card className="mt-5 border-amber-500/30 bg-amber-500/5">
        <CardContent className="flex items-start gap-3 p-4">
          <span className="rounded-lg bg-amber-500/10 p-2 text-amber-600 dark:text-amber-400">
            <AlertTriangle className="h-4 w-4" />
          </span>
          <div>
            <p className="flex items-center gap-1.5 text-sm font-semibold"><ShieldCheck className="h-4 w-4 text-emerald-500" /> Read this before using the numbers</p>
            <ul className="mt-2 grid gap-1.5 text-xs leading-5 text-muted-foreground sm:grid-cols-3">
              <li>• Benchmarks use a small public dataset of healthy subjects in controlled conditions.</li>
              <li>• The workload indicator is heuristic and non-clinical.</li>
              <li>• Local p95 did not meet the experimental &lt;15 ms target.</li>
            </ul>
          </div>
        </CardContent>
      </Card>
    </>
  );
}
