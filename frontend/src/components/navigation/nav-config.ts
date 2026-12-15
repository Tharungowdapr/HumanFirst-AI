import {
  Activity, BellRing, BookOpen, CalendarClock, Cpu, FlaskConical, Gauge, LayoutDashboard,
  PlugZap, Settings, ShieldCheck, TestTube2, Users,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { Permission } from "@/lib/permissions";

export type NavSection = "Start here" | "Review" | "System";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  permission: Permission;
  description: string;
  section: NavSection;
}

export const NAV_SECTIONS: NavSection[] = ["Start here", "Review", "System"];

export const NAV_ITEMS: NavItem[] = [
  {
    href: "/dashboard", label: "Overview", icon: LayoutDashboard,
    permission: "dashboard:view", description: "Where the project starts — goals, signals, next step",
    section: "Start here",
  },
  {
    href: "/model", label: "Model", icon: BookOpen,
    permission: "dashboard:view", description: "Data, pipeline, metrics and explainability",
    section: "Start here",
  },
  {
    href: "/simulation", label: "Live Simulation", icon: FlaskConical,
    permission: "simulation:view", description: "Generate simulated workers and watch the pipeline",
    section: "Start here",
  },
  {
    href: "/workers", label: "Workers", icon: Users,
    permission: "workers:view", description: "Worker directory and individual assessments",
    section: "Review",
  },
  {
    href: "/alerts", label: "Alerts", icon: BellRing,
    permission: "alerts:view", description: "Heuristic operational alerts for human triage",
    section: "Review",
  },
  {
    href: "/scheduling", label: "Scheduling", icon: CalendarClock,
    permission: "scheduling:view", description: "Proposals that require explicit human approval",
    section: "Review",
  },
  {
    href: "/analytics", label: "Workforce Analytics", icon: Gauge,
    permission: "dashboard:view", description: "Trends, distributions and CSV export",
    section: "Review",
  },
  {
    href: "/devices", label: "Devices", icon: Cpu,
    permission: "devices:view", description: "Device registry only — no real pairing",
    section: "System",
  },
  {
    href: "/integrations", label: "Integrations", icon: PlugZap,
    permission: "integrations:view", description: "Adapter capabilities and readiness tests",
    section: "System",
  },
  {
    href: "/settings", label: "Settings", icon: Settings,
    permission: "settings:view", description: "Display preferences and runtime metadata",
    section: "System",
  },
  {
    href: "/quality", label: "Quality", icon: TestTube2,
    permission: "dashboard:view", description: "Verified tests, coverage and CI evidence",
    section: "System",
  },
  {
    href: "/admin", label: "Administration", icon: ShieldCheck,
    permission: "admin:access", description: "System health and audit history",
    section: "System",
  },
];

export const GOAL_LINKS = [
  { title: "Understand the model", href: "/model", description: "What data trained it, how it performs, and why an indicator was raised." },
  { title: "Run a simulation", href: "/simulation", description: "Create simulated workers and watch every pipeline step in real time." },
  { title: "Review a decision", href: "/alerts", description: "See explainable reason codes, then approve or reject proposals in Scheduling." },
];

export const PIPELINE_STEPS = [
  { label: "Simulated sensor data", detail: "Synthetic windows with labelled SIMULATED data" },
  { label: "73 engineered features", detail: "Statistics and correlations from 10 channels" },
  { label: "Activity model", detail: "PAMAP2-trained Random Forest + fitted scaler" },
  { label: "Explainable indicators", detail: "SHAP features, rules and reason codes" },
  { label: "Human decision", detail: "Alerts and proposals require explicit review" },
];
