/**
 * Record the Orbit demo video and capture documentation screenshots against a
 * running local Orbit instance (see scripts/dev.sh + scripts/seed_demo.py).
 *
 *   cd tests/e2e && node make-demo-media.mjs
 *
 * Requires Playwright browsers (or ORBIT_CHROMIUM_PATH).
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "../..");
const DASH = process.env.ORBIT_DASHBOARD_URL || "http://127.0.0.1:3010";
const SHOTS = path.join(ROOT, "docs", "screenshots");
const RAW = path.join(ROOT, "docs", "demo", "raw");
fs.mkdirSync(SHOTS, { recursive: true });
fs.mkdirSync(RAW, { recursive: true });

const candidates = [
  process.env.ORBIT_CHROMIUM_PATH,
  "/root/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome",
  "/root/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome",
  "/root/.cache/ms-playwright/chromium-1140/chrome-linux/chrome",
  "/usr/bin/chromium",
  "/usr/bin/chromium-browser",
  "/usr/bin/google-chrome",
];
const executablePath = candidates.find((p) => p && fs.existsSync(p));

const EMAIL = process.env.ORBIT_DEMO_EMAIL || "demo@orbit.local";
const PASSWORD = process.env.ORBIT_DEMO_PASSWORD || "orbit-demo-2026";
const OBJECTIVE =
  "Research five robotics companies, compare their products and publicly available pricing, create a sourced research report, save the report to my connected workspace, and schedule a reminder for tomorrow.";

async function uiLogin(page) {
  await page.goto(`${DASH}/login`, { waitUntil: "domcontentloaded" });
  await page.getByLabel("Email").fill(EMAIL);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: /Sign in/ }).click();
  await page.waitForURL("**/overview", { timeout: 20000 });
}

const browser = await chromium.launch({ headless: true, ...(executablePath ? { executablePath } : {}) });

// ---------------------------------------------------------------- video clip 1
const ctx1 = await browser.newContext({
  viewport: { width: 1440, height: 900 },
  recordVideo: { dir: RAW, size: { width: 1440, height: 900 } },
});
const page1 = await ctx1.newPage();
await page1.goto(`${DASH}/`, { waitUntil: "domcontentloaded" });
await page1.waitForTimeout(3200);
await page1.getByRole("link", { name: "Sign in", exact: true }).first().click();
await page1.waitForURL("**/login", { timeout: 10000 });
await page1.waitForTimeout(900);
await page1.getByLabel("Email").fill(EMAIL);
await page1.getByLabel("Password").fill(PASSWORD);
await page1.getByRole("button", { name: /Sign in/ }).click();
await page1.waitForURL("**/overview", { timeout: 30000 });
await page1.waitForTimeout(1800);
await page1.getByLabel("Project context").selectOption({ label: "Robotics Market Watch" });
await page1.locator("#composer textarea").fill(OBJECTIVE);
await page1.waitForTimeout(900);
await page1.getByRole("button", { name: /Start task/ }).click();
await page1.waitForURL(/\/tasks\/tsk_/, { timeout: 15000 });
const taskId = page1.url().split("/").pop();
await page1.getByRole("heading", { name: "Task completed" }).waitFor({ timeout: 45000 });
await page1.waitForTimeout(1400);
await page1.getByRole("heading", { name: "Execution timeline" }).scrollIntoViewIfNeeded();
await page1.waitForTimeout(700);
await page1.mouse.wheel(0, 620);
await page1.waitForTimeout(1200);
await page1.getByRole("button", { name: "View report" }).scrollIntoViewIfNeeded();
await page1.waitForTimeout(500);
await page1.getByRole("button", { name: "View report" }).click();
const dialog = page1.getByRole("dialog");
await dialog.waitFor({ timeout: 10000 });
await page1.waitForTimeout(2800);
await dialog.getByRole("button", { name: "Close dialog" }).click();
await page1.waitForTimeout(500);
await page1.getByRole("link", { name: "Deliverables", exact: true }).first().click();
await page1.waitForTimeout(1500);
await page1.getByRole("link", { name: "Memory", exact: true }).first().click();
await page1.waitForTimeout(2000);
await page1.getByRole("link", { name: "Integrations", exact: true }).first().click();
await page1.waitForTimeout(2600);
await page1.getByRole("link", { name: "Overview", exact: true }).first().click();
await page1.waitForTimeout(2200);
const video1Path = await page1.video().path();
await ctx1.close();
fs.copyFileSync(video1Path, path.join(RAW, "clip1.webm"));

// ---------------------------------------------------------------- screenshots
const ctxShots = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
const page = await ctxShots.newPage();
await page.goto(`${DASH}/`, { waitUntil: "domcontentloaded" });
await page.waitForTimeout(3200);
await page.screenshot({ path: path.join(SHOTS, "landing.png"), fullPage: true });
await page.screenshot({ path: path.join(SHOTS, "landing-hero.png"), fullPage: false });
await page.goto(`${DASH}/login`, { waitUntil: "domcontentloaded" });
await page.waitForTimeout(900);
await page.screenshot({ path: path.join(SHOTS, "login.png"), fullPage: true });
await uiLogin(page);
await page.waitForTimeout(1800);
await page.screenshot({ path: path.join(SHOTS, "overview.png"), fullPage: true });
await page.goto(`${DASH}/tasks`, { waitUntil: "domcontentloaded" });
await page.waitForTimeout(1400);
await page.screenshot({ path: path.join(SHOTS, "tasks.png"), fullPage: true });
await page.goto(`${DASH}/tasks/${taskId}`, { waitUntil: "domcontentloaded" });
await page.getByRole("heading", { name: "Task completed" }).waitFor({ timeout: 15000 });
await page.waitForTimeout(1400);
await page.screenshot({ path: path.join(SHOTS, "task-detail.png"), fullPage: true });
await page.getByRole("button", { name: "View report" }).scrollIntoViewIfNeeded();
await page.getByRole("button", { name: "View report" }).click();
await page.getByRole("dialog").waitFor();
await page.waitForTimeout(900);
await page.screenshot({ path: path.join(SHOTS, "report-preview.png"), fullPage: false });
await page.getByRole("dialog").getByRole("button", { name: "Close dialog" }).click();
await page.goto(`${DASH}/memory`, { waitUntil: "domcontentloaded" });
await page.waitForTimeout(1400);
await page.screenshot({ path: path.join(SHOTS, "memory.png"), fullPage: true });
await page.goto(`${DASH}/artifacts`, { waitUntil: "domcontentloaded" });
await page.waitForTimeout(1200);
await page.screenshot({ path: path.join(SHOTS, "deliverables.png"), fullPage: true });
await page.goto(`${DASH}/projects`, { waitUntil: "domcontentloaded" });
await page.waitForTimeout(1200);
await page.screenshot({ path: path.join(SHOTS, "projects.png"), fullPage: true });
await page.goto(`${DASH}/integrations`, { waitUntil: "domcontentloaded" });
await page.waitForTimeout(1400);
await page.screenshot({ path: path.join(SHOTS, "integrations.png"), fullPage: true });
await page.goto(`${DASH}/settings`, { waitUntil: "domcontentloaded" });
await page.waitForTimeout(1600);
await page.screenshot({ path: path.join(SHOTS, "settings.png"), fullPage: true });
await ctxShots.close();

// ---------------------------------------------------------------- mobile shots
const ctxMobile = await browser.newContext({
  viewport: { width: 390, height: 844 },
  deviceScaleFactor: 2,
  isMobile: true,
});
const mpage = await ctxMobile.newPage();
await uiLogin(mpage);
await mpage.waitForTimeout(1500);
await mpage.screenshot({ path: path.join(SHOTS, "mobile-overview.png"), fullPage: true });
await mpage.goto(`${DASH}/tasks/${taskId}`, { waitUntil: "domcontentloaded" });
await mpage.getByRole("heading", { name: "Task completed" }).waitFor({ timeout: 15000 });
await mpage.waitForTimeout(1200);
await mpage.screenshot({ path: path.join(SHOTS, "mobile-task.png"), fullPage: false });
await ctxMobile.close();

// ---------------------------------------------------------------- video clip 2 (reopen)
const ctx2 = await browser.newContext({
  viewport: { width: 1440, height: 900 },
  recordVideo: { dir: RAW, size: { width: 1440, height: 900 } },
});
const page2 = await ctx2.newPage();
await page2.goto(`${DASH}/`, { waitUntil: "domcontentloaded" });
await page2.waitForTimeout(2200);
await page2.getByRole("link", { name: "Sign in", exact: true }).first().click();
await page2.waitForURL("**/login", { timeout: 10000 });
await page2.getByLabel("Email").fill(EMAIL);
await page2.getByLabel("Password").fill(PASSWORD);
await page2.getByRole("button", { name: /Sign in/ }).click();
await page2.waitForURL("**/overview", { timeout: 30000 });
await page2.waitForTimeout(1200);
await page2.waitForTimeout(900);
await page2.getByRole("link", { name: "Tasks", exact: true }).first().click();
await page2.waitForTimeout(1700);
await page2.goto(`${DASH}/tasks/${taskId}`, { waitUntil: "domcontentloaded" });
await page2.getByRole("heading", { name: "Task completed" }).waitFor({ timeout: 15000 });
await page2.waitForTimeout(1500);
await page2.getByRole("button", { name: "View report" }).scrollIntoViewIfNeeded();
await page2.waitForTimeout(700);
await page2.getByRole("button", { name: "View report" }).click();
await page2.getByRole("dialog").waitFor();
await page2.waitForTimeout(2200);
await page2.getByRole("dialog").getByRole("button", { name: "Close dialog" }).click();
await page2.waitForTimeout(600);
const video2Path = await page2.video().path();
await ctx2.close();
fs.copyFileSync(video2Path, path.join(RAW, "clip2.webm"));

await browser.close();
console.log("Screenshots written to docs/screenshots; raw clips in docs/demo/raw");
console.log("Recorded task:", taskId);
