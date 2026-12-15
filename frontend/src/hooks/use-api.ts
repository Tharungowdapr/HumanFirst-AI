"use client";

import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/lib/api-client";
import type {
  ActivityStats, AlertList, DeviceItem, IntegrationItem, Overview, Readiness,
  Recommendation, SimulationEvent, SimulationSession, WorkerList, WorkforceResponse,
} from "@/types/hf";

export interface SettingsView {
  application: Record<string, unknown>;
  simulation: Record<string, unknown>;
  ai: Record<string, unknown>;
  security: Record<string, unknown>;
  system: Record<string, unknown>;
  integrations: IntegrationItem[];
  secret_configuration_status: Record<string, string>;
}

export function useReadiness(refetchInterval?: number) {
  return useQuery({
    queryKey: ["readiness"],
    queryFn: async () => {
      const response = await fetch("/health/ready", { cache: "no-store" });
      if (!response.ok) {
        throw new Error(`Readiness check failed with status ${response.status}`);
      }
      return (await response.json()) as Readiness;
    },
    refetchInterval,
    retry: false,
  });
}

export function useOverview(hours = 24, refetchInterval?: number) {
  return useQuery({
    queryKey: ["overview", hours],
    queryFn: () => apiClient.get<Overview>("/analytics/overview", { hours }),
    refetchInterval,
  });
}

export function useWorkforce(hours = 24, refetchInterval?: number) {
  return useQuery({
    queryKey: ["workforce", hours],
    queryFn: () => apiClient.get<WorkforceResponse>("/analytics/workforce", { hours }),
    refetchInterval,
  });
}

export function useActivity(hours = 24, refetchInterval?: number) {
  return useQuery({
    queryKey: ["activity", hours],
    queryFn: () => apiClient.get<ActivityStats>("/analytics/activity", { hours }),
    refetchInterval,
  });
}

export function useRecentEvents(refetchInterval?: number) {
  return useQuery({
    queryKey: ["recent-events"],
    queryFn: () => apiClient.get<{ items: SimulationEvent[] }>("/analytics/recent-events", { limit: 25 }),
    refetchInterval,
  });
}

export function useWorkers(params: Record<string, string | number | boolean | undefined>) {
  return useQuery({
    queryKey: ["workers", params],
    queryFn: () => apiClient.get<WorkerList>("/workers", params),
  });
}

export function useDepartments() {
  return useQuery({
    queryKey: ["departments"],
    queryFn: () => apiClient.get<{ items: Array<{ id: string; name: string }> }>("/workers/departments"),
  });
}

export function useAlerts(params: Record<string, string | number | boolean | undefined>, refetchInterval?: number) {
  return useQuery({
    queryKey: ["alerts", params],
    queryFn: () => apiClient.get<AlertList>("/alerts", params),
    refetchInterval,
  });
}

export function useRecommendations(status?: string, refetchInterval?: number) {
  return useQuery({
    queryKey: ["recommendations", status],
    queryFn: () => apiClient.get<{
      items: Recommendation[]; total: number; pending_count: number;
    }>("/scheduling/recommendations", { status, page_size: 100 }),
    refetchInterval,
  });
}

export function useSimulationSessions(refetchInterval?: number) {
  return useQuery({
    queryKey: ["simulation-sessions"],
    queryFn: () => apiClient.get<{ items: SimulationSession[]; max_workers: number }>("/simulation"),
    refetchInterval,
  });
}

export function useSimulationStatus(sessionId: string | null, refetchInterval?: number) {
  return useQuery({
    queryKey: ["simulation-status", sessionId],
    queryFn: () => apiClient.get<SimulationSession>(`/simulation/${sessionId}`),
    enabled: Boolean(sessionId),
    refetchInterval,
    retry: false,
  });
}

export function useSimulationEvents(sessionId: string | null, refetchInterval?: number) {
  return useQuery({
    queryKey: ["simulation-events", sessionId],
    queryFn: () => apiClient.get<{ items: SimulationEvent[]; events_generated: number }>(
      `/simulation/${sessionId}/events`, { limit: 50 }
    ),
    enabled: Boolean(sessionId),
    refetchInterval,
    retry: false,
  });
}

export function useScenarios() {
  return useQuery({
    queryKey: ["simulation-scenarios"],
    queryFn: () => apiClient.get<{ items: Array<{ key: string; name: string; description: string }> }>("/simulation/scenarios"),
  });
}

export function useDevices(refetchInterval?: number) {
  return useQuery({
    queryKey: ["devices"],
    queryFn: () => apiClient.get<DeviceItem[]>("/devices"),
    refetchInterval,
  });
}

export function useIntegrations() {
  return useQuery({
    queryKey: ["integrations"],
    queryFn: () => apiClient.get<{ items: IntegrationItem[] }>("/integrations"),
  });
}

export function useSettings() {
  return useQuery({
    queryKey: ["settings"],
    queryFn: () => apiClient.get<SettingsView>("/settings"),
  });
}

export function useSystemHealth(refetchInterval?: number) {
  return useQuery({
    queryKey: ["system-health"],
    queryFn: () => apiClient.get<Record<string, unknown>>("/admin/system-health"),
    refetchInterval,
  });
}

export function useAuditLogs() {
  return useQuery({
    queryKey: ["audit-logs"],
    queryFn: () => apiClient.get<{ items: Array<Record<string, unknown>> }>("/admin/audit-logs", { limit: 100 }),
  });
}
