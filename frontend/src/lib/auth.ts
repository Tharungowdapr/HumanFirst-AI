/**
 * In-memory session storage. Access tokens are deliberately NOT persisted in
 * localStorage/sessionStorage: browser storage is readable by any script on
 * the origin. A production deployment should use an HttpOnly refresh cookie.
 */
import type { AuthUser } from "@/types/hf";

let accessToken: string | null = null;
let currentUser: AuthUser | null = null;

export function getAccessToken(): string | null {
  return accessToken;
}

export function getStoredUser(): AuthUser | null {
  return currentUser;
}

export function setSession(token: string, user: AuthUser): void {
  accessToken = token;
  currentUser = user;
}

export function clearSession(): void {
  accessToken = null;
  currentUser = null;
}

export function isAuthenticated(): boolean {
  return Boolean(accessToken);
}
