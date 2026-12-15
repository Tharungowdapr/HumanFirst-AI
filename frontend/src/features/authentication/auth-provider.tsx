"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { apiClient } from "@/lib/api-client";
import { clearSession, getAccessToken, getStoredUser, setSession } from "@/lib/auth";
import type { AuthUser } from "@/types/hf";

interface AuthContextValue {
  user: AuthUser | null;
  ready: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  hasRole: (...roles: AuthUser["role"][]) => boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    setUser(getStoredUser());
    setReady(true);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const result = await apiClient.post<{ access_token: string }>("/auth/login", { email, password });
    // The session is not in memory yet, so pass the freshly issued token
    // explicitly for this one bootstrap request.
    const me = await apiClient.get<AuthUser>("/auth/me", undefined, result.access_token);
    // Tokens are kept in memory only (never in browser storage).
    setSession(result.access_token, me);
    setUser(me);
  }, []);

  const logout = useCallback(async () => {
    try {
      if (getAccessToken()) await apiClient.post("/auth/logout");
    } finally {
      clearSession();
      setUser(null);
    }
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      ready,
      login,
      logout,
      hasRole: (...roles) => Boolean(user && roles.includes(user.role)),
    }),
    [user, ready, login, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
