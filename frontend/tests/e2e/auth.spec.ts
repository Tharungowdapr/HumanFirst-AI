import { expect, test, type Page } from "@playwright/test";

// The sign-out control is only rendered at the xl breakpoint.
test.use({ viewport: { width: 1440, height: 900 } });

const ACCOUNTS = {
  admin: { email: "admin@humanfirst.example.com", password: "DemoAdmin!2026" },
  operator: { email: "operator@humanfirst.example.com", password: "DemoOperator!2026" },
};

async function signIn(page: Page, account: { email: string; password: string }) {
  await page.goto("/login");
  const email = page.getByLabel("Work email");
  const password = page.getByLabel("Password");
  // Development-mode hydration can re-apply the default email after an early
  // fill, so retry until React Hook Form reports the intended value.
  await expect.poll(async () => {
    await email.fill(account.email);
    return email.inputValue();
  }).toBe(account.email);
  await expect.poll(async () => {
    await password.fill(account.password);
    return password.inputValue();
  }).toBe(account.password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL(/\/dashboard$/, { timeout: 30000 });
}

test("unauthenticated workspace access redirects to login", async ({ page }) => {
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login\?next=%2Fdashboard$/);
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
});

test("invalid credentials do not create a session", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Work email").fill(ACCOUNTS.admin.email);
  await page.getByLabel("Password").fill("DefinitelyWrong!2026");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL(/\/login(?:\?|$)/);
  await expect(page.getByText(/invalid|incorrect|unauthorized|failed|credentials/i).first()).toBeVisible({
    timeout: 15000,
  });
});

test("a demo account can sign in and reach the workspace", async ({ page }) => {
  await signIn(page, ACCOUNTS.admin);
  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.locator('aside[aria-label="Main navigation"]')).toBeVisible();
  await expect(page.getByTestId("simulated-data-badge").first()).toContainText("SIMULATED");
});

test("session is in-memory only and sign out returns to login", async ({ page }) => {
  await signIn(page, ACCOUNTS.operator);
  await expect(page).toHaveURL(/\/dashboard$/);

  const storage = await page.evaluate(() => ({
    localKeys: Object.keys(localStorage),
    sessionKeys: Object.keys(sessionStorage),
  }));
  expect(storage.localKeys).toEqual([]);
  expect(storage.sessionKeys).toEqual([]);

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login(?:\?|$)/);
});

test("a refresh on Live Simulation returns there after signing in", async ({ page }) => {
  await signIn(page, ACCOUNTS.admin);
  await page.getByRole("link", { name: /Live Simulation/ }).first().click();
  await expect(page).toHaveURL(/\/simulation$/);
  await expect(page.getByRole("heading", { name: "Live simulation" })).toBeVisible();

  // Auth is deliberately in-memory, so a hard reload asks again — but it must
  // remember where the user was going instead of dropping them on Overview.
  await page.reload();
  await expect(page).toHaveURL(/\/login\?next=%2Fsimulation$/);
  await expect(page.getByText("Sign in to continue to Live Simulation.")).toBeVisible();

  await page.getByLabel("Password").fill(ACCOUNTS.admin.password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL(/\/simulation$/);
  await expect(page.getByRole("heading", { name: "Live simulation" })).toBeVisible();
});
