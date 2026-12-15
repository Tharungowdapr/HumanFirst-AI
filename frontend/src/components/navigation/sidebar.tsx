"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Activity, FlaskConical, ShieldCheck, X } from "lucide-react";
import { cn } from "@/lib/utils";
import { hasPermission } from "@/lib/permissions";
import { NAV_ITEMS, NAV_SECTIONS } from "./nav-config";
import { useAuth } from "@/features/authentication/auth-provider";
import type { UserRole } from "@/types";

interface SidebarProps {
  open: boolean;
  onClose: () => void;
}

export function Sidebar({ open, onClose }: SidebarProps) {
  const pathname = usePathname();
  const { user } = useAuth();
  const items = NAV_ITEMS.filter((item) => hasPermission(user?.role as UserRole, item.permission));

  return (
    <>
      {open ? (
        <button
          type="button"
          aria-label="Close navigation"
          className="fixed inset-0 z-40 bg-slate-950/60 lg:hidden"
          onClick={onClose}
        />
      ) : null}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-50 flex w-60 flex-col border-r border-slate-800 bg-gradient-to-b from-slate-950 via-slate-950 to-slate-900 text-slate-200 transition-transform lg:translate-x-0",
          open ? "translate-x-0" : "-translate-x-full"
        )}
        aria-label="Main navigation"
      >
        <div className="flex h-16 items-center justify-between border-b border-slate-800 px-5">
          <Link href="/dashboard" className="flex items-center gap-2.5" onClick={onClose}>
            <span className="flex h-8 w-8 items-center justify-center rounded-md bg-primary/15 text-primary">
              <Activity className="h-4.5 w-4.5" />
            </span>
            <span>
              <span className="block text-sm font-semibold tracking-wide text-white">HumanFirst AI</span>
              <span className="block text-[10px] uppercase tracking-[0.16em] text-slate-500">Explainable MVP</span>
            </span>
          </Link>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-slate-400 hover:text-white lg:hidden"
            aria-label="Close menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-5">
          {NAV_SECTIONS.map((section) => {
            const sectionItems = items.filter((item) => item.section === section);
            if (!sectionItems.length) return null;
            return (
              <div key={section}>
                <p className="px-2 pb-2 text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">
                  {section}
                </p>
                <div className="space-y-1">
                  {sectionItems.map((item) => {
                    const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
                    const Icon = item.icon;
                    return (
                      <Link
                        key={item.href}
                        href={item.href}
                        onClick={onClose}
                        title={item.description}
                        aria-current={active ? "page" : undefined}
                        className={cn(
                          "flex items-center gap-3 rounded-md border-l-2 px-3 py-2 text-[13px] transition-colors",
                          active
                            ? "border-emerald-400 bg-gradient-to-r from-slate-800 to-slate-800/40 font-medium text-white shadow-sm"
                            : "border-transparent text-slate-400 hover:bg-slate-900 hover:text-slate-100"
                        )}
                      >
                        <Icon className={cn("h-4 w-4 shrink-0", active ? "text-emerald-400" : "")} />
                        <span>{item.label}</span>
                        {item.href === "/simulation" ? (
                          <FlaskConical className="ml-auto h-3 w-3 text-indigo-400" aria-label="Simulated data available" />
                        ) : null}
                      </Link>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </nav>

        <div className="border-t border-slate-800 px-4 py-4">
          <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-3">
            <p className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" /> Decision support
            </p>
            <p className="mt-1 text-xs leading-5 text-slate-400">
              Heuristic indicators are not medical diagnoses. A human must approve every action.
            </p>
          </div>
          <p className="mt-3 text-[10px] text-slate-600">MVP v0.1 · Local demonstration</p>
        </div>
      </aside>
    </>
  );
}
