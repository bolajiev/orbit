/**
 * Record the live-Sprite demo video with on-screen captions.
 *
 *   cd tests/e2e && node make-sprite-demo.mjs
 *
 * Defaults to the public Orbit Sprite and its seeded demo account. Override
 * ORBIT_BASE_URL / ORBIT_DEMO_EMAIL / ORBIT_DEMO_PASSWORD if needed. The raw
 * WebM is left in docs/demo/raw/sprite-demo.webm for ffmpeg conversion.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "../..");
const BASE = (process.env.ORBIT_BASE_URL || "https://orbit-agent-cafba.sprites.app").replace(/\/$/, "");
const EMAIL = process.env.ORBIT_DEMO_EMAIL || "demo@orbit.local";
const PASSWORD = process.env.ORBIT_DEMO_PASSWORD || "orbit-demo-2026";
const RAW_DIR = path.join(ROOT, "docs", "demo", "raw");
fs.mkdirSync(RAW_DIR, { recursive: true });

const candidates = [
  process.env.ORBIT_CHROMIUM_PATH,
  "/root/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome",
  "/root/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome",
  "/usr/bin/chromium",
  "/usr/bin/chromium-browser",
  "/usr/bin/google-chrome",
];
const executablePath = candidates.find((p) => p && fs.existsSync(p));

async function caption(page, kicker, text) {
  await page.evaluate(
    ({ kicker, text }) => {
      let el = document.getElementById("orbit-demo-caption");
      if (!el) {
        el = document.createElement("div");
        el.id = "orbit-demo-caption";
        document.body.appendChild(el);
      }
      el.innerHTML = "";
      const tag = document.createElement("div");
      tag.textContent = kicker;
      tag.style.cssText =
        "font:700 11px/1.2 'JetBrains Mono','DejaVu Sans Mono',monospace;letter-spacing:.14em;color:#ff5c28;margin-bottom:7px;";
      const body = document.createElement("div");
      body.textContent = text;
      body.style.cssText =
        "font:600 20px/1.28 'Archivo','DejaVu Sans',sans-serif;color:#efeee8;letter-spacing:-.01em;";
      el.appendChild(tag);
      el.appendChild(body);
      el.style.cssText =
        "position:fixed;left:24px;bottom:24px;z-index:2147483647;max-width:760px;box-sizing:border-box;" +
        "padding:16px 20px 17px;background:rgba(15,15,14,.95);border-left:5px solid #ff5c28;" +
        "box-shadow:0 14px 36px rgba(0,0,0,.5);pointer-events:none;animation:orbitCapIn .25s ease-out;";
      if (!document.getElementById("orbit-demo-caption-style")) {
        const style = document.createElement("style");
        style.id = "orbit-demo-caption-style";
        style.textContent =
          "@keyframes orbitCapIn{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}";
        document.head.appendChild(style);
      }
    },
    { kicker, text },
  );
}

const browser = await chromium.launch({ headless: true, ...(executablePath ? { executablePath } : {}) });
const context = await browser.newContext({
  viewport: { width: 1440, height: 900 },
  recordVideo: { dir: RAW_DIR, size: { width: 1440, height: 900 } },
});
const page = await context.newPage();
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
page.on("console", (m) => {
  if (m.type() === "error" && !m.text().includes("401") && !m.text().includes("403")) errors.push(m.text());
});

// Scene 1 — landing page
await page.goto(`${BASE}/`, { waitUntil: "domcontentloaded", timeout: 45000 });
await page.waitForTimeout(900);
await caption(
  page,
  "HACK-MAS 2026 / LIVE ON FLY.IO SPRITES",
  "Orbit — a personal operating agent that plans, executes and remembers, even after you close the tab.",
);
await page.waitForTimeout(4300);

// Sign in on the live Sprite
await page.getByRole("link", { name: "Sign in", exact: true }).first().click();
await page.waitForURL("**/login", { timeout: 15000 });
await page.waitForTimeout(700);
await caption(
  page,
  "01 / LIVE SPRITE WORKSPACE",
  "Demo account on the public Sprite. SQLite state and deliverables live on its durable disk.",
);
await page.getByLabel("Email").fill(EMAIL);
await page.getByLabel("Password").fill(PASSWORD);
await page.waitForTimeout(1200);
await page.getByRole("button", { name: /Sign in/ }).click();
await page.waitForURL("**/overview", { timeout: 30000 });
await page.waitForTimeout(1800);

// Scene 2 — overview
await caption(
  page,
  "02 / PERSISTENT RUNTIME",
  "Tasks, projects, memory, deliverables and schedules survive browser closure and cold restarts.",
);
await page.waitForTimeout(3600);

// Locate a real connector task from the live API (read-only GET, session cookie).
const connectorTaskId = await page.evaluate(async () => {
  const data = await (await fetch("/api/tasks?limit=100")).json();
  const match = (data.tasks || []).find((t) => /fly-machines/i.test(t.objective || ""));
  return match ? match.id : null;
});
if (!connectorTaskId) throw new Error("No live connector task found for the demo account");

// Scene 3 — real Sprites Connector
await page.getByRole("link", { name: "Integrations", exact: true }).first().click();
await page.waitForURL("**/integrations", { timeout: 20000 });
await page.waitForLoadState("networkidle").catch(() => {});
await page.waitForTimeout(1200);
await caption(
  page,
  "03 / REAL SPRITES CONNECTOR",
  "Discovery inside the Sprite reports one connected connector: fly-machines through the Sprites gateway.",
);
await page.waitForTimeout(2600);
const flyCard = page.locator(".orbit-card").filter({ hasText: "fly-machines" }).first();
await flyCard.scrollIntoViewIfNeeded();
await page.waitForTimeout(1000);
await caption(
  page,
  "03 / LEAST-PRIVILEGE ACCESS",
  "fly-machines targets the Fly.io Machines API; policy allows only GET /apps/orbit-personal-agent/machines.",
);
await page.waitForTimeout(2100);
const testResponse = page.waitForResponse(
  (r) => r.url().includes("/api/integrations/fly-machines/test") && r.request().method() === "POST",
  { timeout: 20000 },
);
await flyCard.getByRole("button", { name: "Test connection" }).click();
const tr = await testResponse;
console.log("Connector test HTTP", tr.status());
if (tr.status() !== 200) throw new Error(`Connector test failed: ${tr.status()} ${await tr.text()}`);
await page.waitForTimeout(1400);
await caption(
  page,
  "04 / AUTHENTICATED GATEWAY REQUEST",
  "No provider key in Orbit. The Sprite gateway injects the stored token — upstream HTTP 200, 1 machine returned.",
);
await page.waitForTimeout(3300);

// Scene 5 — connector.read task
await page.goto(`${BASE}/tasks/${connectorTaskId}`, { waitUntil: "domcontentloaded", timeout: 45000 });
await page.getByRole("heading", { name: "Task completed" }).waitFor({ timeout: 20000 });
await page.waitForTimeout(1500);
await caption(
  page,
  "05 / CONNECTOR.READ TOOL",
  "A real Orbit task ran memory.search → project.get → connector.read through the Sprites gateway.",
);
await page.waitForTimeout(2300);
await page.getByText("fly-machines gateway", { exact: false }).first().scrollIntoViewIfNeeded();
await page.mouse.wheel(0, -220);
await page.waitForTimeout(900);
await caption(
  page,
  "05 / VERIFIED IN TASK EVENTS",
  "Tool completion recorded: fly-machines gateway · HTTP 200 · safe machine fields only, no credentials or raw secrets.",
);
await page.waitForTimeout(3600);

// Scene 6 — submit a live research objective
await page.goto(`${BASE}/overview`, { waitUntil: "domcontentloaded", timeout: 45000 });
await page.waitForTimeout(1200);
await caption(
  page,
  "06 / GIVE ORBIT A GOAL",
  "Submit a research objective: compare three robotics companies and create a sourced Markdown report.",
);
await page.waitForTimeout(1700);
await page.getByLabel("Project context").selectOption({ label: "Robotics Market Watch" });
await page
  .locator("#composer textarea")
  .fill(
    "Research three robotics companies, compare their products and publicly available pricing, create a sourced research report, and save it as a Markdown deliverable for Robotics Market Watch.",
  );
await page.waitForTimeout(1000);
await page.getByRole("button", { name: /Start task/ }).click();
await page.waitForURL(/\/tasks\/tsk_/, { timeout: 15000 });
const liveTaskId = page.url().split("/").pop();
await caption(
  page,
  "06 / LIVE EXECUTION",
  "Orbit plans, retrieves memory, fetches real research sources and writes the report server-side on the Sprite.",
);
await page.getByRole("heading", { name: "Task completed" }).waitFor({ timeout: 60000 });
await page.waitForTimeout(1600);
await page.getByRole("heading", { name: "Execution timeline" }).scrollIntoViewIfNeeded();
await page.waitForTimeout(1400);
await page.mouse.wheel(0, 430);
await page.waitForTimeout(1900);
await caption(
  page,
  "06 / REAL RESEARCH STEPS",
  "Five bounded steps completed, including live research fetches and a generated report — no staged progress.",
);
await page.waitForTimeout(2600);

// Scene 7 — sourced report viewer
await page.getByRole("button", { name: "View report" }).scrollIntoViewIfNeeded();
await page.waitForTimeout(600);
await caption(
  page,
  "07 / SOURCED DELIVERABLE",
  "Markdown report with inline citations and explicit caveats where public pricing was not verified.",
);
await page.getByRole("button", { name: "View report" }).click();
const dialog = page.getByRole("dialog");
await dialog.waitFor({ timeout: 10000 });
await page.waitForTimeout(4300);
await dialog.getByRole("button", { name: "Close dialog" }).click();
await page.waitForTimeout(500);

// Scene 8 — durable deliverables
await page.getByRole("link", { name: "Deliverables", exact: true }).first().click();
await page.waitForURL("**/artifacts", { timeout: 15000 });
await page.waitForTimeout(1400);
await caption(
  page,
  "08 / DURABLE DELIVERABLES",
  "The generated report is saved to the Sprite disk and indexed in SQLite for authenticated download.",
);
await page.waitForTimeout(3000);

// Scene 9 — real Sprite Automation schedule
await page.goto(`${BASE}/overview`, { waitUntil: "domcontentloaded", timeout: 45000 });
await page.waitForTimeout(1200);
await caption(
  page,
  "09 / SPRITE AUTOMATIONS",
  "Schedules are stored in SQLite and registered as real Fly.io Sprite Automations.",
);
await page.getByText("Daily robotics briefing", { exact: false }).first().scrollIntoViewIfNeeded();
await page.mouse.wheel(0, 170);
await page.waitForTimeout(3200);
await caption(
  page,
  "09 / BACKGROUND WORK",
  "Daily robotics briefing — cron 0 9 * * * UTC, registered through the Sprites Automations API.",
);
await page.waitForTimeout(3000);

// Closing
await page.evaluate(() => window.scrollTo(0, 0));
await page.waitForTimeout(700);
await caption(
  page,
  "ORBIT / CLOSE IT. IT KEEPS RUNNING.",
  "Live app and proof: orbit-agent-cafba.sprites.app · github.com/bolajiev/orbit",
);
await page.waitForTimeout(3000);

const video = page.video();
await context.close();
const rawPath = await video.path();
const target = path.join(RAW_DIR, "sprite-demo.webm");
fs.copyFileSync(rawPath, target);
await browser.close();
console.log("Recorded live-Sprite task:", liveTaskId);
console.log("Raw video:", target);
console.log("Errors:", JSON.stringify(errors));
