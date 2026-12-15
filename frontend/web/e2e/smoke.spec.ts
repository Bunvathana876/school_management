import { expect, test } from "@playwright/test";
import { signIn } from "./helpers";

test.describe("School Management System E2E smoke flows", () => {
  test("anonymous user is redirected to Flask login", async ({ page }) => {
    await page.goto("/admin/super/dashboard");
    await expect(page).toHaveURL(/\/login/);
    await expect(page.locator("#auth-heading")).toContainText("Sign in");
  });

  test("academic admin signs in with MFA, views dashboard, and opens Flask form", async ({ page }) => {
    await signIn(page, "ACA-001");
    await expect(page).toHaveURL(/\/admin\/academic\/dashboard/);
    await expect(page.getByText("ACA-001").first()).toBeVisible();

    // Verify seamless navigation from Next.js read view to Flask Jinja mutation form
    await page.goto("/admin/academic/parent-links/new");
    await expect(page).toHaveURL(/\/admin\/academic\/parent-links\/new/);
    await expect(page.locator('main input[name="csrf_token"]')).toBeAttached();
  });

  test("teacher views dashboard, schedule, and gradebooks", async ({ page }) => {
    await signIn(page, "TCH-001");
    await expect(page).toHaveURL(/\/teacher\/dashboard/);
    await expect(page.getByText("TCH-001").first()).toBeVisible();

    await page.goto("/teacher/schedule");
    await expect(page).toHaveURL(/\/teacher\/schedule/);
    await expect(page.locator("main")).toBeVisible();

    await page.goto("/teacher/gradebooks");
    await expect(page).toHaveURL(/\/teacher\/gradebooks/);
    await expect(page.locator("main")).toBeVisible();
  });

  test("student cannot access admin endpoints and can download own report PDF", async ({ page }) => {
    await signIn(page, "STU-001");
    await expect(page).toHaveURL(/\/portal\/overview/);

    // Cross-role API denial
    const denied = await page.request.get("/api/admin/super/users");
    expect(denied.status()).toBe(403);

    // Student report PDF download
    await page.goto("/portal/reports");
    await expect(page).toHaveURL(/\/portal\/reports/);
    const pdfLink = page.getByRole("link", { name: /PDF/i }).first();
    await expect(pdfLink).toBeVisible();
    const href = await pdfLink.getAttribute("href");
    expect(href).toBeTruthy();

    const pdfResponse = await page.request.get(href!);
    expect(pdfResponse.status()).toBe(200);
    expect(pdfResponse.headers()["content-type"]).toContain("application/pdf");
    const body = await pdfResponse.body();
    expect(body.subarray(0, 5).toString("ascii")).toBe("%PDF-");
  });

  test("parent views linked child portal and downloads child report PDF", async ({ page }) => {
    await signIn(page, "PAR-001");
    await expect(page).toHaveURL(/\/portal\/overview/);

    await page.goto("/portal/reports");
    const pdfLink = page.getByRole("link", { name: /PDF/i }).first();
    await expect(pdfLink).toBeVisible();
    const href = await pdfLink.getAttribute("href");
    expect(href).toBeTruthy();

    const pdfResponse = await page.request.get(href!);
    expect(pdfResponse.status()).toBe(200);
    expect(pdfResponse.headers()["content-type"]).toContain("application/pdf");
  });
});
