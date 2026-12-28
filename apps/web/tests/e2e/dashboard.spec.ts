import { expect, type Page, test } from "@playwright/test";

const EMAIL = process.env.MPS_E2E_EMAIL ?? "demo@example.com";
const PASSWORD = process.env.MPS_E2E_PASSWORD ?? "demo-password-123";

async function login(page: Page) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(EMAIL);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
}

test("redirects to login and rejects a wrong password", async ({ page }) => {
  await page.goto("/discover");
  await expect(page).toHaveURL(/\/login\?redirect=/);
  await page.getByLabel("Email").fill(EMAIL);
  await page.getByLabel("Password").fill("definitely-wrong");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("alert")).toHaveText("Invalid email or password");
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Discover" })).toBeVisible();
});

test("create, start and pause a scan; matches appear and can be watched", async ({ page }) => {
  await login(page);
  const name = `E2E ${Date.now()}`;
  await page.getByRole("link", { name: "New scan" }).first().click();

  await page.getByRole("button", { name: "Create search" }).click();
  await expect(page.getByText("String should have at least 1 character")).toBeVisible();

  await page.getByLabel("Search name").fill(name);
  await page.getByLabel("Keywords", { exact: true }).fill(`e2e-${Date.now()}`);
  await page.keyboard.press("Enter");
  await page.getByLabel(/Maximum price/).fill("900");
  // The only enabled marketplace is preselected.
  await expect(page.getByRole("button", { name: "Mock Marketplace (test data)" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await page.getByRole("button", { name: "1 min", exact: true }).click();
  await page.getByRole("button", { name: "Create search" }).click();

  await expect(page.getByRole("heading", { name })).toBeVisible();
  await expect(page.getByText("Draft").first()).toBeVisible();
  await page.getByRole("button", { name: "Start" }).click();
  await expect(page.getByRole("button", { name: "Pause" })).toBeVisible();

  // The scheduler queues the first run at once; the worker completes it within seconds.
  await expect(page.getByText("Completed").first()).toBeVisible({ timeout: 45_000 });
  await expect(page.locator('a[href^="/listings/"]').first()).toBeVisible({ timeout: 20_000 });

  const card = page.locator('a[href^="/listings/"]').first();
  await card.getByRole("button", { name: "Add to watchlist" }).click();
  await expect(card.getByRole("button", { name: "Remove from watchlist" })).toBeVisible();

  await page.getByRole("button", { name: "Pause" }).click();
  await expect(page.getByRole("button", { name: "Resume" })).toBeVisible();

  await page.getByRole("link", { name: "Watchlist", exact: true }).first().click();
  await expect(page.locator('a[href^="/listings/"]').first()).toBeVisible();

  await page.getByRole("link", { name: "Scan History", exact: true }).first().click();
  await expect(page.getByRole("link", { name }).first()).toBeVisible();

  // Clean up so repeated runs do not pile up active searches.
  await page.getByRole("link", { name }).first().click();
  await page.getByRole("button", { name: "Delete search" }).click();
  await page.getByRole("button", { name: "Confirm delete" }).click();
  await expect(page.getByRole("heading", { name: "Search Profiles" })).toBeVisible();
});

test("connector health check and settings validation", async ({ page }) => {
  await login(page);
  await page.getByRole("link", { name: "Connectors", exact: true }).first().click();
  await page.getByRole("button", { name: "Health check" }).first().click();
  await expect(page.getByText("Ready").first()).toBeVisible();

  await page.getByRole("button", { name: "Settings" }).first().click();
  await page.getByLabel("Concurrency").fill("99");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText(/less than or equal to 50/)).toBeVisible();
  await page.getByRole("button", { name: "Cancel" }).click();
});

test("theme toggle persists and sign out ends the session", async ({ page }) => {
  await login(page);
  await page.getByRole("link", { name: "Settings", exact: true }).first().click();
  await page.getByRole("button", { name: /Light/ }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.getByRole("button", { name: /Dark/ }).click();
  await expect(page.locator("html")).not.toHaveAttribute("data-theme", "light");

  await page.getByRole("main").getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login/);
  await page.goto("/");
  await expect(page).toHaveURL(/\/login/);
});
