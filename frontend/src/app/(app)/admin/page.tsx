"use client";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { PageHeader } from "@/components/layout/page-header";
import { StatusIndicator } from "@/components/ui/status-indicator";
import { EmptyState } from "@/components/ui/empty-state";
import { useAuditLogs, useSystemHealth } from "@/hooks/use-api";
import { formatRelativeTime } from "@/lib/formatters";

export default function AdminPage() {
  const healthQ = useSystemHealth(15000);
  const auditQ = useAuditLogs();
  const health = healthQ.data;
  const model = (health?.model ?? {}) as Record<string, unknown>;

  return (
    <>
      <PageHeader
        title="Administration"
        description="Operational health and append-only audit history. Sensitive fields are redacted before audit events are written."
      />

      <section className="grid gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader className="pb-2"><CardDescription>Database</CardDescription></CardHeader>
          <CardContent><StatusIndicator status={String(health?.database ?? "offline")} /></CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2"><CardDescription>WebSocket connections</CardDescription></CardHeader>
          <CardContent><p className="text-2xl font-semibold tabular-nums">{String(health?.websocket_connections ?? 0)}</p></CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2"><CardDescription>Model</CardDescription></CardHeader>
          <CardContent>
            <Badge variant={model.loaded ? "safe" : "warning"}>
              {model.model_version ? String(model.model_version) : "unloaded"}
            </Badge>
          </CardContent>
        </Card>
      </section>

      <section className="mt-4 grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Record counts</CardTitle><CardDescription>Persisted rows in the active database.</CardDescription></CardHeader>
          <CardContent>
            {health?.record_counts ? (
              <div className="grid grid-cols-3 gap-3">
                {Object.entries(health.record_counts as Record<string, number>).map(([key, value]) => (
                  <div key={key} className="rounded-md border border-border bg-muted/30 p-3">
                    <p className="text-[10px] uppercase tracking-wider text-muted-foreground">{key.replace(/_/g, " ")}</p>
                    <p className="mt-1 text-lg font-semibold tabular-nums">{value}</p>
                  </div>
                ))}
              </div>
            ) : <p className="text-xs text-muted-foreground">Loading…</p>}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Model metadata</CardTitle></CardHeader>
          <CardContent>
            <pre className="max-h-52 overflow-auto rounded-md bg-muted/60 p-3 text-[10px] leading-5">
              {JSON.stringify(health?.model ?? {}, null, 2)}
            </pre>
          </CardContent>
        </Card>
      </section>

      <Card className="mt-4">
        <CardHeader><CardTitle>Audit history</CardTitle><CardDescription>Recent security-relevant state changes with redacted metadata.</CardDescription></CardHeader>
        <CardContent>
          {auditQ.data?.items.length ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="text-[10px] uppercase tracking-wider text-muted-foreground">
                  <tr><th className="py-2">When</th><th>Action</th><th>Resource</th><th>Summary</th><th>Actor</th></tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {auditQ.data.items.map((event) => (
                    <tr key={String(event.id)} className="py-2">
                      <td className="py-2 text-muted-foreground">{formatRelativeTime(String(event.occurred_at))}</td>
                      <td className="font-mono text-[10px]">{String(event.action)}</td>
                      <td>{String(event.resource_type)} {event.resource_id ? `· ${String(event.resource_id).slice(0, 8)}…` : ""}</td>
                      <td className="text-muted-foreground">{String(event.summary ?? "")}</td>
                      <td className="font-mono text-[10px] text-muted-foreground">{event.actor_id ? String(event.actor_id).slice(0, 8) : "system"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState title="No audit events" description="Login attempts, alert decisions, settings changes and simulation actions are recorded here." />
          )}
        </CardContent>
      </Card>
    </>
  );
}
