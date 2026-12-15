"use client";

import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { z } from "zod";
import { apiClient } from "@/lib/api-client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PageHeader } from "@/components/layout/page-header";
import { useAuth } from "@/features/authentication/auth-provider";
import { hasPermission } from "@/lib/permissions";
import { useSettings } from "@/hooks/use-api";

const settingsSchema = z.object({
  display_timezone: z.string().min(2).max(64),
  dashboard_refresh_seconds: z.number().int().min(5).max(300),
});

export default function SettingsPage() {
  const { user } = useAuth();
  const client = useQueryClient();
  const settingsQ = useSettings();
  const s = settingsQ.data;
  const canEdit = hasPermission(user?.role, "settings:edit");
  const [timezone, setTimezone] = useState("");
  const [refresh, setRefresh] = useState(15);
  const [error, setError] = useState<string | null>(null);

  const update = useMutation({
    mutationFn: () => {
      const parsed = settingsSchema.safeParse({ display_timezone: timezone, dashboard_refresh_seconds: refresh });
      if (!parsed.success) throw new Error(parsed.error.issues[0]?.message ?? "Invalid settings");
      return apiClient.patch("/settings", parsed.data);
    },
    onSuccess: () => {
      toast.success("Display settings saved and audited");
      setError(null);
      client.invalidateQueries({ queryKey: ["settings"] });
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Update failed"),
  });

  const jsonBlock = (value: unknown) => (
    <pre className="mt-2 max-h-64 overflow-auto rounded-md bg-muted/60 p-3 text-[10px] leading-5">{JSON.stringify(value, null, 2)}</pre>
  );

  return (
    <>
      <PageHeader
        title="Settings"
        description="Configuration is grouped by concern. Only safe display preferences are editable here; secrets and environment variables are never exposed for editing in the browser."
      />

      <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Application</CardTitle><CardDescription>Display and session policy.</CardDescription></CardHeader>
          <CardContent>
            {s ? (
              <>
                <div className="space-y-3">
                  <div>
                    <Label htmlFor="tz">Display time zone</Label>
                    <Input id="tz" disabled={!canEdit}
                      value={timezone || String(s.application.display_timezone ?? "UTC")}
                      onChange={(e) => setTimezone(e.target.value)} className="mt-1" />
                  </div>
                  <div>
                    <Label htmlFor="refresh">Dashboard refresh interval (seconds)</Label>
                    <Input id="refresh" type="number" min={5} max={300} disabled={!canEdit}
                      value={refresh || Number(s.application.dashboard_refresh_seconds ?? 15)}
                      onChange={(e) => setRefresh(Number(e.target.value))} className="mt-1" />
                  </div>
                  {error ? <p className="text-xs text-destructive" role="alert">{error}</p> : null}
                  {canEdit ? <Button size="sm" disabled={update.isPending} onClick={() => update.mutate()}>Save preferences</Button> : <p className="text-[11px] text-muted-foreground">Read-only for your role.</p>}
                </div>
                {jsonBlock(s.security)}
              </>
            ) : <p className="text-xs text-muted-foreground">Loading…</p>}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>AI & model metadata</CardTitle><CardDescription>Active model, feature pipeline and ruleset information.</CardDescription></CardHeader>
          <CardContent>{s ? jsonBlock(s.ai) : <p className="text-xs text-muted-foreground">Loading…</p>}</CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Simulation defaults</CardTitle><CardDescription>Server-enforced bounds.</CardDescription></CardHeader>
          <CardContent>{s ? jsonBlock(s.simulation) : <p className="text-xs text-muted-foreground">Loading…</p>}</CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>System & secret status</CardTitle><CardDescription>Masked configuration status only — values are never returned.</CardDescription></CardHeader>
          <CardContent>
            {s ? (
              <>
                {jsonBlock(s.system)}
                <div className="mt-3 flex flex-wrap gap-2">
                  {Object.entries(s.secret_configuration_status).map(([key, value]) => (
                    <Badge key={key} variant={value === "configured" ? "safe" : value === "placeholder" ? "critical" : "warning"} className="font-mono text-[10px]">
                      {key}: {value}
                    </Badge>
                  ))}
                </div>
              </>
            ) : <p className="text-xs text-muted-foreground">Loading…</p>}
          </CardContent>
        </Card>

        <Card className="xl:col-span-2">
          <CardHeader><CardTitle>Integration status</CardTitle><CardDescription>Capability labels from the adapter registry.</CardDescription></CardHeader>
          <CardContent>
            {s?.integrations.length ? (
              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
                {s.integrations.map((i) => (
                  <div key={i.provider} className="rounded-md border border-border p-3">
                    <p className="text-xs font-medium">{i.display_name}</p>
                    <Badge variant="outline" className="mt-1 capitalize text-[10px]">{i.status.replace(/_/g, " ")}</Badge>
                  </div>
                ))}
              </div>
            ) : <CardDescription>No integration metadata available.</CardDescription>}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
