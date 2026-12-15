import type { UserRole } from "@/types";

export type Permission =
  | "dashboard:view"
  | "workers:view"
  | "workers:manage"
  | "simulation:view"
  | "simulation:control"
  | "alerts:view"
  | "alerts:acknowledge"
  | "alerts:resolve"
  | "scheduling:view"
  | "scheduling:manage"
  | "devices:view"
  | "devices:manage"
  | "integrations:view"
  | "integrations:manage"
  | "settings:view"
  | "settings:edit"
  | "admin:access";

const ROLE_PERMISSIONS: Record<UserRole, Permission[]> = {
  admin: [
    "dashboard:view", "workers:view", "workers:manage", "simulation:view", "simulation:control",
    "alerts:view", "alerts:acknowledge", "alerts:resolve", "scheduling:view", "scheduling:manage",
    "devices:view", "devices:manage", "integrations:view", "integrations:manage",
    "settings:view", "settings:edit", "admin:access",
  ],
  supervisor: [
    "dashboard:view", "workers:view", "workers:manage", "simulation:view", "simulation:control",
    "alerts:view", "alerts:acknowledge", "alerts:resolve", "scheduling:view", "scheduling:manage",
    "devices:view", "settings:view",
  ],
  operator: [
    "dashboard:view", "workers:view", "simulation:view", "simulation:control",
    "alerts:view", "alerts:acknowledge", "devices:view", "settings:view",
  ],
  worker: ["dashboard:view", "alerts:view", "scheduling:view", "settings:view"],
  safety_officer: [
    "dashboard:view", "workers:view", "simulation:view", "alerts:view", "alerts:acknowledge",
    "alerts:resolve", "scheduling:view", "scheduling:manage", "settings:view",
  ],
  viewer: ["dashboard:view", "workers:view", "alerts:view", "scheduling:view", "settings:view"],
};

export function hasPermission(role: UserRole | undefined, permission: Permission): boolean {
  if (!role) return false;
  return ROLE_PERMISSIONS[role]?.includes(permission) ?? false;
}

export function getRoleLabel(role: UserRole): string {
  const labels: Record<UserRole, string> = {
    admin: "Administrator",
    supervisor: "Supervisor",
    operator: "Operator",
    worker: "Worker",
    safety_officer: "Safety Officer",
    viewer: "Viewer",
  };
  return labels[role];
}
