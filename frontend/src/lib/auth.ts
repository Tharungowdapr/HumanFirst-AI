/**
 * Session persistence using sessionStorage so page reloads preserve the
 * authenticated session within the browser tab, while clearing on tab close.
 */
import type { AuthUser } from "@/types/hf";

const TOKEN_KEY = "hf_access_token";
const USER_KEY = "hf_current_user";

let accessToken: string | null = null;
let currentUser: AuthUser | null = null;

export function getAccessToken(): string | null {
  if (accessToken) return accessToken;
  if (typeof window !== "undefined") {
    accessToken = window.sessionStorage.getItem(TOKEN_KEY);
  }
  return accessToken;
}

export function getStoredUser(): AuthUser | null {
  if (currentUser) return currentUser;
  if (typeof window !== "undefined") {
    const raw = window.sessionStorage.getItem(USER_KEY);
    if (raw) {
      try {
        currentUser = JSON.parse(raw) as AuthUser;
      } catch {
        window.sessionStorage.removeItem(USER_KEY);
      }
    }
  }
  return currentUser;
}

export function setSession(token: string, user: AuthUser): void {
  accessToken = token;
  currentUser = user;
  if (typeof window !== "undefined") {
    window.sessionStorage.setItem(TOKEN_KEY, token);
    window.sessionStorage.setItem(USER_KEY, JSON.stringify(user));
  }
}

export function clearSession(): void {
  accessToken = null;
  currentUser = null;
  if (typeof window !== "undefined") {
    window.sessionStorage.removeItem(TOKEN_KEY);
    window.sessionStorage.removeItem(USER_KEY);
  }
}

export function isAuthenticated(): boolean {
  return Boolean(getAccessToken());
}
