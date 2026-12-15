"use client";

import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { z } from "zod";
import { Cpu, FlaskConical, Plus } from "lucide-react";
import { apiClient } from "@/lib/api-client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/layout/page-header";
import { StatusIndicator } from "@/components/ui/status-indicator";
import { useDevices } from "@/hooks/use-api";
import { formatRelativeTime } from "@/lib/formatters";
import { useAuth } from "@/features/authentication/auth-provider";
import { hasPermission } from "@/lib/permissions";
import type { DeviceItem } from "@/types/hf";

const deviceSchema = z.object({
  device_type: z.string().min(2).max(64),
  vendor: z.string().max(100).optional(),
  model: z.string().max(100).optional(),
  worker_id: z.string().uuid().optional().or(z.literal("")),
});
type DeviceForm = z.infer<typeof deviceSchema>;

export default function DevicesPage() {
  const { user } = useAuth();
  const client = useQueryClient();
  const devicesQ = useDevices(10000);
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState<DeviceForm>({ device_type: "", vendor: "", model: "", worker_id: "" });
  const canManage = hasPermission(user?.role, "devices:manage");

  const create = useMutation({
    mutationFn: () => {
      const parsed = deviceSchema.safeParse(form);
      if (!parsed.success) throw new Error(parsed.error.issues[0]?.message ?? "Invalid device details");
      const { worker_id, ...rest } = parsed.data;
      return apiClient.post<DeviceItem>("/devices", {
        ...rest,
        org_id: user?.org_id,
        worker_id: worker_id || null,
      });
    },
    onSuccess: () => {
      toast.success("Device registry entry created (connection is unverified)");
      setOpen(false);
      setForm({ device_type: "", vendor: "", model: "", worker_id: "" });
      setError(null);
      client.invalidateQueries({ queryKey: ["devices"] });
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Could not register device"),
  });

  return (
    <>
      <PageHeader
        title="Devices"
        description="Registry of telemetry sources. Simulated devices are shown explicitly; registering an entry does not claim a live wearable connection."
        badge={<Badge variant="simulated"><FlaskConical className="mr-1 h-3 w-3" />SIMULATED DEVICES PRESENT</Badge>}
        actions={canManage ? <Button size="sm" onClick={() => setOpen(true)}><Plus className="h-3.5 w-3.5" /> Register device</Button> : null}
      />

      <Card>
        <CardHeader><CardTitle>Registered sources</CardTitle><CardDescription>{devicesQ.data?.length ?? 0} entries in your organization.</CardDescription></CardHeader>
        <CardContent>
          {devicesQ.data?.length ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="text-[10px] uppercase tracking-wider text-muted-foreground">
                  <tr><th className="py-2">Device</th><th>Type</th><th>Vendor / model</th><th>Status</th><th>Source</th><th>Last seen</th><th>Worker</th></tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {devicesQ.data.map((d) => (
                    <tr key={d.id} className="py-2">
                      <td className="py-2 font-mono text-[10px]">{d.id.slice(0, 12)}…</td>
                      <td>{d.device_type}</td>
                      <td>{[d.vendor, d.model].filter(Boolean).join(" / ") || "—"}</td>
                      <td><StatusIndicator status={d.connection_status} /></td>
                      <td>{d.is_simulated ? <Badge variant="simulated">SIMULATED</Badge> : <Badge variant="outline">ADAPTER</Badge>}</td>
                      <td className="text-muted-foreground">{d.last_seen ? formatRelativeTime(d.last_seen) : "never"}</td>
                      <td className="font-mono text-[10px] text-muted-foreground">{d.worker_id?.slice(0, 8) ?? "unassigned"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState icon={Cpu} title="No devices registered" description="Devices appear when a simulation runs or an administrator registers a source. No real wearable is connected in this MVP." />
          )}
        </CardContent>
      </Card>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Register a device entry</DialogTitle>
            <DialogDescription>This only creates a registry record. No live connection or pairing is attempted.</DialogDescription>
          </DialogHeader>
          {error ? <p className="rounded bg-red-50 p-2 text-xs text-red-700" role="alert">{error}</p> : null}
          <div className="space-y-3">
            <div><Label htmlFor="dtype">Device type</Label><Input id="dtype" value={form.device_type} onChange={(e) => setForm((p) => ({ ...p, device_type: e.target.value }))} placeholder="wrist_imu" className="mt-1" /></div>
            <div className="grid grid-cols-2 gap-3">
              <div><Label htmlFor="vendor">Vendor</Label><Input id="vendor" value={form.vendor} onChange={(e) => setForm((p) => ({ ...p, vendor: e.target.value }))} className="mt-1" /></div>
              <div><Label htmlFor="model">Model</Label><Input id="model" value={form.model} onChange={(e) => setForm((p) => ({ ...p, model: e.target.value }))} className="mt-1" /></div>
            </div>
            <div><Label htmlFor="worker">Worker ID (optional UUID)</Label><Input id="worker" value={form.worker_id} onChange={(e) => setForm((p) => ({ ...p, worker_id: e.target.value }))} className="mt-1" /></div>
          </div>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
            <Button disabled={create.isPending} onClick={() => create.mutate()}>Register</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
