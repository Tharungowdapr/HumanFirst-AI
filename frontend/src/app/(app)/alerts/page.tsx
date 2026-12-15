"use client";

import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";
import { AlertTriangle, Check, Search } from "lucide-react";
import { apiClient } from "@/lib/api-client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Pagination } from "@/components/ui/pagination";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { PageHeader } from "@/components/layout/page-header";
import { SimulatedBadge } from "@/components/ui/simulated-badge";
import { useAlerts } from "@/hooks/use-api";
import { formatRelativeTime } from "@/lib/formatters";
import { useAuth } from "@/features/authentication/auth-provider";
import { hasPermission } from "@/lib/permissions";
import type { AlertItem } from "@/types/hf";

const PAGE_SIZE = 15;

export default function AlertsPage() {
  const { user } = useAuth();
  const client = useQueryClient();
  const [page, setPage] = useState(1);
  const [severity, setSeverity] = useState("");
  const [status, setStatus] = useState("");
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<AlertItem | null>(null);
  const [note, setNote] = useState("");
  const [resolution, setResolution] = useState("");
  const query = useAlerts({ page, page_size: PAGE_SIZE, severity: severity || undefined, status: status || undefined }, 10000);
  const totalPages = Math.max(1, Math.ceil((query.data?.total ?? 0) / PAGE_SIZE));

  const action = useMutation({
    mutationFn: ({ id, kind, text }: { id: string; kind: "acknowledge" | "resolve"; text: string }) =>
      apiClient.post(`/alerts/${id}/${kind}`, kind === "acknowledge"
        ? { note: text, action_taken: "supervisor_review" }
        : { resolution_note: text, dismiss: false }),
    onSuccess: () => {
      toast.success("Alert updated and audit event recorded");
      setSelected(null);
      setNote("");
      setResolution("");
      client.invalidateQueries({ queryKey: ["alerts"] });
      client.invalidateQueries({ queryKey: ["overview"] });
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Action failed"),
  });

  const canAck = hasPermission(user?.role, "alerts:acknowledge");
  const canResolve = hasPermission(user?.role, "alerts:resolve");
  const items = (query.data?.items ?? []).filter((a) =>
    !search || a.title.toLowerCase().includes(search.toLowerCase()) || a.message.toLowerCase().includes(search.toLowerCase()));
  const severityVariant = (s: string) => s === "high" || s === "critical" ? "critical" : s === "warning" ? "warning" : "outline";

  return (
    <>
      <PageHeader
        title="Operational alerts"
        description="Alerts are persisted records with explanations and a human-owned acknowledgement and resolution history. Heuristic indicators are never presented as medical diagnoses."
        badge={<Badge variant="secondary">{query.data?.open_count ?? 0} open</Badge>}
      />

      <Card>
        <CardContent className="pt-4">
          <div className="flex flex-wrap items-end gap-3">
            <div className="min-w-[220px] flex-1">
              <Label htmlFor="alert-search">Search</Label>
              <div className="relative mt-1">
                <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                <Input id="alert-search" className="pl-8" placeholder="Title or reason" value={search} onChange={(e) => setSearch(e.target.value)} />
              </div>
            </div>
            <div>
              <Label htmlFor="severity">Severity</Label>
              <select id="severity" value={severity} onChange={(e) => { setSeverity(e.target.value); setPage(1); }}
                className="mt-1 h-9 rounded-md border border-input bg-card px-2 text-sm">
                <option value="">All</option>
                <option value="info">Info</option><option value="warning">Warning</option><option value="high">High</option>
              </select>
            </div>
            <div>
              <Label htmlFor="status">Status</Label>
              <select id="status" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}
                className="mt-1 h-9 rounded-md border border-input bg-card px-2 text-sm">
                <option value="">All</option>
                <option value="open">Open</option><option value="acknowledged">Acknowledged</option>
                <option value="resolved">Resolved</option><option value="dismissed">Dismissed</option>
              </select>
            </div>
          </div>
        </CardContent>

        <div className="overflow-x-auto border-t border-border">
          {query.isLoading ? (
            <div className="space-y-2 p-4">{[1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-12 w-full" />)}</div>
          ) : items.length ? (
            <table className="w-full text-left text-xs">
              <thead className="bg-muted/50 text-[10px] uppercase tracking-wider text-muted-foreground">
                <tr><th className="px-4 py-2.5 font-medium">Alert</th><th className="px-4 py-2.5 font-medium">Severity</th><th className="px-4 py-2.5 font-medium">Status</th><th className="px-4 py-2.5 font-medium">Source</th><th className="px-4 py-2.5 font-medium">Triggered</th><th className="px-4 py-2.5" /></tr>
              </thead>
              <tbody className="divide-y divide-border">
                {items.map((a) => (
                  <tr key={a.id} className="hover:bg-muted/30">
                    <td className="px-4 py-3">
                      <p className="font-medium">{a.title}</p>
                      <p className="mt-0.5 max-w-xl truncate text-[11px] text-muted-foreground">{a.message}</p>
                      {a.reason_codes?.length ? (
                        <div className="mt-1 flex flex-wrap gap-1">{a.reason_codes.slice(0, 4).map((c) => (
                          <span key={c} className="rounded bg-muted px-1.5 py-0.5 font-mono text-[9px]">{c}</span>
                        ))}</div>
                      ) : null}
                    </td>
                    <td className="px-4 py-3"><Badge variant={severityVariant(a.severity)} className="capitalize">{a.severity}</Badge></td>
                    <td className="px-4 py-3"><Badge variant="outline" className="capitalize">{a.status}</Badge></td>
                    <td className="px-4 py-3">{a.is_simulated ? <SimulatedBadge compact /> : <span className="text-muted-foreground">Adapter</span>}</td>
                    <td className="px-4 py-3 text-muted-foreground">{formatRelativeTime(a.triggered_at)}</td>
                    <td className="px-4 py-3 text-right">
                      <Button variant="ghost" size="sm" onClick={() => setSelected(a)}>Inspect</Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <div className="p-4"><EmptyState icon={AlertTriangle} title="No alerts" description="No alerts match the current filters. Alerts appear when rules detect sustained indicators or missing telemetry." /></div>
          )}
        </div>
        <Pagination page={page} totalPages={totalPages} totalItems={query.data?.total} onPageChange={setPage} />
      </Card>

      <Dialog open={Boolean(selected)} onOpenChange={(open) => !open && setSelected(null)}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>{selected?.title}</DialogTitle>
            <DialogDescription>
              Triggered {selected ? formatRelativeTime(selected.triggered_at) : ""} · {selected?.alert_type} · status: {selected?.status}
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-3 text-xs">
            <p className="rounded-md border border-border bg-muted/40 p-3 leading-6">{selected?.message}</p>
            <div>
              <p className="font-medium text-foreground">Trigger reason codes</p>
              <div className="mt-1 flex flex-wrap gap-1">
                {(selected?.reason_codes ?? []).map((code) => <Badge key={code} variant="outline" className="font-mono text-[10px]">{code}</Badge>)}
              </div>
            </div>
            <p className="text-muted-foreground">
              Risk score {selected?.risk_score != null ? `${selected.risk_score.toFixed(0)} / 100 (heuristic, not calibrated)` : "not applicable"}.
              Source: {selected?.is_simulated ? "SIMULATED" : "device/adapter"}.
            </p>
            {canAck && selected?.status === "open" ? (
              <div>
                <Label htmlFor="ack-note">Acknowledgement note</Label>
                <Input id="ack-note" value={note} onChange={(e) => setNote(e.target.value)} placeholder="Optional context for the audit trail" className="mt-1" />
                <Button size="sm" className="mt-2" disabled={action.isPending}
                  onClick={() => action.mutate({ id: selected.id, kind: "acknowledge", text: note })}>
                  <Check className="h-3.5 w-3.5" /> Acknowledge
                </Button>
              </div>
            ) : null}
            {canResolve && selected && ["open", "acknowledged"].includes(selected.status) ? (
              <div className="border-t border-border pt-3">
                <Label htmlFor="resolve-note">Resolution note</Label>
                <Input id="resolve-note" value={resolution} onChange={(e) => setResolution(e.target.value)} placeholder="What action was taken?" className="mt-1" />
                <Button size="sm" variant="outline" className="mt-2" disabled={action.isPending}
                  onClick={() => action.mutate({ id: selected.id, kind: "resolve", text: resolution })}>
                  Resolve alert
                </Button>
              </div>
            ) : null}
          </div>
          <DialogFooter><Button variant="ghost" onClick={() => setSelected(null)}>Close</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
