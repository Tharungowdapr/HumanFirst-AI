"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Toaster } from "sonner";
import { ThemeProvider } from "next-themes";
import { useState } from "react";
import { AuthProvider } from "@/features/authentication/auth-provider";
import { LiveEventProvider } from "@/components/live-event-provider";

export function Providers({ children }: { children: React.ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 5_000,
            retry: 1,
            refetchOnWindowFocus: false,
          },
        },
      })
  );
  return (
    <ThemeProvider attribute="class" defaultTheme="dark" enableSystem={false} disableTransitionOnChange>
      <QueryClientProvider client={client}>
        <AuthProvider>
          <LiveEventProvider>
            {children}
            <Toaster position="bottom-right" richColors closeButton />
          </LiveEventProvider>
        </AuthProvider>
      </QueryClientProvider>
    </ThemeProvider>
  );
}
