import { Badge } from "@/components/ui/badge";
import type { RiskLevel } from "@/types";

interface RiskIndicatorProps {
  level: RiskLevel;
  score?: number;
}

const RISK_VARIANT: Record<RiskLevel, "safe" | "secondary" | "warning" | "critical"> = {
  low: "safe",
  moderate: "secondary",
  high: "warning",
  critical: "critical",
};

export function RiskIndicator({ level, score }: RiskIndicatorProps) {
  return (
    <Badge variant={RISK_VARIANT[level]} className="capitalize tabular-nums">
      {level}
      {score !== undefined ? ` (${Math.round(score)})` : ""}
    </Badge>
  );
}
