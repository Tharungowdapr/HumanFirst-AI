import {
  clearSession,
  getAccessToken,
  getStoredUser,
  isAuthenticated,
  setSession,
} from "@/lib/auth";
import type { AuthUser } from "@/types/hf";

const user: AuthUser = {
  id: "11111111-1111-4111-8111-111111111111",
  org_id: "22222222-2222-4222-8222-222222222222",
  email: "admin@humanfirst.example.com",
  full_name: "Demo Administrator",
  role: "admin",
  is_active: true,
  created_at: "2026-01-01T00:00:00Z",
};

describe("in-memory auth session", () => {
  afterEach(() => clearSession());

  it("starts unauthenticated", () => {
    expect(getAccessToken()).toBeNull();
    expect(getStoredUser()).toBeNull();
    expect(isAuthenticated()).toBe(false);
  });

  it("stores and clears a session without persisting tokens", () => {
    setSession("demo-token", user);
    expect(getAccessToken()).toBe("demo-token");
    expect(getStoredUser()).toEqual(user);
    expect(isAuthenticated()).toBe(true);

    // In a browser environment, no token should be written to Web Storage.
    if (typeof Storage !== "undefined") {
      const storageSet = jest.spyOn(Storage.prototype, "setItem");
      setSession("another-token", user);
      expect(storageSet).not.toHaveBeenCalled();
      storageSet.mockRestore();
    }

    clearSession();
    expect(getAccessToken()).toBeNull();
    expect(getStoredUser()).toBeNull();
    expect(isAuthenticated()).toBe(false);
  });
});
