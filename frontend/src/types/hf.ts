/** Types mirroring the FastAPI /api/v1 responses. */
export type Role = "worker" | "supervisor" | "admin" | "operator";

/** Public liveness/readiness payload from GET /health/ready. */
export interface Readiness {
  status: "ready" | "degraded";
  app_name: string;
  version: string;
  environment: string;
  database: string;
  model_loaded: boolean;
  model_version: string;
}

export interface AuthUser {
  id: string;
  org_id: string;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  created_at: string;
}

export interface WorkerSummary {
  id: string;
  display_name: string;
  employee_id: string | null;
  dept_id: string | null;
  is_simulated: boolean;
  current_activity: string | null;
  latest_risk_score: number | null;
  latest_risk_level: string | null;
  data_quality: string;
  last_seen: string | null;
}

export interface WorkerList {
  items: WorkerSummary[];
  total: number;
  page: number;
  page_size: number;
}

export interface Explanation {
  observed_measurements: Record<string, number | null>;
  derived_features: Record<string, unknown>;
  model_prediction: Record<string, unknown>;
  rule_indicators: Array<Record<string, unknown>>;
  recommended_actions: string[];
  disclaimer: string;
}

export interface Assessment {
  id: string;
  assessed_at: string;
  activity_class: string;
  activity_confidence: number | null;
  risk_score: number;
  risk_level: string;
  data_quality: string;
  model_version: string;
  reason_codes: string[];
  explanation: Explanation | Record<string, unknown>;
  is_simulated: boolean;
}

export interface Overview {
  total_workers: number;
  active_workers: number;
  simulated_workers: number;
  open_alerts: number;
  pending_recommendations: number;
  average_risk_score: number;
  high_risk_workers: number;
  data_quality_score: number;
  last_sensor_at?: string | null;
  assessment_count?: number;
}

export interface ActivityStats {
  total_segments: number;
  distribution: Record<string, number>;
  percentages: Record<string, number>;
}

export interface WorkforceResponse {
  overview: Overview;
  departments: Array<{ department: string; average_risk: number; assessments: number }>;
  trend: Array<{ timestamp: string; average_risk: number; samples: number }>;
  risk_levels: Record<string, number>;
  alerts: { total: number; open: number; acknowledged: number; resolved: number; by_severity: Record<string, number> };
  breaks: { recorded_breaks: number };
}

export interface AlertItem {
  id: string;
  org_id: string;
  worker_id: string;
  alert_type: string;
  severity: "info" | "warning" | "high" | "critical";
  status: "open" | "acknowledged" | "resolved" | "dismissed";
  title: string;
  message: string;
  risk_score: number | null;
  reason_codes: string[] | null;
  triggered_at: string;
  is_simulated: boolean;
}

export interface AlertList {
  items: AlertItem[];
  total: number;
  open_count: number;
  page: number;
  page_size: number;
}

export interface Recommendation {
  id: string;
  worker_id: string;
  recommendation_type: string;
  title: string;
  rationale: string;
  priority: number;
  status: "pending" | "approved" | "rejected" | "expired";
  review_note: string | null;
  is_simulated: boolean;
  created_at: string;
}

export interface SimulationConfigInput {
  name: string;
  worker_count: number;
  duration_minutes: number;
  speed_multiplier: number;
  missing_data_rate: number;
  noise_level: number;
  departments: number;
}

export interface SimulationSession {
  id: string;
  name: string;
  status: "pending" | "running" | "paused" | "stopped" | "completed" | "failed";
  worker_count: number;
  speed_multiplier: number;
  events_generated: number;
  started_at: string | null;
  throughput_last_tick?: number;
  ticks_completed?: number | null;
}

export interface SimulationEvent {
  timestamp: string;
  worker_id?: string;
  activity?: string;
  risk_level?: string;
  risk_score?: number;
  assessment_id?: string;
  data_quality?: string;
  is_simulated?: boolean;
}

export interface DeviceItem {
  id: string;
  worker_id: string | null;
  device_type: string;
  vendor: string | null;
  model: string | null;
  connection_status: string;
  last_seen: string | null;
  is_simulated: boolean;
}

export interface IntegrationItem {
  provider: string;
  display_name: string;
  status: string;
  is_configured: boolean;
  is_enabled: boolean;
  requires_platform: string | null;
  message: string | null;
  capabilities: string[];
}
