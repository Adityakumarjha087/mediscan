// Reproducible README screenshots against the running compose stack (synthetic demo data only).
//   docker compose up -d --wait && node scripts/screenshots.mjs [baseUrl]
// Uses the Playwright install from frontend/node_modules; PW_CHANNEL=chrome to use local Chrome.
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const require = createRequire(new URL("../frontend/package.json", import.meta.url));
const { chromium } = require("@playwright/test");

const BASE = process.argv[2] ?? "http://localhost:20500";
const OUT = fileURLToPath(new URL("../docs/screenshots/", import.meta.url));
const DEMO = { email: "demo@mediscan.dev", password: "MediScan-Demo-2026!" };

async function settle(page) {
  await page.waitForLoadState("networkidle");
  await page.waitForFunction(() => !document.querySelector('.animate-spin, .animate-pulse'));
  await page.waitForTimeout(400);
}

async function login(page) {
  await page.goto(`${BASE}/login`);
  await page.getByLabel("Email").fill(DEMO.email);
  await page.getByLabel("Password").fill(DEMO.password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("heading", { name: /hello, demo/i }).waitFor();
  await settle(page);
}

async function openAbnormalReport(page) {
  // Alex's January report has the most out-of-range values.
  await page.goto(`${BASE}/`);
  await page.getByRole("link", { name: /Jan 15, 2026/ }).click();
  await page.getByTestId("result-hemoglobin").waitFor();
  await page.getByText(/\[1\]/).first().waitFor();
  await settle(page);
}

async function shoot(page, name) {
  await page.screenshot({ path: `${OUT}${name}.png` });
  console.log(`saved ${name}.png`);
}

// Reset the demo account to its pristine synthetic data (removes leftovers from e2e/smoke runs).
if (!process.env.SKIP_RESEED) {
  execFileSync("docker", ["exec", "mediscan-backend", "python", "manage.py", "seed_demo", "--languages", "en,hi,es"], {
    stdio: "ignore",
  });
}

const browser = await chromium.launch({ channel: process.env.PW_CHANNEL || undefined });
const desktop = { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1, colorScheme: "light", locale: "en-US" };

{
  const ctx = await browser.newContext(desktop);
  const page = await ctx.newPage();
  await login(page);
  await shoot(page, "dashboard");

  await openAbnormalReport(page);
  await shoot(page, "report-results");

  await page.getByTestId("doctor-questions").scrollIntoViewIfNeeded();
  await page.evaluate(() => window.scrollBy(0, 200));
  await settle(page);
  await shoot(page, "doctor-questions");

  await page.evaluate(() => window.scrollTo(0, 0));
  await page.getByLabel("Explanation language").selectOption("hi");
  await page.getByText(/हीमोग्लोबिन/).first().waitFor();
  await settle(page);
  await shoot(page, "report-hindi");

  await page.goto(`${BASE}/trends`);
  await page.getByTestId("trend-ldl").waitFor();
  await page.waitForSelector(".recharts-line");
  await settle(page);
  await shoot(page, "trends");

  await page.goto(`${BASE}/profiles`);
  await page.getByText("Meera (demo parent)").waitFor();
  await settle(page);
  await shoot(page, "family-profiles");
  await ctx.close();
}

{
  const ctx = await browser.newContext({ ...desktop, colorScheme: "dark" });
  const page = await ctx.newPage();
  await login(page);
  await openAbnormalReport(page);
  await shoot(page, "report-dark");
  await ctx.close();
}

{
  const ctx = await browser.newContext({
    viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, locale: "en-US",
    colorScheme: "light",
  });
  const page = await ctx.newPage();
  await login(page);
  await openAbnormalReport(page);
  await shoot(page, "mobile-report");
  await ctx.close();
}

await browser.close();
