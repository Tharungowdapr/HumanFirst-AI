export interface ApiResponse<T> {
  data: T;
  message?: string;
  timestamp?: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ApiError {
  detail: string;
  status_code: number;
  code?: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: import("./index").User;
}

export interface DashboardSummary {
  total_workers: number;
  active_workers: number;
  open_alerts: number;
  critical_alerts: number;
  avg_fatigue_score: number;
  avg_ergonomic_score: number;
  sensor_uptime_percent: number;
  simulation_state: import("./index").SimulationState;
  is_simulated: boolean;
}
