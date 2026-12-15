import { cn } from "@/lib/utils";

type StatusTone = "active" | "warning" | "critical" | "offline" | "paused";

interface StatusIndicatorProps {
  status: StatusTone | string;
  label?: string;
  className?: string;
}

const STATUS_STYLE: Record<string, { dot: string; text: string }> = {
  active: { dot: "bg-emerald-600", text: "text-emerald-700 dark:text-emerald-400" },
  running: { dot: "bg-emerald-600", text: "text-emerald-700 dark:text-emerald-400" },
  online: { dot: "bg-emerald-600", text: "text-emerald-700 dark:text-emerald-400" },
  connected: { dot: "bg-emerald-600", text: "text-emerald-700 dark:text-emerald-400" },
  break: { dot: "bg-amber-500", text: "text-amber-700 dark:text-amber-400" },
  paused: { dot: "bg-amber-500", text: "text-amber-700 dark:text-amber-400" },
  degraded: { dot: "bg-amber-500", text: "text-amber-700 dark:text-amber-400" },
  warning: { dot: "bg-amber-500", text: "text-amber-700 dark:text-amber-400" },
  alert: { dot: "bg-red-600", text: "text-red-700 dark:text-red-400" },
  critical: { dot: "bg-red-600", text: "text-red-700 dark:text-red-400" },
  error: { dot: "bg-red-600", text: "text-red-700 dark:text-red-400" },
  offline: { dot: "bg-slate-400", text: "text-slate-600 dark:text-slate-400" },
  stopped: { dot: "bg-slate-400", text: "text-slate-600 dark:text-slate-400" },
  idle: { dot: "bg-slate-400", text: "text-slate-600 dark:text-slate-400" },
  disconnected: { dot: "bg-slate-400", text: "text-slate-600 dark:text-slate-400" },
};

export function StatusIndicator({ status, label, className }: StatusIndicatorProps) {
  const key = status.toLowerCase();
  const style = STATUS_STYLE[key] ?? STATUS_STYLE.offline;
  return (
    <span className={cn("inline-flex items-center gap-1.5 text-xs font-medium capitalize", style.text, className)}>
      <span className={cn("h-2 w-2 rounded-full", style.dot)} aria-hidden="true" />
      <span>{label ?? status}</span>
    </span>
  );
}
