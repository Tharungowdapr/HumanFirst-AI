import { ArrowRight } from "lucide-react";
import { cn } from "@/lib/utils";

export interface PipelineStep {
  label: string;
  detail: string;
}

interface PipelineFlowProps {
  steps: PipelineStep[];
  compact?: boolean;
  activeIndex?: number | undefined;
}

export function PipelineFlow({
  steps,
  compact = false,
  activeIndex,
}: PipelineFlowProps) {
  return (
    <ol className="flex flex-col gap-2 lg:flex-row lg:items-stretch lg:gap-1">
      {steps.map((step, index) => {
        const active = activeIndex != null && activeIndex === index;
        const showArrow = index < steps.length - 1 && activeIndex != null && activeIndex >= index;
        return (
          <li key={step.label} className="flex flex-1 items-start gap-1">
            <div
              className={cn(
                "min-w-0 flex-1 rounded-lg border bg-muted/30 transition-colors",
                active ? "border-primary/50 bg-primary/10 shadow-sm" : "border-border",
                compact ? "p-2.5" : "p-3"
              )}
            >
              <p className={cn(
                "flex items-center gap-2 text-[10px] font-semibold uppercase tracking-wider",
                active ? "text-foreground" : "text-muted-foreground"
              )}>
                <span className={cn(
                  "flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[10px]",
                  active ? "bg-primary text-primary-foreground" : "bg-primary/15 text-primary"
                )}>
                  {index + 1}
                </span>
                <span className="truncate">{step.label}</span>
                {active ? <span className="ml-auto text-[9px] text-primary">Now</span> : null}
              </p>
              <p className="mt-1 text-[11px] leading-5 text-muted-foreground">{step.detail}</p>
            </div>
            {showArrow ? (
              <ArrowRight
                className={cn(
                  "mt-4 flex h-4 w-4 shrink-0 text-primary",
                  active ? "opacity-100" : "opacity-50"
                )}
                aria-label={active ? "Data flowing to next step" : "Step transition"}
              />
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}
