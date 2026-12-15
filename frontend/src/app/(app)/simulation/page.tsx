"use client";

import { useCallback, useEffect, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent,
  AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Activity, CheckCircle2, FlaskConical, Info, Pause, Play, Radio, RotateCcw, Square } from "lucide-react";
import { apiClient, HttpError } from "@/lib/api-client";
import { z } from "zod";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/layout/page-header";
import { PipelineFlow } from "@/components/explainability/pipeline-flow";
import { StatusIndicator } from "@/components/ui/status-indicator";
import { useLiveEvents } from "@/components/live-event-provider";
import {
  useScenarios, useSimulationEvents, useSimulationSessions, useSimulationStatus,
} from "@/hooks/use-api";
import { formatRelativeTime } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import type { SimulationConfigInput, SimulationSession } from "@/types/hf";

const configSchema = z.object({
  name: z.string().min(2).max(80),
  worker_count: z.number().int().min(1).max(100),
  departments: z.number().int().min(1).max(5),
  duration_minutes: z.number().int().min(1).max(120),
  speed_multiplier: z.number().min(0.5).max(10),
  missing_data_rate: z.number().min(0).max(0.5),
  noise_level: z.number().min(0).max(1),
});

type FormState = z.infer<typeof configSchema>;

const DEFAULTS: FormState = {
  name: "Demo Shift",
  worker_count: 6,
  departments: 2,
  duration_minutes: 5,
  speed_multiplier: 4,
  missing_data_rate: 0.02,
  noise_level: 0.05,
};

// 10 sensor channels from the simulation generator
const CHANNEL_NAMES = [
  "imu_hand_acc1_x",
  "imu_hand_acc1_y",
  "imu_hand_acc1_z",
  "imu_hand_gyro_x",
  "imu_hand_gyro_y",
  "imu_hand_gyro_z",
  "imu_chest_acc1_x",
  "imu_chest_acc1_y",
  "imu_chest_acc1_z",
  "heart_rate",
];

// Activity profiles: (acceleration scale, gyro scale, heart-rate target)
const ACTIVITY_PROFILES: Record<string, [number, number, number]> = {
  lying: [0.15, 0.02, 66],
  sitting: [0.35, 0.04, 72],
  standing: [0.9, 0.08, 82],
  walking: [3.2, 0.35, 104],
  running: [8.5, 0.9, 148],
  cycling: [5.0, 0.55, 128],
};

const SIMULATION_STEPS = [
  { label: "Configure", detail: "Workers, scenario and reproducible seed" },
  { label: "Start", detail: "Bounded local run, one active session" },
  { label: "Watch", detail: "Live events plus persisted records" },
  { label: "Review", detail: "Alerts, reason codes and proposals" },
  { label: "Reset", detail: "Delete only this session's demo data" },
];

const TOOLTIP_STYLE = {
  background: "hsl(var(--popover))",
  border: "1px solid hsl(var(--border))",
  borderRadius: "0.5rem",
  color: "hsl(var(--popover-foreground))",
  fontSize: "11px",
} as const;

const riskVariant = (level?: string): "critical" | "warning" | "safe" =>
  level === "high" || level === "elevated" ? "critical" : level === "moderate" ? "warning" : "safe";

export default function SimulationPage() {
  const queryClient = useQueryClient();
  const [form, setForm] = useState<FormState>(DEFAULTS);
  const [scenario, setScenario] = useState("normal");
  const [seed, setSeed] = useState("42");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [resetOpen, setResetOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const live = useLiveEvents();

  const sessionsQ = useSimulationSessions(5000);
  const scenariosQ = useScenarios();
  const statusQ = useSimulationStatus(sessionId, 2000);
  const eventsQ = useSimulationEvents(sessionId, 2000);
  const session: SimulationSession | undefined = statusQ.data;
  const active = session?.status === "running" || session?.status === "paused" || session?.status === "pending";
  const currentStep = !session
    ? 0
    : session.status === "running"
      ? 2
      : session.status === "paused" || session.status === "pending"
        ? 1
        : 3;

  // A recent-session chip can point at a reset/deleted session. Drop it instead
  // of polling a missing id and emitting repeated 404 console errors.
  useEffect(() => {
    if (!(statusQ.error instanceof HttpError) || statusQ.error.status !== 404) return;
    queryClient.removeQueries({ queryKey: ["simulation-status", sessionId] });
    queryClient.removeQueries({ queryKey: ["simulation-events", sessionId] });
    setSessionId(null);
    queryClient.invalidateQueries({ queryKey: ["simulation-sessions"] });
  }, [statusQ.error, queryClient, sessionId]);

  const refresh = useCallback(() => {
    // Do not invalidate status/events here: after a reset the old session id is
    // already deleted, and an invalidate would refetch it before state clears.
    queryClient.invalidateQueries({ queryKey: ["simulation-sessions"] });
    queryClient.invalidateQueries({ queryKey: ["overview"] });
    queryClient.invalidateQueries({ queryKey: ["workforce"] });
    queryClient.invalidateQueries({ queryKey: ["alerts"] });
    queryClient.invalidateQueries({ queryKey: ["recommendations"] });
  }, [queryClient]);

  const useAction = (path: (id: string) => string, successMessage: string) =>
    useMutation({
      mutationFn: ({ id, body }: { id: string; body?: unknown }) =>
        apiClient.post<SimulationSession>(path(id), body),
      onSuccess: (data) => {
        toast.success(successMessage);
        setError(null);
        if (data?.id) {
          const id = String(data.id);
          setSessionId(id);
          // Reflect pause/resume/stop immediately; refetch interval remains the fallback.
          queryClient.invalidateQueries({ queryKey: ["simulation-status", id] });
          queryClient.invalidateQueries({ queryKey: ["simulation-events", id] });
        }
        refresh();
      },
      onError: (err) => {
        const message = err instanceof Error ? err.message : "Action failed";
        setError(message);
        toast.error(message);
      },
    });

  // Query parameters are appended explicitly because the POST helper takes a JSON body only.
  const start = async () => {
    const parsed = configSchema.safeParse(form);
    if (!parsed.success) {
      const message = parsed.error.issues[0]?.message ?? "Invalid configuration";
      setError(message);
      toast.error(message);
      return;
    }
    try {
      const qs = new URLSearchParams({ scenario, seed });
      const result = await apiClient.post<{ session_id: string }>(`/simulation/start?${qs.toString()}`, parsed.data);
      setSessionId(result.session_id);
      setError(null);
      toast.success("Simulation started");
      refresh();
    } catch (err) {
      const message = err instanceof Error ? err.message : "Could not start simulation";
      setError(message);
      toast.error(message);
    }
  };

  const pauseMutation = useAction((id) => `/simulation/${id}/pause`, "Simulation paused");
  const resumeMutation = useAction((id) => `/simulation/${id}/resume`, "Simulation resumed");
  const stopMutation = useAction((id) => `/simulation/${id}/stop`, "Simulation stopped — history preserved");

  const resetMutation = useMutation({
    mutationFn: (id: string) => apiClient.post(`/simulation/${id}/reset?confirm=true`),
    onSuccess: (_data, id) => {
      toast.success("Demo data for this session was deleted");
      setResetOpen(false);
      queryClient.removeQueries({ queryKey: ["simulation-status", id] });
      queryClient.removeQueries({ queryKey: ["simulation-events", id] });
      setSessionId(null);
      refresh();
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Reset failed"),
  });

  const act = (kind: "pause" | "resume" | "stop") => {
    if (!sessionId) return;
    if (kind === "pause") pauseMutation.mutate({ id: sessionId });
    if (kind === "resume") resumeMutation.mutate({ id: sessionId });
    if (kind === "stop") stopMutation.mutate({ id: sessionId });
  };

  const field = (key: keyof FormState, label: string, opts?: { step?: string; max?: number; min?: number }) => (
    <div>
      <Label htmlFor={key}>{label}</Label>
      <Input
        id={key}
        type="number"
        step={opts?.step ?? "1"}
        value={form[key] as number}
        min={opts?.min}
        max={opts?.max}
        onChange={(e) => setForm((prev) => ({ ...prev, [key]: Number(e.target.value) }))}
        className="mt-1"
      />
    </div>
  );

  const activityCounts: Record<string, number> = {};
  for (const e of eventsQ.data?.items ?? []) {
    const key = e.activity ?? "unknown";
    activityCounts[key] = (activityCounts[key] ?? 0) + 1;
  }
  const activityData = Object.entries(activityCounts).map(([name, value]) => ({ name, value }));

  return (
    <>
      <PageHeader
        title="Live simulation"
        description="Create synthetic workers, watch them pass through the same inference path, then stop or reset the run. Every generated value is SIMULATED."
        badge={<Badge variant="simulated"><FlaskConical className="mr-1 h-3 w-3" />SIMULATED DATA</Badge>}
      />

      <Card className="mb-5">
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 pb-3">
          <div>
            <CardTitle>One bounded run, five visible steps</CardTitle>
            <CardDescription>The highlighted step follows the selected session's state.</CardDescription>
          </div>
          <Badge variant="outline" className="text-[10px]">Step {currentStep + 1} of {SIMULATION_STEPS.length}</Badge>
        </CardHeader>
        <CardContent className="pb-4">
          <PipelineFlow steps={SIMULATION_STEPS} compact activeIndex={currentStep} />
        </CardContent>
      </Card>

      {error ? (
        <div className="mb-4 rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-800 dark:border-red-900 dark:bg-red-950/50 dark:text-red-200" role="alert">
          {error}
        </div>
      ) : null}

      <section className="grid gap-4 xl:grid-cols-[360px_1fr]">
        <Card>
          <CardHeader>
            <CardTitle>Run configuration</CardTitle>
            <CardDescription>Bounds are enforced server-side. Seed makes a run reproducible.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            <fieldset className="space-y-3">
              <legend className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">Run setup</legend>
              <div>
                <Label htmlFor="name">Run name</Label>
                <Input id="name" value={form.name} maxLength={80}
                  onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))} className="mt-1" />
              </div>
              <div className="grid grid-cols-2 gap-3">
                {field("worker_count", "Workers", { min: 1, max: 100 })}
                {field("departments", "Departments", { min: 1, max: 5 })}
                {field("duration_minutes", "Duration (min)", { min: 1, max: 120 })}
                {field("speed_multiplier", "Speed (×)", { step: "0.5", min: 0.5, max: 10 })}
              </div>
              <div>
                <Label htmlFor="scenario">Scenario preset</Label>
                <select id="scenario" value={scenario} onChange={(e) => setScenario(e.target.value)}
                  className="control mt-1 w-full">
                  {(scenariosQ.data?.items ?? [{ key: "normal", name: "Normal shift" }]).map((s) => (
                    <option key={s.key} value={s.key}>{s.name}</option>
                  ))}
                </select>
                <p className="mt-1 text-[11px] text-muted-foreground">
                  {scenariosQ.data?.items.find((s) => s.key === scenario)?.description}
                </p>
              </div>
              <div>
                <Label htmlFor="seed">Random seed</Label>
                <Input id="seed" type="number" min={0} value={seed} onChange={(e) => setSeed(e.target.value)} className="mt-1" />
                <p className="mt-1 text-[11px] text-muted-foreground">Same seed + settings reproduce the same run.</p>
              </div>
            </fieldset>

            <fieldset className="space-y-3 border-t border-border pt-4">
              <legend className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">Data conditions</legend>
              <div className="grid grid-cols-2 gap-3">
                {field("missing_data_rate", "Missing rate", { step: "0.01", min: 0, max: 0.5 })}
                {field("noise_level", "Sensor noise", { step: "0.01", min: 0, max: 1 })}
              </div>
              <p className="flex items-start gap-1.5 text-[11px] leading-4 text-muted-foreground">
                <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                Defaults keep the demo mild. Server-side bounds are always enforced.
              </p>
            </fieldset>

            <div className="border-t border-border pt-4">
              <Button className="w-full" onClick={() => void start()} disabled={active}>
                <Play className="h-4 w-4" /> {active ? "Simulation active" : "Start simulation"}
              </Button>
              <p className="mt-2 text-[11px] text-muted-foreground">
                Maximum workers: {sessionsQ.data?.max_workers ?? 100}. One active session per organization.
              </p>
            </div>
          </CardContent>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <CardTitle>Session control</CardTitle>
                <CardDescription>Stopping generation never deletes history; reset explicitly removes only this session's demo data.</CardDescription>
              </div>
              <div className="flex items-center gap-2" aria-live="polite">
                {session ? <StatusIndicator status={session.status} label={session.status} /> : <Badge variant="outline">No session selected</Badge>}
                {sessionId ? (
                  <Button variant="ghost" size="sm" onClick={() => setSessionId(null)}>Clear selection</Button>
                ) : null}
              </div>
            </CardHeader>
            <CardContent>
              <div className="mb-4 grid gap-3 sm:grid-cols-4">
                {[
                  { label: "Events generated", value: session?.events_generated ?? 0, icon: CheckCircle2 },
                  { label: "Events / tick", value: session?.throughput_last_tick ?? 0, icon: Radio },
                  { label: "Ticks completed", value: session?.ticks_completed ?? 0, icon: Info },
                  { label: "Workers", value: session?.worker_count ?? form.worker_count, icon: FlaskConical },
                ].map((kpi) => (
                  <div key={kpi.label} className="metric-tile">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-[10px] uppercase tracking-wider text-muted-foreground">{kpi.label}</p>
                      <kpi.icon className="h-3.5 w-3.5 text-primary" />
                    </div>
                    <p className="mt-1 text-xl font-semibold tabular-nums">{kpi.value}</p>
                  </div>
                ))}
              </div>
              <div className="flex flex-wrap gap-2">
                <Button variant="outline" size="sm" onClick={() => act("pause")} disabled={!sessionId || session?.status !== "running"}>
                  <Pause className="h-3.5 w-3.5" /> Pause
                </Button>
                <Button variant="outline" size="sm" onClick={() => act("resume")} disabled={!sessionId || session?.status !== "paused"}>
                  <Play className="h-3.5 w-3.5" /> Resume
                </Button>
                <Button variant="outline" size="sm" onClick={() => act("stop")} disabled={!sessionId || !active}>
                  <Square className="h-3.5 w-3.5" /> Stop
                </Button>
                <Button variant="destructive" size="sm" onClick={() => setResetOpen(true)} disabled={!sessionId}>
                  <RotateCcw className="h-3.5 w-3.5" /> Reset demo data
                </Button>
              </div>
              {sessionsQ.data?.items.length ? (
                <div className="mt-4 border-t border-border pt-3">
                  <p className="mb-2 text-[11px] font-medium text-muted-foreground">Recent sessions</p>
                  <div className="grid gap-2 sm:grid-cols-2">
                    {sessionsQ.data.items.slice(0, 6).map((s) => (
                      <button
                        key={s.id}
                        type="button"
                        onClick={() => setSessionId(s.id)}
                        className={cn(
                          "flex items-center justify-between gap-2 rounded-md border px-2.5 py-1.5 text-left text-[11px] transition-colors",
                          sessionId === s.id
                            ? "border-primary bg-primary/10"
                            : "border-border hover:border-primary/40 hover:bg-accent"
                        )}
                      >
                        <span className="min-w-0 truncate">{s.name}</span>
                        <StatusIndicator status={s.status} label={s.status} className="shrink-0 text-[10px]" />
                      </button>
                    ))}
                  </div>
                </div>
              ) : null}
            </CardContent>
          </Card>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle>Generated activity mix</CardTitle>
                  <CardDescription>From the last 50 in-memory events.</CardDescription>
                </div>
                <Badge variant="outline" className="text-[10px]">Live</Badge>
              </CardHeader>
              <CardContent className="h-56">
                {activityData.length ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={activityData} margin={{ left: -20 }}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="name" fontSize={10} />
                      <YAxis fontSize={10} allowDecimals={false} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} formatter={(v) => [`${v} events`, "Count"]} />
                      <Bar dataKey="value" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState
                    icon={FlaskConical}
                    title="No events yet"
                    description="Start the simulator to see a live activity distribution."
                  />
                )}
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle>Recent sensor events</CardTitle>
                  <CardDescription>WebSocket status: {live.status} · {live.eventCount} live envelopes received.</CardDescription>
                </div>
                <StatusIndicator status={live.status} label={live.status} />
              </CardHeader>
              <CardContent className="max-h-56 overflow-y-auto">
                {eventsQ.data?.items.length ? (
                  <ul className="divide-y divide-border text-xs">
                    {eventsQ.data.items.slice(0, 20).map((e, i) => (
                      <li key={`${e.assessment_id}-${i}`} className="flex items-center justify-between gap-2 rounded px-1 py-2 transition-colors hover:bg-muted/30">
                        <span className="flex min-w-0 items-center gap-1.5">
                          <span className="truncate capitalize">{e.activity ?? "unknown"}</span>
                          {e.is_simulated ? (
                            <Badge variant="simulated" className="shrink-0 text-[9px]">SIM</Badge>
                          ) : null}
                        </span>
                        <Badge variant={riskVariant(e.risk_level ?? undefined)} className="shrink-0 text-[10px]">
                          {e.risk_level ?? "—"} {e.risk_score?.toFixed(0) ?? ""}
                        </Badge>
                        <span className="shrink-0 text-[10px] text-muted-foreground">{e.timestamp ? formatRelativeTime(e.timestamp) : ""}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <EmptyState
                    icon={Activity}
                    title="No events yet"
                    description="Assessments will appear here as the simulation ticks."
                  />
                )}
              </CardContent>
            </Card>

          <Card className="mt-4">
            <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle>Sensor channel patterns</CardTitle>
                <CardDescription>Each activity produces distinctive sensor signatures across 10 channels (accelerometers + gyroscope + heart rate).</CardDescription>
              </div>
            </CardHeader>
            <CardContent className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <div style={{ width: "100%", height: "100%" }}>
                  <svg aria-hidden="true" className="block mx-auto" style={{ width: "100%", height: "100%" }}>
                    <defs>
                      <clipPath id="chart-area">
                        <rect width="100%" height="100%" />
                      </clipPath>
                    </defs>
                    <g clipPath="url(#chart-area)">
                      {CHANNEL_NAMES.map((ch, ci) => {
                        const profile = ACTIVITY_PROFILES["walking"];
                        if (!profile) return null;
                        const [acc_scale, gyro_scale, hr_target] = profile;
                        const t = ci / 20;
                        const phase = t * 2;
                        const acc_val = acc_scale * Math.sin(phase + ci * 0.3);
                        const gyro_val = gyro_scale * Math.cos(phase * 0.7 + ci * 0.2);
                        const hr_val = hr_target;
                        const y = 50 - (acc_val + gyro_val * 0.5 + hr_val * 0.02) * 30 / Math.max(acc_scale + gyro_scale + hr_target * 0.02, 1);
                        const color = ci < 5 ? "#eab308" : "#3b82f6";
                        return (
                          <path
                            key={ch}
                            d={`M 0 ${50} C ${ci * 10 + 5} ${y} ${ci * 10 + 5} ${50} ${(ci + 1) * 10 - 5} ${50}`}
                            stroke={color}
                            strokeWidth={2}
                            fill="none"
                          />
                        );
                      })}
                    </g>
                  </svg>
                  <p className="mt-2 text-[10px] text-center text-muted-foreground">
                    Activity: walking
                  </p>
                </div>
              </ResponsiveContainer>
            </CardContent>
          </Card>
          </div>
        </div>
      </section>

      <AlertDialog open={resetOpen} onOpenChange={setResetOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete this session's demo data?</AlertDialogTitle>
            <AlertDialogDescription>
              This stops the session and deletes only records generated by this simulation session. This cannot be undone.
              Historical data from other sessions is preserved.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => {
                if (!sessionId) return;
                const id = sessionId;
                // Disable status/event polling before the backend deletes this session.
                setSessionId(null);
                resetMutation.mutate(id, {
                  onError: () => {
                    setSessionId(id);
                    setResetOpen(true);
                  },
                });
              }}
            >
              Delete demo data
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}
