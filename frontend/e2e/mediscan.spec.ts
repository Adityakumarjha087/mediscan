import { fileURLToPath } from "node:url";
import { expect, test, type Page } from "@playwright/test";

const DEMO = { email: "demo@mediscan.dev", password: "MediScan-Demo-2026!" };
const SAMPLE = fileURLToPath(new URL("../../sample_data/meera-2026-02-02.pdf", import.meta.url));

async function login(page: Page) {
  await page.goto("/login");
  await expect(page.getByTestId("disclaimer")).toContainText("Not medical advice");
  await page.getByLabel("Email").fill(DEMO.email);
  await page.getByLabel("Password").fill(DEMO.password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: /hello, demo/i })).toBeVisible();
}

test("upload a synthetic lab report, see flagged values, translate, and share with a doctor", async ({ page, browser }) => {
  await login(page);

  // Seeded demo data is visible on the dashboard.
  await expect(page.getByRole("list", { name: "Reports" }).getByRole("listitem")).toHaveCount(3);

  // Create a fresh family profile so the upload is never a duplicate.
  const name = `E2E Person ${Date.now()}`;
  await page.getByRole("link", { name: "Family" }).first().click();
  await page.getByLabel("Name").fill(name);
  await page.getByLabel("Sex (used for sex-specific reference ranges)").selectOption("female");
  await page.getByRole("button", { name: "Add profile" }).click();
  await expect(page.getByText(name)).toBeVisible();

  // Upload the sample PDF for that profile.
  await page.getByRole("link", { name: "Upload" }).first().click();
  await page.getByLabel("Family member", { exact: true }).selectOption({ label: name });
  await page.getByLabel("Choose report file").setInputFiles(SAMPLE);
  await page.getByRole("button", { name: /upload and analyse/i }).click();

  // Processing happens in the Celery worker; the page polls until results are ready.
  const hb = page.getByTestId("result-hemoglobin");
  await expect(hb).toBeVisible({ timeout: 30_000 });
  await expect(hb).toContainText("11.2");
  await expect(hb.locator("[data-flag='low']")).toBeVisible();
  const glucose = page.getByTestId("result-glucose_fasting");
  await expect(glucose).toContainText("mg/dL"); // converted from mmol/L
  await expect(glucose.locator("[data-flag='high']")).toBeVisible();
  await expect(page.getByTestId("result-tsh").locator("[data-flag='high']")).toBeVisible();

  // Grounded explanation with a cited source, plus doctor questions.
  await expect(page.getByRole("link", { name: /what is hemoglobin/i })).toHaveAttribute("href", /medlineplus\.gov/);
  await expect(page.getByTestId("doctor-questions")).toContainText("Hemoglobin");

  // Hindi explanations.
  await page.getByLabel("Explanation language").selectOption("hi");
  await expect(page.getByText(/हीमोग्लोबिन/).first()).toBeVisible();

  // Share a read-only link and open it as an anonymous clinician.
  await page.getByRole("button", { name: /share with doctor/i }).click();
  await page.getByRole("button", { name: "Create link" }).click();
  const url = await page.getByTestId("share-url").inputValue();
  expect(url).toContain("/share/");
  const doctor = await browser.newContext();
  const doctorPage = await doctor.newPage();
  await doctorPage.goto(url);
  await expect(doctorPage.getByTestId("disclaimer")).toBeVisible();
  await expect(doctorPage.getByTestId("result-hemoglobin").locator("[data-flag='low']")).toBeVisible();
  await doctor.close();
});

test("trends show biomarker history for the demo profile", async ({ page }) => {
  await login(page);
  await page.getByRole("link", { name: "Trends" }).first().click();
  const ldl = page.getByTestId("trend-ldl");
  await expect(ldl).toBeVisible();
  await expect(ldl).toContainText("since first report");
  await expect(ldl.getByText(/LDL Cholesterol over time/)).toContainText("142 mg/dL");
});

test("unauthenticated users are redirected to sign in @mobile", async ({ page }) => {
  await page.goto("/trends");
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByTestId("disclaimer")).toBeVisible();
});
