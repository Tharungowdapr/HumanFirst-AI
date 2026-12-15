import type { AuthUser } from "@/types/hf";

const USER: AuthUser = {
  id: "user-1",
  org_id: "org-1",
  email: "admin@humanfirst.example.com",
  full_name: "Demo Administrator",
  role: "admin",
  is_active: true,
  created_at: "2026-01-01T00:00:00Z",
};

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

describe("apiClient", () => {
  beforeEach(() => {
    jest.resetModules();
    process.env.NEXT_PUBLIC_API_URL = "";
  });

  it("builds relative URLs, omits empty params and attaches the bearer token", async () => {
    const fetchMock = jest.fn().mockResolvedValue(jsonResponse({ ok: true }));
    global.fetch = fetchMock as unknown as typeof fetch;
    const { setSession } = await import("@/lib/auth");
    setSession("token-123", USER);

    const { apiClient } = await import("@/lib/api-client");
    const result = await apiClient.get<{ ok: boolean }>("/workers", {
      department_id: undefined,
      search: "assembly",
      simulated: false,
    });

    expect(result).toEqual({ ok: true });
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/v1/workers?search=assembly&simulated=false");
    expect((init.headers as Record<string, string>).Authorization).toBe("Bearer token-123");
    expect((init.headers as Record<string, string>)["Content-Type"]).toBe("application/json");
  });

  it("raises HttpError with the stable backend error message", async () => {
    global.fetch = jest.fn().mockResolvedValue(
      jsonResponse({ error: { code: "forbidden", message: "Permission denied" } }, 403)
    ) as unknown as typeof fetch;

    const { apiClient, HttpError } = await import("@/lib/api-client");
    await expect(apiClient.get("/admin/system-health")).rejects.toMatchObject({
      name: "HttpError",
      status: 403,
      message: "Permission denied",
    });
    await expect(apiClient.get("/missing")).rejects.toBeInstanceOf(HttpError);
  });

  it("clears the session on 401 so stale tokens are never reused", async () => {
    global.fetch = jest.fn().mockResolvedValue(
      jsonResponse({ detail: "Unauthorized" }, 401)
    ) as unknown as typeof fetch;
    const { setSession, getAccessToken } = await import("@/lib/auth");
    setSession("expired-token", USER);
    expect(getAccessToken()).toBe("expired-token");

    const { apiClient } = await import("@/lib/api-client");
    await expect(apiClient.get("/auth/me")).rejects.toMatchObject({ status: 401 });
    expect(getAccessToken()).toBeNull();
  });

  it("supports an explicit token for bootstrap calls before a session exists", async () => {
    global.fetch = jest.fn().mockResolvedValue(jsonResponse({ email: "admin@humanfirst.example.com" })) as unknown as typeof fetch;

    const { apiClient } = await import("@/lib/api-client");
    await apiClient.get("/auth/me", undefined, "fresh-login-token");

    const [, init] = (global.fetch as jest.Mock).mock.calls[0] as [string, RequestInit];
    expect((init.headers as Record<string, string>).Authorization).toBe("Bearer fresh-login-token");
  });

  it("returns undefined for 204 responses", async () => {
    global.fetch = jest.fn().mockResolvedValue({
      ok: true,
      status: 204,
      json: async () => {
        throw new Error("no body");
      },
    } as unknown as Response) as unknown as typeof fetch;

    const { apiClient } = await import("@/lib/api-client");
    await expect(apiClient.delete("/alerts/1")).resolves.toBeUndefined();
  });
});
