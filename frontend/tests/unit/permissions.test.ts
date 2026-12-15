import { getRoleLabel, hasPermission } from "@/lib/permissions";

describe("frontend RBAC map", () => {
  it("gives administrators every capability including admin access", () => {
    expect(hasPermission("admin", "admin:access")).toBe(true);
    expect(hasPermission("admin", "simulation:control")).toBe(true);
    expect(hasPermission("admin", "settings:edit")).toBe(true);
  });

  it("does not give operators admin or management capabilities", () => {
    expect(hasPermission("operator", "admin:access")).toBe(false);
    expect(hasPermission("operator", "settings:edit")).toBe(false);
    expect(hasPermission("operator", "workers:manage")).toBe(false);
    expect(hasPermission("operator", "simulation:control")).toBe(true);
  });

  it("denies unknown or missing roles by default", () => {
    expect(hasPermission(undefined, "dashboard:view")).toBe(false);
    expect(hasPermission(undefined, "admin:access")).toBe(false);
  });

  it("provides human-readable role labels", () => {
    expect(getRoleLabel("safety_officer")).toBe("Safety Officer");
    expect(getRoleLabel("admin")).toBe("Administrator");
  });
});
