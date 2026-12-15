"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { Search, Users } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { PageHeader } from "@/components/layout/page-header";
import { useDepartments, useWorkers } from "@/hooks/use-api";
import { formatRelativeTime } from "@/lib/formatters";
import { getRoleLabel } from "@/lib/permissions";
import { useAuth } from "@/features/authentication/auth-provider";

const PAGE_SIZE = 15;
const ACTIVITIES = ["lying", "sitting", "standing", "walking", "running", "cycling"];

export default function WorkersPage() {
  const router = useRouter();
  const params = useSearchParams();
  const { user } = useAuth();
  const [searchInput, setSearchInput] = useState(params.get("search") ?? "");
  const page = Number(params.get("page") ?? 1);
  const search = params.get("search") ?? "";
  const department = params.get("department") ?? "";
  const activity = params.get("activity") ?? "";
  const simulated = params.get("simulated") ?? "";

  const update = (changes: Record<string, string | number>) => {
    const next = new URLSearchParams(params.toString());
    Object.entries(changes).forEach(([key, value]) => {
      if (value === "" || value === 1 && key === "page") next.delete(key);
      else next.set(key, String(value));
    });
    router.replace(`/workers?${next.toString()}`);
  };

  const query = useWorkers({
    page,
    page_size: PAGE_SIZE,
    search: search || undefined,
    department_id: department || undefined,
    activity: activity || undefined,
    simulated: simulated === "true" ? true : simulated === "false" ? false : undefined,
  });
  const departments = useDepartments();
  const totalPages = Math.max(1, Math.ceil((query.data?.total ?? 0) / PAGE_SIZE));
  // Defensive UI guard: one row per worker even if an upstream join repeats an id.
  const workers = Array.from(
    new Map((query.data?.items ?? []).map((w) => [w.id, w] as const)).values()
  );

  return (
    <>
      <PageHeader
        title="Worker directory"
        description="Find permitted worker profiles. Physiological values are intentionally not displayed in this list."
        badge={<Badge variant="secondary">{query.data?.total ?? 0} records</Badge>}
      />

      <Card>
        <CardContent className="pt-4">
          <div className="flex flex-wrap items-end gap-3">
            <form
              className="min-w-[220px] flex-1"
              onSubmit={(e) => { e.preventDefault(); update({ search: searchInput, page: 1 }); }}
            >
              <label htmlFor="worker-search" className="mb-1 block text-xs font-medium text-muted-foreground">Search</label>
              <div className="relative">
                <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                <Input
                  id="worker-search"
                  placeholder="Name or employee ID"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  className="pl-8"
                />
              </div>
            </form>
            <div>
              <label htmlFor="dept" className="mb-1 block text-xs font-medium text-muted-foreground">Department</label>
              <select id="dept" value={department} onChange={(e) => update({ department: e.target.value, page: 1 })}
                className="h-9 rounded-md border border-input bg-card px-2 text-sm">
                <option value="">All</option>
                {departments.data?.items.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            </div>
            <div>
              <label htmlFor="activity" className="mb-1 block text-xs font-medium text-muted-foreground">Activity</label>
              <select id="activity" value={activity} onChange={(e) => update({ activity: e.target.value, page: 1 })}
                className="h-9 rounded-md border border-input bg-card px-2 text-sm">
                <option value="">All</option>
                {ACTIVITIES.map((a) => <option key={a} value={a}>{a}</option>)}
              </select>
            </div>
            <div>
              <label htmlFor="simulated" className="mb-1 block text-xs font-medium text-muted-foreground">Source</label>
              <select id="simulated" value={simulated} onChange={(e) => update({ simulated: e.target.value, page: 1 })}
                className="h-9 rounded-md border border-input bg-card px-2 text-sm">
                <option value="">All</option>
                <option value="true">Simulated</option>
                <option value="false">Real/adapter</option>
              </select>
            </div>
            {(search || department || activity || simulated) ? (
              <Button variant="ghost" size="sm" onClick={() => { setSearchInput(""); router.replace("/workers"); }}>Clear filters</Button>
            ) : null}
          </div>
          <p className="mt-3 text-[11px] text-muted-foreground">
            Filter state is encoded in the URL so views can be shared. Role: {user ? getRoleLabel(user.role) : "—"}.
          </p>
        </CardContent>

        <div className="overflow-x-auto border-t border-border">
          {query.isLoading ? (
            <div className="space-y-2 p-4">{[1, 2, 3, 4, 5].map((i) => <Skeleton key={i} className="h-10 w-full" />)}</div>
          ) : workers.length ? (
            <table className="w-full text-left text-xs">
              <thead className="bg-muted/50 text-[10px] uppercase tracking-wider text-muted-foreground">
                <tr>
                  <th className="px-4 py-2.5 font-medium">Worker</th>
                  <th className="px-4 py-2.5 font-medium">Employee ID</th>
                  <th className="px-4 py-2.5 font-medium">Source</th>
                  <th className="px-4 py-2.5 font-medium">Activity</th>
                  <th className="px-4 py-2.5 font-medium">Indicator</th>
                  <th className="px-4 py-2.5 font-medium">Last seen</th>
                  <th className="px-4 py-2.5" />
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {workers.map((w) => (
                  <tr key={w.id} className="hover:bg-muted/30">
                    <td className="px-4 py-2.5">
                      <div className="flex items-center gap-2">
                        <span className="flex h-7 w-7 items-center justify-center rounded bg-muted text-[10px] font-semibold">
                          {w.display_name.split(" ").map((p) => p[0]).slice(0, 2).join("")}
                        </span>
                        <span className="font-medium">{w.display_name}</span>
                      </div>
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-muted-foreground">{w.employee_id ?? "—"}</td>
                    <td className="px-4 py-2.5">
                      {w.is_simulated ? <Badge variant="simulated">SIMULATED</Badge> : <Badge variant="outline">ADAPTER/REAL</Badge>}
                    </td>
                    <td className="px-4 py-2.5 capitalize">{w.current_activity ?? "unknown"}</td>
                    <td className="px-4 py-2.5">
                      <Badge variant={w.latest_risk_level === "high" || w.latest_risk_level === "elevated" ? "critical" : w.latest_risk_level === "moderate" ? "warning" : "safe"}>
                        {w.latest_risk_level ?? "none"}{w.latest_risk_score != null ? ` (${Math.round(w.latest_risk_score)})` : ""}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5 text-muted-foreground">{w.last_seen ? formatRelativeTime(w.last_seen) : "no data"}</td>
                    <td className="px-4 py-2.5 text-right">
                      <Button variant="ghost" size="sm" asChild><Link href={`/workers/${w.id}`}>View</Link></Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <div className="p-4">
              <EmptyState icon={Users} title="No workers match" description="Adjust filters or start a simulation to generate synthetic worker profiles." />
            </div>
          )}
        </div>
        <Pagination page={page} totalPages={totalPages} totalItems={query.data?.total} onPageChange={(p) => update({ page: p })} />
      </Card>
    </>
  );
}
