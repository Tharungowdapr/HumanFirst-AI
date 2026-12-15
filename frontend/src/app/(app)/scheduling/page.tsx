"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Check, X } from "lucide-react";
import { apiClient } from "@/lib/api-client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { PageHeader } from "@/components/layout/page-header";
import { useRecommendations } from "@/hooks/use-api";
import { formatRelativeTime } from "@/lib/formatters";
import { useAuth } from "@/features/authentication/auth-provider";
import { hasPermission } from "@/lib/permissions";
import type { Recommendation } from "@/types/hf";

interface Shift { id: string; name: string; start_time: string; end_time: string; is_active: boolean }
interface TaskItem { id: string; name: string; physical_demand_level: string; required_skills: string[] }
interface Assignment { id: string; worker_name: string; task: string; status: string; assigned_at: string }

export default function SchedulingPage() {
  const { user } = useAuth();
  const client = useQueryClient();
  const [filter, setFilter] = useState<string | undefined>("pending");
  const [selected, setSelected] = useState<{ rec: Recommendation; approved: boolean } | null>(null);
  const [reviewNote, setReviewNote] = useState("");
  const recsQ = useRecommendations(filter, 10000);
  const shiftsQ = useQuery({ queryKey: ["shifts"], queryFn: () => apiClient.get<Shift[]>("/scheduling/shifts") });
  const tasksQ = useQuery({ queryKey: ["tasks"], queryFn: () => apiClient.get<{ items: TaskItem[] }>("/scheduling/tasks") });
  const assignmentsQ = useQuery({ queryKey: ["assignments"], queryFn: () => apiClient.get<{ items: Assignment[] }>("/scheduling/assignments") });

  const decide = useMutation({
    mutationFn: ({ id, approved, note }: { id: string; approved: boolean; note: string }) =>
      apiClient.post(`/scheduling/recommendations/${id}/${approved ? "approve" : "reject"}`, { review_note: note }),
    onSuccess: (_, vars) => {
      toast.success(vars.approved ? "Proposal approved; audit event recorded" : "Proposal rejected; audit event recorded");
      setSelected(null);
      setReviewNote("");
      client.invalidateQueries({ queryKey: ["recommendations"] });
      client.invalidateQueries({ queryKey: ["overview"] });
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Decision failed"),
  });

  const canDecide = hasPermission(user?.role, "scheduling:manage");

  return (
    <>
      <PageHeader
        title="Adaptive scheduling"
        description="The system proposes break timing and task rotations; supervisors decide. No automatic reassignment or override of mandatory policies occurs."
      />

      <Tabs defaultValue="proposals">
        <TabsList>
          <TabsTrigger value="proposals">Proposals ({recsQ.data?.pending_count ?? 0})</TabsTrigger>
          <TabsTrigger value="assignments">Task assignments</TabsTrigger>
          <TabsTrigger value="shifts">Shifts & tasks</TabsTrigger>
        </TabsList>

        <TabsContent value="proposals" className="mt-4 space-y-4">
          <div className="flex items-center gap-2">
            <label htmlFor="rec-status" className="text-xs text-muted-foreground">Status</label>
            <select id="rec-status" value={filter ?? ""} onChange={(e) => setFilter(e.target.value || undefined)}
              className="h-8 rounded-md border border-input bg-card px-2 text-xs">
              <option value="pending">Pending</option><option value="approved">Approved</option>
              <option value="rejected">Rejected</option><option value="">All</option>
            </select>
          </div>
          {recsQ.data?.items.length ? (
            <div className="grid gap-3 lg:grid-cols-2">
              {recsQ.data.items.map((rec) => (
                <Card key={rec.id}>
                  <CardHeader className="pb-2">
                    <div className="flex items-start justify-between gap-2">
                      <CardTitle className="text-sm">{rec.title}</CardTitle>
                      <Badge variant={rec.status === "pending" ? "warning" : rec.status === "approved" ? "safe" : "secondary"} className="capitalize">{rec.status}</Badge>
                    </div>
                    <CardDescription className="font-mono text-[10px]">{rec.recommendation_type} · priority {rec.priority}</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <p className="text-xs leading-6 text-muted-foreground">{rec.rationale}</p>
                    <p className="mt-2 text-[10px] text-muted-foreground">Worker {rec.worker_id.slice(0, 8)}… · {formatRelativeTime(rec.created_at)}</p>
                    {rec.status === "pending" && canDecide ? (
                      <div className="mt-3 flex gap-2">
                        <Button size="sm" disabled={decide.isPending} onClick={() => setSelected({ rec, approved: true })}>
                          <Check className="h-3.5 w-3.5" /> Approve
                        </Button>
                        <Button size="sm" variant="outline" disabled={decide.isPending} onClick={() => setSelected({ rec, approved: false })}>
                          <X className="h-3.5 w-3.5" /> Reject
                        </Button>
                      </div>
                    ) : null}
                    {rec.review_note ? <p className="mt-2 rounded bg-muted/50 p-2 text-[11px]">Review note: {rec.review_note}</p> : null}
                  </CardContent>
                </Card>
              ))}
            </div>
          ) : (
            <EmptyState title="No proposals in this view" description="Proposals are generated when the recommendation engine detects sustained workload indicators." />
          )}
        </TabsContent>

        <TabsContent value="assignments" className="mt-4">
          <Card>
            <CardHeader><CardTitle>Current assignments</CardTitle><CardDescription>Read-only snapshot of the most recent task assignments.</CardDescription></CardHeader>
            <CardContent>
              {assignmentsQ.data?.items.length ? (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="text-[10px] uppercase tracking-wider text-muted-foreground"><tr><th className="py-2">Worker</th><th>Task</th><th>Status</th><th>Assigned</th></tr></thead>
                    <tbody className="divide-y divide-border">
                      {assignmentsQ.data.items.map((a) => (
                        <tr key={a.id} className="py-2"><td className="py-2">{a.worker_name}</td><td>{a.task}</td><td className="capitalize">{a.status}</td><td className="text-muted-foreground">{formatRelativeTime(a.assigned_at)}</td></tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : <EmptyState title="No assignments" description="Task assignments appear when workers are provisioned." />}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="shifts" className="mt-4 grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader><CardTitle>Shifts</CardTitle></CardHeader>
            <CardContent>
              {shiftsQ.data?.length ? (
                <ul className="space-y-2 text-xs">
                  {shiftsQ.data.map((s) => <li key={s.id} className="rounded border border-border p-2"><span className="font-medium">{s.name}</span> · {s.start_time.slice(11, 16)}–{s.end_time.slice(11, 16)}</li>)}
                </ul>
              ) : <EmptyState title="No shifts configured" description="Shift definitions are managed by administrators." />}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Task definitions</CardTitle><CardDescription>Physical demand is used by the transparent rotation rules.</CardDescription></CardHeader>
            <CardContent>
              {tasksQ.data?.items.length ? (
                <ul className="space-y-2 text-xs">
                  {tasksQ.data.items.map((t) => (
                    <li key={t.id} className="flex items-center justify-between rounded border border-border p-2">
                      <span>{t.name}</span>
                      <Badge variant={t.physical_demand_level === "high" ? "critical" : t.physical_demand_level === "medium" ? "warning" : "safe"} className="capitalize">{t.physical_demand_level}</Badge>
                    </li>
                  ))}
                </ul>
              ) : <EmptyState title="No tasks" description="Start a simulation to provision synthetic task definitions." />}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      <Dialog open={Boolean(selected)} onOpenChange={(open) => !open && setSelected(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{selected?.approved ? "Approve" : "Reject"} proposal?</DialogTitle>
            <DialogDescription>
              This records a human decision in the audit trail. {selected?.approved
                ? "Approval does not automatically reassign the worker; it authorizes a supervisor-managed change."
                : "Rejection leaves the current assignment unchanged."}
            </DialogDescription>
          </DialogHeader>
          <div>
            <label htmlFor="review-note" className="text-xs font-medium">Review note (optional)</label>
            <textarea id="review-note" value={reviewNote} onChange={(e) => setReviewNote(e.target.value)}
              className="mt-1 w-full rounded-md border border-input bg-card p-2 text-sm" rows={3} />
          </div>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setSelected(null)}>Cancel</Button>
            <Button variant={selected?.approved ? "default" : "destructive"} disabled={decide.isPending}
              onClick={() => selected && decide.mutate({ id: selected.rec.id, approved: selected.approved, note: reviewNote })}>
              Confirm {selected?.approved ? "approval" : "rejection"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
