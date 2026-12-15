"use client";

import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { PlugZap } from "lucide-react";
import { apiClient } from "@/lib/api-client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/layout/page-header";
import { useIntegrations } from "@/hooks/use-api";
import { useAuth } from "@/features/authentication/auth-provider";
import { hasPermission } from "@/lib/permissions";
import type { IntegrationItem } from "@/types/hf";

interface TestResult { provider: string; success: boolean; status: string; message: string; details: Record<string, unknown> }

export default function IntegrationsPage() {
  const { user } = useAuth();
  const client = useQueryClient();
  const integrationsQ = useIntegrations();
  const [results, setResults] = useState<Record<string, TestResult>>({});
  const canManage = hasPermission(user?.role, "integrations:manage");
  const test = useMutation({
    mutationFn: (provider: string) => apiClient.post<TestResult>(`/integrations/${provider}/test`),
    onSuccess: (result) => {
      setResults((prev) => ({ ...prev, [result.provider]: result }));
      toast[result.success ? "success" : "info"](result.message);
      client.invalidateQueries({ queryKey: ["settings"] });
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Test failed"),
  });

  const statusVariant = (status: string) =>
    status === "available" || status === "connected" ? "safe"
      : status === "not_configured" || status === "requires_permission" ? "warning"
        : status === "not_supported" ? "secondary" : "outline";

  return (
    <>
      <PageHeader
        title="Integrations"
        description="Adapter registry with explicit capability labels. No real smartwatch, Health Connect or HealthKit pairing is performed in this MVP. Connection tests never fetch arbitrary URLs."
      />

      {integrationsQ.data?.items.length ? (
        <div className="grid gap-4 lg:grid-cols-2">
          {integrationsQ.data.items.map((item: IntegrationItem) => {
            const result = results[item.provider];
            return (
              <Card key={item.provider}>
                <CardHeader>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <CardTitle className="text-sm">{item.display_name}</CardTitle>
                      <CardDescription className="font-mono text-[10px]">{item.provider}</CardDescription>
                    </div>
                    <Badge variant={statusVariant(item.status)} className="capitalize">{item.status.replace(/_/g, " ")}</Badge>
                  </div>
                </CardHeader>
                <CardContent>
                  <p className="text-xs leading-6 text-muted-foreground">{item.message ?? "No status message."}</p>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {item.capabilities.map((c) => <Badge key={c} variant="outline" className="text-[10px]">{c}</Badge>)}
                  </div>
                  {item.requires_platform ? (
                    <p className="mt-2 text-[11px] text-muted-foreground">Requires platform: {item.requires_platform}</p>
                  ) : null}
                  {canManage ? (
                    <Button variant="outline" size="sm" className="mt-3" disabled={test.isPending}
                      onClick={() => test.mutate(item.provider)}>
                      Test readiness
                    </Button>
                  ) : null}
                  {result ? (
                    <div className="mt-3 rounded-md border border-border bg-muted/40 p-2 text-[11px]">
                      <p className="font-medium">Test result: {result.status}</p>
                      <p className="text-muted-foreground">{result.message}</p>
                      <p className="mt-1 font-mono text-[10px]">{JSON.stringify(result.details)}</p>
                    </div>
                  ) : null}
                </CardContent>
              </Card>
            );
          })}
        </div>
      ) : (
        <EmptyState icon={PlugZap} title="No adapters available" description="The integration registry could not be loaded." />
      )}

      <Card className="mt-4">
        <CardHeader><CardTitle>Credential handling</CardTitle></CardHeader>
        <CardContent className="text-xs leading-6 text-muted-foreground">
          <p>Credentials are read only from server-side environment variables. The browser never receives a stored secret, and no API key is persisted in browser storage.</p>
          <p>The settings page shows only masked configuration status (configured / not configured / placeholder). A future production deployment should replace environment variables with a managed secret store.</p>
        </CardContent>
      </Card>
    </>
  );
}
