import { FlaskConical } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

interface SimulatedBadgeProps {
  className?: string;
  compact?: boolean;
}

export function SimulatedBadge({ className, compact = false }: SimulatedBadgeProps) {
  return (
    <Badge
      variant="simulated"
      className={cn("gap-1 font-mono uppercase tracking-wider", className)}
      data-testid="simulated-data-badge"
    >
      <FlaskConical className="h-3 w-3" />
      <span>{compact ? "SIMULATED" : "SIMULATED DATA"}</span>
    </Badge>
  );
}
