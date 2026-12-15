"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { toast } from "sonner";
import { Activity, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/features/authentication/auth-provider";

const schema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});
type FormValues = z.infer<typeof schema>;

const DEFAULT_NEXT = "/dashboard";
const NEXT_LABELS: Record<string, string> = {
  "/simulation": "Live Simulation",
  "/model": "Model details",
  "/workers": "Workers",
  "/alerts": "Alerts",
  "/scheduling": "Scheduling",
  "/analytics": "Workforce Analytics",
  "/quality": "Quality & verification",
  "/settings": "Settings",
  "/admin": "Administration",
};

/** Only allow same-origin, root-relative paths — never an open redirect. */
function safeNext(raw: string | null): string {
  if (!raw || !raw.startsWith("/") || raw.startsWith("//") || raw.includes("\\")) return DEFAULT_NEXT;
  return raw;
}

function LoginContent() {
  const { login, user, ready } = useAuth();
  const router = useRouter();
  const nextPath = safeNext(useSearchParams().get("next"));
  const [busy, setBusy] = useState(false);
  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { email: "admin@humanfirst.example.com", password: "" },
  });

  useEffect(() => {
    if (ready && user) router.replace(nextPath);
  }, [ready, user, router, nextPath]);

  const onSubmit = async (values: FormValues) => {
    setBusy(true);
    try {
      await login(values.email, values.password);
      toast.success("Signed in");
      router.replace(nextPath);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Sign-in failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <section className="hidden flex-col justify-between bg-slate-950 p-12 text-slate-100 lg:flex">
        <div className="flex items-center gap-3">
          <span className="flex h-9 w-9 items-center justify-center rounded-md bg-slate-100 text-slate-900">
            <Activity className="h-5 w-5" />
          </span>
          <span className="text-sm font-semibold tracking-[0.18em] uppercase">HumanFirst AI</span>
        </div>
        <div className="max-w-lg">
          <p className="mb-4 text-xs font-semibold tracking-[0.2em] text-emerald-400 uppercase">
            Industry 5.0 · Human-centred operations
          </p>
          <h1 className="text-4xl font-semibold leading-tight tracking-tight">
            Technology that adapts work to people.
          </h1>
          <p className="mt-5 text-sm leading-7 text-slate-300">
            Monitor permitted activity, understand heuristic workload indicators, and review
            supervisor-approved task rotations — with every recommendation explained.
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs text-slate-400">
          <ShieldCheck className="h-4 w-4" /> Decision support only · not a medical device
        </div>
      </section>
      <section className="flex items-center justify-center bg-background p-6">
        <div className="w-full max-w-sm">
          <div className="mb-8 lg:hidden">
            <span className="text-lg font-semibold">HumanFirst AI</span>
          </div>
          <h2 className="text-2xl font-semibold tracking-tight">Sign in</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            {nextPath === DEFAULT_NEXT
              ? "Use a demo account to explore the platform."
              : `Sign in to continue to ${NEXT_LABELS[nextPath] ?? "the page you requested"}.`}
          </p>
          <form onSubmit={form.handleSubmit(onSubmit)} className="mt-8 space-y-4" noValidate>
            <div className="space-y-1.5">
              <Label htmlFor="email">Work email</Label>
              <Input id="email" type="email" autoComplete="username" {...form.register("email")} />
              {form.formState.errors.email && (
                <p className="text-xs text-destructive">{form.formState.errors.email.message}</p>
              )}
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="password">Password</Label>
              <Input id="password" type="password" autoComplete="current-password" {...form.register("password")} />
              {form.formState.errors.password && (
                <p className="text-xs text-destructive">{form.formState.errors.password.message}</p>
              )}
            </div>
            <Button type="submit" className="w-full" disabled={busy}>
              {busy ? "Signing in…" : "Sign in"}
            </Button>
          </form>
          <div className="mt-8 rounded-md border border-dashed bg-muted/40 p-4 text-xs leading-6 text-muted-foreground">
            <p className="font-medium text-foreground">Demo credentials</p>
            <p>admin@humanfirst.example.com · DemoAdmin!2026</p>
            <p>supervisor@humanfirst.example.com · DemoSupervisor!2026</p>
            <p>operator@humanfirst.example.com · DemoOperator!2026</p>
          </div>
        </div>
      </section>
    </main>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-background" aria-label="Loading sign in" />}>
      <LoginContent />
    </Suspense>
  );
}
