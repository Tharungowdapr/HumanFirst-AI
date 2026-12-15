export interface ActivityTimelinePoint {
  timestamp: string;
  walking: number;
  lifting: number;
  assembly: number;
  resting: number;
}

export interface WorkloadTrendPoint {
  time: string;
  fatigue: number;
  ergonomic_load: number;
  threshold: number;
}

export interface ActivityDistributionPoint {
  activity: string;
  minutes: number;
  percentage: number;
  fill: string;
}

export interface DepartmentComparisonPoint {
  department: string;
  avg_fatigue: number;
  avg_ergonomic: number;
  alert_count: number;
}

export interface SensorQualityPoint {
  time: string;
  signal_quality: number;
  packet_loss: number;
}

export interface AlertFrequencyPoint {
  day: string;
  info: number;
  warning: number;
  critical: number;
}

export interface SimulationThroughputPoint {
  time: string;
  events_per_sec: number;
  latency_ms: number;
}
