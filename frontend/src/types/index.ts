export type UserRole = "worker" | "admin" | "supervisor" | "operator" | "viewer" | "safety_officer";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  department?: string;
  is_active: boolean;
  created_at: string;
}

export type RiskLevel = "low" | "moderate" | "high" | "critical";
export type WorkerStatus = "active" | "break" | "offline" | "alert";
export type ActivityType =
  | "walking"
  | "lifting"
  | "assembly"
  | "inspection"
  | "standing"
  | "sitting"
  | "resting";

export interface Worker {
  id: string;
  employee_code: string;
  full_name: string;
  department: string;
  role_title: string;
  shift: "morning" | "afternoon" | "night";
  status: WorkerStatus;
  risk_level: RiskLevel;
  fatigue_score: number;
  ergonomic_score: number;
  current_activity: ActivityType;
  heart_rate_bpm: number;
  device_id?: string;
  is_simulated: boolean;
  last_seen_at: string;
}

export interface AlertItem {
  id: string;
  worker_id: string;
  worker_name: string;
  department: string;
  severity: "info" | "warning" | "critical";
  category: "fatigue" | "ergonomic" | "posture" | "sensor_dropout" | "threshold";
  title: string;
  description: string;
  status: "open" | "acknowledged" | "resolved";
  is_simulated: boolean;
  created_at: string;
  acknowledged_at?: string;
  resolved_at?: string;
}

export type SimulationState = "idle" | "running" | "paused" | "stopped";
export type SimulationPreset =
  | "normal_shift"
  | "high_load"
  | "fatigue_stress"
  | "sensor_dropout";

export interface SimulationConfig {
  worker_count: number;
  tick_rate_hz: number;
  noise_level: number;
  fatigue_drift_rate: number;
  anomaly_probability: number;
  preset: SimulationPreset;
  is_simulated: true;
}

export interface SimulationStatus {
  state: SimulationState;
  config: SimulationConfig;
  active_workers: number;
  events_per_second: number;
  total_events_emitted: number;
  uptime_seconds: number;
  started_at?: string;
  is_simulated: true;
}

export interface SimulationFeedEvent {
  id: string;
  timestamp: string;
  worker_id: string;
  worker_name: string;
  department: string;
  activity: ActivityType;
  fatigue_score: number;
  ergonomic_score: number;
  heart_rate_bpm: number;
  confidence: number;
  is_simulated: true;
}

export interface DeviceItem {
  id: string;
  serial_number: string;
  model: string;
  assigned_worker_id?: string;
  assigned_worker_name?: string;
  firmware_version: string;
  battery_percent: number;
  signal_quality: number;
  sampling_rate_hz: number;
  status: "online" | "degraded" | "offline";
  is_simulated: boolean;
  last_heartbeat_at: string;
}

export interface ShiftSchedule {
  id: string;
  worker_id: string;
  worker_name: string;
  department: string;
  shift_name: "morning" | "afternoon" | "night";
  start_time: string;
  end_time: string;
  station: string;
  recommended_break_at?: string;
  load_balance_score: number;
  status: "scheduled" | "active" | "completed";
}

export interface IntegrationItem {
  id: string;
  name: string;
  provider: string;
  category: "erp" | "mes" | "ehs" | "webhook" | "wearable";
  status: "connected" | "disconnected" | "error";
  endpoint_url: string;
  last_sync_at?: string;
  events_synced_24h: number;
}
