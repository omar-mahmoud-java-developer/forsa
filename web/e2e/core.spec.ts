import { expect, test, type Page } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

const CV = path.resolve(__dirname, "../../tests/fixtures/cv/sample_cv.txt");
const SHOTS = path.resolve(__dirname, "../../docs/screenshots");
const shot = (page: Page, name: string) => page.screenshot({ path: `${SHOTS}/${name}.png`, fullPage: false });

test.describe.serial("new user: onboarding -> jobs -> tailor -> tracker", () => {
  test("onboarding from a CV", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Set up your job radar" })).toBeVisible();
    await shot(page, "01-onboarding");
    await page.getByTestId("cv-input").setInputFiles(CV);
    await expect(page.getByTestId("cv-found")).toContainText("Jane Example");
    await expect(page.locator("#ob-titles")).toHaveValue(/Data Engineer/);
    await shot(page, "02-onboarding-from-cv");
    await page.getByTestId("ob-next").click();
    // offline test: switch every network source off, so only the demo source runs
    for (const sw of await page.getByRole("switch").all()) {
      if ((await sw.getAttribute("aria-checked")) === "true") await sw.click();
    }
    await page.getByTestId("ob-next").click();
    await page.getByTestId("ob-finish").click();
    await expect(page.getByTestId("run-now")).toBeVisible();
    await expect(page.getByTestId("job-count")).toHaveText(/^5 jobs/, { timeout: 20_000 });
  });

  test("job feed filters and detail with score breakdown", async ({ page }) => {
    await page.goto("/#/jobs");
    await expect(page.getByTestId("job-count")).toHaveText(/^5 jobs/);
    await page.getByTestId("job-search").fill("Data Engineer");
    await expect(page.getByTestId("job-count")).toHaveText(/^1 jobs/);
    await page.getByTestId("job-list").getByRole("button").first().click();
    await expect(page.getByTestId("job-panel")).toContainText("Hooli");
    await expect(page.getByTestId("breakdown")).toContainText("Skills");
    await shot(page, "03-job-detail");
  });

  test("tailor a CV and download it", async ({ page }) => {
    await page.goto("/#/jobs/demo-5");
    await page.getByTestId("tailor-btn").click();
    const box = page.getByTestId("tailor-result");
    await expect(box).toContainText("Factuality check passed", { timeout: 30_000 });
    const pdf = box.getByRole("link", { name: "CV (PDF)" });
    const res = await page.request.get((await pdf.getAttribute("href"))!);
    expect(res.status()).toBe(200);
    expect((await res.body()).subarray(0, 5).toString()).toBe("%PDF-");
    await shot(page, "04-tailored-cv");
    await page.getByRole("button", { name: "Save to tracker" }).click();
    await expect(page.getByRole("button", { name: "On your tracker" })).toBeVisible();
  });

  test("tracker: move a card", async ({ page }) => {
    await page.goto("/#/tracker");
    const card = page.getByTestId("kanban-card").first();
    await expect(card).toContainText("Data Engineer");
    await card.getByRole("combobox").selectOption("interview");
    await expect(page.getByRole("region", { name: "Interview" }).getByTestId("kanban-card")).toHaveCount(1);
    await expect(page.getByTestId("stats")).toContainText("100%");
    await shot(page, "05-tracker");
  });

  test("CV versions, sources, settings (safety read-only)", async ({ page }) => {
    await page.goto("/#/cvs");
    await expect(page.getByTestId("cv-table")).toContainText("v1");
    await shot(page, "06-cv-versions");
    await page.goto("/#/sources");
    await expect(page.getByTestId("sources")).toContainText("remotive");
    await shot(page, "07-sources");
    await page.goto("/#/settings");
    await expect(page.getByTestId("cv-summary")).toContainText("Jane Example");
    await expect(page.getByText("dry_run: true")).toBeVisible();
    await shot(page, "08-settings");
  });

  test("hiring post: paste, draft email with CV, sending stays off", async ({ page }) => {
    await page.goto("/#/posts");
    await page.locator("#post-text").fill("We're hiring a Data Engineer to build Python, Airflow and dbt pipelines on Snowflake. 3+ years. Send your CV to talent@example.com");
    await page.locator("#post-author").fill("Ana Example");
    await page.getByTestId("post-add").click();
    const card = page.getByTestId("post-card").first();
    await card.getByTestId("post-draft").click();
    await expect(card.getByTestId("post-email")).toHaveValue(/Jane Example/, { timeout: 30_000 });
    await expect(card.getByTestId("post-send")).toBeDisabled();
    await expect(page.getByRole("note")).toContainText("Sending is off");
    await shot(page, "11-hiring-posts");
    await page.goto("/#/people");
    await expect(page.getByTestId("people")).toContainText("Ana Example");
    await shot(page, "12-people");
  });

  test("tracker: interview prep pack", async ({ page }) => {
    await page.goto("/#/tracker");
    await page.getByRole("button", { name: "Prep pack" }).first().click();
    await expect(page.getByTestId("prep")).toContainText("Questions to ask");
  });

  test("Arabic RTL and dark mode", async ({ page }) => {
    await page.goto("/#/jobs/demo-5");
    await page.getByRole("button", { name: "Language" }).click();
    await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
    await expect(page.getByRole("link", { name: "الوظائف" })).toBeVisible();
    await page.getByRole("button", { name: "المظهر" }).click();
    await expect(page.locator("html")).toHaveClass(/dark/);
    await page.waitForTimeout(600); // let colour transitions finish before the screenshot
    await shot(page, "09-arabic-dark");
  });

  test("mobile layout", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/#/jobs");
    await expect(page.getByTestId("job-list")).toBeVisible();
    await shot(page, "10-mobile");
  });
});
