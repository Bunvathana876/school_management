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

    // Sign out from a Next.js workspace page (verifies CSRF + HTTPS Referrer-Policy).
    await page.getByRole("button", { name: "Sign out" }).first().click();
    await expect(page).toHaveURL(/\/login/);
    const afterLogout = await page.request.get("/api/session", {
      headers: { Accept: "application/json" },
    });
    expect(afterLogout.status()).toBe(403);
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

  test("teacher submits attendance and verifies the saved result after reload", async ({ page }) => {
    await signIn(page, "TCH-001");

    // Check this week and the previous week so the 48-hour edit window is found
    // even early on Monday morning before the first Monday lesson starts.
    const weekRes = await page.request.get("/api/teacher/week");
    expect(weekRes.status()).toBe(200);
    const currentWeek = (await weekRes.json()) as {
      week: string;
      days: { date: string; lessons: { available: boolean; sheet_href: string }[] }[];
    };

    const prevDate = new Date(`${currentWeek.week}T00:00:00Z`);
    prevDate.setUTCDate(prevDate.getUTCDate() - 7);
    const prevWeekRes = await page.request.get(
      `/api/teacher/week?week=${prevDate.toISOString().slice(0, 10)}`,
    );
    expect(prevWeekRes.status()).toBe(200);
    const previousWeek = (await prevWeekRes.json()) as typeof currentWeek;

    const candidateHrefs = [...previousWeek.days, ...currentWeek.days]
      .flatMap((day) => day.lessons)
      .filter((lesson) => lesson.available)
      .map((lesson) => lesson.sheet_href)
      .reverse();

    expect(candidateHrefs.length).toBeGreaterThan(0);

    let editableHref: string | null = null;
    for (const href of candidateHrefs) {
      await page.goto(href);
      const canOpen = (await page.locator('button[name="intent"][value="open"]').count()) > 0;
      const canEdit = (await page.locator("form[data-attendance-form]").count()) > 0;
      if (canOpen || canEdit) {
        editableHref = href;
        break;
      }
    }

    expect(editableHref, "Expected at least one lesson inside the 48-hour attendance edit window").toBeTruthy();

    // Open the lesson occurrence first if it has not been opened yet.
    const openBtn = page.locator('button[name="intent"][value="open"]');
    if ((await openBtn.count()) > 0) {
      await page.locator('input[name="held_confirmed"]').check();
      await openBtn.click();
      await expect(page.locator("form[data-attendance-form]")).toBeVisible();
    }

    const remarkText = `E2E attendance check ${Date.now()}`;
    await page.locator('input[name="marks-0-status"][value="present"]').check();
    await page.locator('input[name="marks-1-status"][value="late"]').check();
    await page.locator('textarea[name="marks-1-remark"]').fill(remarkText);
    await page.locator('input[name="reviewed"]').check();

    await Promise.all([
      page.waitForNavigation({ waitUntil: "networkidle" }),
      page.locator('button[name="intent"][value="submit"]').click(),
    ]);

    // Reload from the server to confirm PostgreSQL persistence.
    await page.reload({ waitUntil: "networkidle" });
    await expect(page.locator("main strong", { hasText: /^Submitted$/i }).first()).toBeVisible();
    await expect(page.locator('input[name="marks-0-status"][value="present"]')).toBeChecked();
    await expect(page.locator('input[name="marks-1-status"][value="late"]')).toBeChecked();
    await expect(page.locator('textarea[name="marks-1-remark"]')).toHaveValue(remarkText);
  });

  test("student and parent cannot open another student's record by changing object IDs", async ({
    browser,
    baseURL,
    ignoreHTTPSErrors,
  }) => {
    const contextOptions = { baseURL, ignoreHTTPSErrors };

    // 1. As parent PAR-001, discover both linked children's report IDs, then probe an unlinked student_id.
    const parentContext = await browser.newContext(contextOptions);
    const parentPage = await parentContext.newPage();
    try {
      await signIn(parentPage, "PAR-001");
      await expect(parentPage).toHaveURL(/\/portal\/overview/);
      const reportsRes = await parentPage.request.get("/api/portal/reports");
      expect(reportsRes.status()).toBe(200);
      const { rows } = (await reportsRes.json()) as {
        rows: { id: number; student_id: number; student_code: string; pdf_href: string }[];
      };
      const stu1 = rows.find((row) => row.student_code === "STU-P01");
      const stu2 = rows.find((row) => row.student_code === "STU-P02");
      expect(stu1).toBeTruthy();
      expect(stu2).toBeTruthy();

      // Parent changing student_id to an unlinked ID on Next.js overview must be denied (no data leaked).
      await parentPage.goto("/portal/overview?student_id=999999");
      await expect(parentPage.locator('main [role="alert"]')).toBeVisible();

      // Parent changing student_id on Flask attendance and report PDF must return 403.
      const deniedAttendance = await parentPage.goto("/portal/attendance?student_id=999999");
      expect(deniedAttendance?.status()).toBe(403);

      const deniedParentPdf = await parentPage.request.get(
        `/portal/reports/${stu1!.id}.pdf?student_id=999999`,
      );
      expect(deniedParentPdf.status()).toBe(403);

      // 2. As student STU-001 (STU-P01), attempt to open STU-P02's report PDF and overview via changed IDs.
      const studentContext = await browser.newContext(contextOptions);
      const studentPage = await studentContext.newPage();
      try {
        await signIn(studentPage, "STU-001");
        await expect(studentPage).toHaveURL(/\/portal\/overview/);

        const foreignPdfNav = await studentPage.goto(`/portal/reports/${stu2!.id}.pdf`);
        expect(foreignPdfNav?.status()).toBe(403);
        expect(foreignPdfNav?.headers()["content-type"] ?? "").not.toContain("application/pdf");

        const foreignPdfApi = await studentPage.request.get(`/portal/reports/${stu2!.id}.pdf`);
        expect(foreignPdfApi.status()).toBe(403);

        // Changing ?student_id to STU-P02 must never reveal STU-P02; student stays scoped to STU-P01.
        await studentPage.goto(`/portal/overview?student_id=${stu2!.student_id}`);
        await expect(studentPage.getByText("STU-P01").first()).toBeVisible();
        await expect(studentPage.getByText("STU-P02")).toHaveCount(0);
      } finally {
        await studentContext.close();
      }
    } finally {
      await parentContext.close();
    }
  });
});
