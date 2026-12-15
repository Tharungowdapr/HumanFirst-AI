import { z } from "zod";

export const loginSchema = z.object({
  email: z.string().email("Enter a valid corporate email address"),
  password: z.string().min(6, "Password must be at least 6 characters"),
});

export type LoginFormValues = z.infer<typeof loginSchema>;

export const simulationConfigSchema = z.object({
  worker_count: z.number().int().min(1).max(200),
  tick_rate_hz: z.number().min(0.5).max(20),
  noise_level: z.number().min(0).max(1),
  fatigue_drift_rate: z.number().min(0).max(2),
  anomaly_probability: z.number().min(0).max(0.5),
  preset: z.enum(["normal_shift", "high_load", "fatigue_stress", "sensor_dropout"]),
});

export type SimulationConfigValues = z.infer<typeof simulationConfigSchema>;

export const workerCreateSchema = z.object({
  employee_code: z.string().min(3, "Employee code is required"),
  full_name: z.string().min(2, "Full name is required"),
  department: z.string().min(2, "Department is required"),
  role_title: z.string().min(2, "Role title is required"),
  shift: z.enum(["morning", "afternoon", "night"]),
});

export type WorkerCreateValues = z.infer<typeof workerCreateSchema>;

export const settingsSchema = z.object({
  organization_name: z.string().min(2, "Organization name is required"),
  fatigue_warning_threshold: z.number().min(40).max(95),
  fatigue_critical_threshold: z.number().min(50).max(100),
  ergonomic_alert_threshold: z.number().min(20).max(90),
  retention_days: z.number().int().min(7).max(365),
  auto_acknowledge_low_alerts: z.boolean(),
});

export type SettingsFormValues = z.infer<typeof settingsSchema>;
