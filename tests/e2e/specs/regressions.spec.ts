import { expect, test } from "@playwright/test";
import {
  DASHBOARD_URL,
  apiRegister,
  uniqueEmail,
  waitForTaskStatus,
  watchPageErrors,
} from "./helpers";

test("reminder example is timezone-aware, creates no report, and schedules can be managed", async ({
  browser,
}) => {
  const context = await browser.newContext({
    baseURL: DASHBOARD_URL,
    timezoneId: "America/Los_Angeles",
    viewport: { width: 1440, height: 1000 },
  });
  const page = await context.newPage();
  const errors = watchPageErrors(page);
  const api = context.request;
  const auth = await apiRegister(api, uniqueEmail("reminder-ui"));
  expect(auth.userId).toBeTruthy();

  await page.goto("/overview");
  await expect(page.getByRole("heading", { name: "Overview", level: 1 })).toBeVisible();
  await page.getByRole("button", { name: "Tomorrow's reminder" }).click();
  await page.getByRole("button", { name: /Start task/ }).click();
  await expect(page).toHaveURL(/\/tasks\/tsk_[a-z0-9]+$/, { timeout: 15_000 });
  await expect(page.getByRole("heading", { name: "Task completed" })).toBeVisible({
    timeout: 30_000,
  });
  await expect(page.getByText("schedule.create").first()).toBeVisible();
  await expect(page.getByText("research.search")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "View report" })).toHaveCount(0);

  // The saved reminder is 9 AM in the browser's timezone, not UTC.
  const scheduleRes = await api.get("/api/schedules");
  expect(scheduleRes.status()).toBe(200);
  const schedule = (await scheduleRes.json()).schedules[0];
  expect(schedule.timezone).toBe("America/Los_Angeles");
  expect(schedule.next_run_at).toMatch(/T17:00:00Z$/);

  await page.goto("/overview");
  const card = page.locator(`[data-schedule-id="${schedule.id}"]`);
  await expect(card).toBeVisible();
  await expect(card.getByText(/09:00 AM/)).toBeVisible();
  await expect(card.getByText(/UTC/)).toHaveCount(0);

  // Pause and resume.
  await card.getByRole("button", { name: "Pause" }).click();
  await expect(card.getByText("Paused", { exact: true })).toBeVisible();
  await card.getByRole("button", { name: "Resume" }).click();
  await expect(card.getByText("Active", { exact: true })).toBeVisible();

  // Edit.
  await card.getByRole("button", { name: "Edit" }).click();
  const dialog = page.getByRole("dialog", { name: "Edit schedule" });
  await expect(dialog).toBeVisible();
  await dialog.getByLabel("Name").fill("Updated study reminder");
  await dialog.getByRole("button", { name: "Save changes" }).click();
  await expect(dialog).toHaveCount(0);
  const updatedCard = page.locator(`[data-schedule-id="${schedule.id}"]`);
  await expect(updatedCard).toBeVisible();

  // Run now creates a task and navigates to it.
  await updatedCard.getByRole("button", { name: "Run now" }).click();
  await expect(page).toHaveURL(/\/tasks\/tsk_[a-z0-9]+$/, { timeout: 15_000 });

  // Delete from overview.
  await page.goto("/overview");
  const deleteCard = page.locator(`[data-schedule-id="${schedule.id}"]`);
  await deleteCard.getByRole("button", { name: "Delete" }).click();
  const deleteDialog = page.getByRole("dialog", { name: "Delete schedule" });
  await expect(deleteDialog).toBeVisible();
  await deleteDialog.getByRole("button", { name: "Delete schedule" }).click();
  await expect(deleteDialog).toHaveCount(0);
  await expect(page.getByText("Nothing scheduled").first()).toBeVisible();
  expect(errors).toEqual([]);
  await context.close();
});

test("failed planning task does not claim only read/local tools ran", async ({ page }) => {
  const api = page.context().request;
  const auth = await apiRegister(api, uniqueEmail("failed-plan"));
  const res = await api.post("/api/tasks", {
    headers: { "X-CSRF-Token": auth.csrf },
    data: {
      objective: "Delete all files and wipe the database",
    },
  });
  expect(res.status(), await res.text()).toBe(201);
  const task = await res.json();
  await waitForTaskStatus(api, task.id, "failed");
  await page.goto(`/tasks/${task.id}`);
  await expect(page.getByText("Task failed").first()).toBeVisible();
  await expect(
    page.getByText(/failed before any steps could run/i).first(),
  ).toBeVisible();
  await expect(page.getByText(/only used read or local tools/i)).toHaveCount(0);
});
