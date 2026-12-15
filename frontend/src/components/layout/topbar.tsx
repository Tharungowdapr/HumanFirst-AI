"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Bell, ChevronRight, Menu, Moon, Sun, Wifi, WifiOff } from "lucide-react";
import { useTheme } from "next-themes";
import { Button } from "@/components/ui/button";
import { SimulatedBadge } from "@/components/ui/simulated-badge";
import { StatusIndicator } from "@/components/ui/status-indicator";
import { useAuth } from "@/features/authentication/auth-provider";
import { useLiveEvents } from "@/components/live-event-provider";
import { getRoleLabel } from "@/lib/permissions";
import { NAV_ITEMS } from "@/components/navigation/nav-config";
import { getInitials } from "@/lib/utils";

interface TopbarProps {
  onOpenSidebar: () => void;
}

export function Topbar({ onOpenSidebar }: TopbarProps) {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const { status, eventCount } = useLiveEvents();
  const { resolvedTheme, setTheme } = useTheme();
  const current = NAV_ITEMS.find((item) => pathname === item.href || pathname.startsWith(`${item.href}/`));
  const segments = pathname.split("/").filter(Boolean);

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center gap-4 border-b border-border bg-card/95 px-4 backdrop-blur lg:px-6">
      <Button variant="ghost" size="icon" className="lg:hidden" onClick={onOpenSidebar} aria-label="Open navigation">
        <Menu className="h-5 w-5" />
      </Button>

      <div className="min-w-0 flex-1">
        <nav aria-label="Breadcrumb" className="flex items-center gap-1 text-xs text-muted-foreground">
          <Link href="/dashboard" className="hover:text-foreground">Workspace</Link>
          {segments.map((segment, index) => (
            <span key={`${segment}-${index}`} className="flex items-center gap-1">
              <ChevronRight className="h-3 w-3" />
              <span className={index === segments.length - 1 ? "font-medium text-foreground" : "capitalize"}>
                {index === segments.length - 1 ? current?.label ?? segment : segment.replace(/s$/, "")}
              </span>
            </span>
          ))}
        </nav>
        <p className="mt-0.5 truncate text-[11px] text-muted-foreground">
          HumanFirst Demo Factory · Asia/Kolkata (display) · UTC (storage)
        </p>
      </div>

      <div className="hidden items-center gap-3 md:flex">
        <SimulatedBadge compact />
        <span className="inline-flex items-center gap-1.5 rounded-md border border-border px-2 py-1 text-[11px] text-muted-foreground">
          {status === "connected" ? <Wifi className="h-3.5 w-3.5 text-emerald-600" /> : <WifiOff className="h-3.5 w-3.5 text-slate-400" />}
          Live {status === "connected" ? `${eventCount} events` : status}
        </span>
        <StatusIndicator status="active" label="API healthy" />
      </div>

      <Button
        variant="ghost"
        size="icon"
        onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
        aria-label="Toggle color theme"
      >
        {resolvedTheme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
      </Button>

      <Link href="/alerts" aria-label="Alerts" className="relative hidden rounded-md p-2 text-muted-foreground hover:bg-accent sm:block">
        <Bell className="h-4 w-4" />
      </Link>

      <div className="flex items-center gap-2 border-l border-border pl-3">
        <span className="flex h-8 w-8 items-center justify-center rounded-md bg-primary/10 text-xs font-semibold text-primary">
          {getInitials(user?.full_name ?? "User")}
        </span>
        <div className="hidden xl:block">
          <p className="text-xs font-medium leading-tight">{user?.full_name}</p>
          <p className="text-[10px] text-muted-foreground">{user ? getRoleLabel(user.role) : ""}</p>
        </div>
        <Button variant="ghost" size="sm" className="hidden text-xs xl:inline-flex" onClick={() => void logout()}>
          Sign out
        </Button>
      </div>
    </header>
  );
}
