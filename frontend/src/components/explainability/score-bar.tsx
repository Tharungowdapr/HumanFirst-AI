import { cn } from "@/lib/utils";

type Tone = "primary" | "emerald" | "amber" | "red" | "indigo";

const TONES: Record<Tone, string> = {
  primary: "bg-primary",
  emerald: "bg-emerald-500",
  amber: "bg-amber-500",
  red: "bg-red-500",
  indigo: "bg-indigo-500",
};

interface ScoreBarProps {
  value: number;
  max?: number;
  tone?: Tone;
  className?: string;
}

export function ScoreBar({ value, max = 100, tone = "primary", className }: ScoreBarProps) {
  const ratio = max > 0 ? Math.min(100, Math.max(0, (value / max) * 100)) : 0;
  return (
    <div className={cn("h-1.5 w-full overflow-hidden rounded-full bg-muted", className)} aria-hidden="true">
      <div className={cn("h-full rounded-full transition-all duration-300", TONES[tone])} style={{ width: `${ratio}%` }} />
    </div>
  );
}
