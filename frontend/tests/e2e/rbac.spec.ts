import { expect, test, type Page } from "@playwright/test";

test.use({ viewport: { width: 1440, height: 900 } });

async function signIn(page: Page, email: string, password: string) {
  await page.goto("/login");
  const emailField = page.getByLabel("Work email");
  const passwordField = page.getByLabel("Password");
  await expect.poll(async () => {
    await emailField.fill(email);
    return emailField.inputValue();
  }).toBe(email);
  await expect.poll(async () => {
    await passwordField.fill(password);
    return passwordField.inputValue();
  }).toBe(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL(/\/dashboard$/, { timeout: 30000 });
}

test("administrators see every role-gated navigation section", async ({ page }) => {
  await signIn(page, "admin@humanfirst.example.com", "DemoAdmin!2026");
  const nav = page.locator('aside[aria-label="Main navigation"]');
  for (const label of ["Overview", "Model", "Workers", "Live Simulation", "Alerts", "Scheduling", "Devices", "Integrations", "Settings", "Administration"]) {
    await expect(nav.getByRole("link", { name: label })).toBeVisible();
  }
});

test("workers page renders without React duplicate-key warnings", async ({ page }) => {
  await signIn(page, "admin@humanfirst.example.com", "DemoAdmin!2026");
  const consoleErrors: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error") consoleErrors.push(message.text());
  });
  await page.locator('aside[aria-label="Main navigation"]').getByRole("link", { name: "Workers" }).click();
  await expect(page).toHaveURL(/\/workers$/);
  await expect(page.getByRole("heading", { name: "Worker directory" })).toBeVisible();
  await expect
    .poll(() => consoleErrors.filter((text) => text.includes("Encountered two children with the same key")))
    .toEqual([]);
});

test("operators never see administration or proposal management", async ({ page }) => {
  await signIn(page, "operator@humanfirst.example.com", "DemoOperator!2026");
  const nav = page.locator('aside[aria-label="Main navigation"]');
  await expect(nav.getByRole("link", { name: "Model" })).toBeVisible();
  await expect(nav.getByRole("link", { name: "Live Simulation" })).toBeVisible();
  await expect(nav.getByRole("link", { name: "Alerts" })).toBeVisible();
  await expect(nav.getByRole("link", { name: "Administration", exact: true })).toHaveCount(0);
  await expect(nav.getByRole("link", { name: "Scheduling", exact: true })).toHaveCount(0);
  await expect(nav.getByRole("link", { name: "Integrations", exact: true })).toHaveCount(0);
});

test("supervisors can review proposals but cannot open administration", async ({ page }) => {
  await signIn(page, "supervisor@humanfirst.example.com", "DemoSupervisor!2026");
  const nav = page.locator('aside[aria-label="Main navigation"]');
  await expect(nav.getByRole("link", { name: "Scheduling", exact: true })).toBeVisible();
  await expect(nav.getByRole("link", { name: "Administration", exact: true })).toHaveCount(0);
});

test("an operator's direct API call to admin health is rejected", async ({ page }) => {
  const login = await page.request.post("/api/v1/auth/login", {
    data: { email: "operator@humanfirst.example.com", password: "DemoOperator!2026" },
  });
  expect(login.ok()).toBeTruthy();
  const token = (await login.json()).access_token as string;
  const response = await page.request.get("/api/v1/admin/system-health", {
    headers: { Authorization: `Bearer ${token}` },
  });
  expect(response.status()).toBe(403);
});
