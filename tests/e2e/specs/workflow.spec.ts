import { expect, test } from "@playwright/test";
import {
  apiCreateMemory,
  apiCreateProject,
  apiRegister,
  watchPageErrors,
} from "./helpers";

test("complete objective: real research, timeline, deliverable and schedule", async ({
  page,
  request,
}) => {
  const errors = watchPageErrors(page);
  const api = page.context().request;
  const auth = await apiRegister(api, undefined, "Research User");
  const project = await apiCreateProject(
    api,
    auth.csrf,
    "Robotics Market Watch",
    "Track robotics companies, products and public pricing",
  );
  await apiCreateMemory(
    api,
    auth.csrf,
    "Prefer sourced reports with clear pricing caveats and retrieval timestamps.",
    project.id,
  );

  await page.goto("/overview");
  await expect(page.getByRole("heading", { name: "Overview", level: 1 })).toBeVisible();

  // Use the composer like a user, with project context selected.
  await page.getByLabel("Project context").selectOption({ label: "Robotics Market Watch" });
  const composer = page.locator("#composer textarea");
  await composer.fill(
    "Research five robotics companies, compare their products and publicly available pricing, and create a sourced research report. Schedule a reminder for tomorrow.",
  );
  await expect(composer).toHaveValue(/Research five robotics companies/);

  await page.getByRole("button", { name: /Start task/ }).click();
  await expect(page).toHaveURL(/\/tasks\/tsk_[a-z0-9]+$/, { timeout: 15_000 });

  // Live execution timeline fills with real persisted events.
  await expect(page.getByRole("heading", { name: "Execution timeline" })).toBeVisible();
  await expect(page.getByText("Task created").first()).toBeVisible();
  await expect(page.getByText("Task completed").first()).toBeVisible({ timeout: 60_000 });

  // Completed summary and deliverables.
  await expect(page.getByRole("heading", { name: "Task completed" })).toBeVisible();
  await expect(page.getByText(/created deliverable "Robotics Company Comparison"/i)).toBeVisible();
  await expect(page.getByText("Plan", { exact: true })).toBeVisible();
  await expect(page.getByText("research.search").first()).toBeVisible();
  await expect(page.getByText("research.fetch").first()).toBeVisible();
  await expect(page.getByText("artifact.generate_report").first()).toBeVisible();
  await expect(page.getByText("schedule.create").first()).toBeVisible();
  
  // Real tool activity appears in the persisted timeline.
  await expect(page.getByText("Tool completed").first()).toBeVisible();
  await expect(page.getByText("Sprites gateway")).toHaveCount(0);

  // Open the generated report in the built-in viewer.
  await page.getByRole("button", { name: "View report" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  await expect(dialog.locator("h1")).toContainText("Robotics Company Comparison");
  await expect(dialog.getByRole("heading", { name: "Executive Summary" })).toBeVisible();
  await expect(dialog.getByRole("heading", { name: "Comparison", exact: true })).toBeVisible();
  await expect(dialog.getByText(/Public Pricing/i).first()).toBeVisible();
  await expect(dialog.getByRole("heading", { name: "Sources", exact: true })).toBeVisible();
  await expect(dialog.getByText(/retrieved 2026|retrieved 2027/i).first()).toBeVisible();
  await expect(dialog.getByText("Download Markdown")).toBeVisible();
  await dialog.getByRole("button", { name: "Close dialog" }).click();
  await expect(dialog).toHaveCount(0);

  // Scheduled follow-up created by the task appears in the detail sidebar.
  await expect(page.getByText("Scheduled work", { exact: true })).toBeVisible();
  await expect(page.getByText("Follow-up reminder").first()).toBeVisible();
  await expect(page.getByText(/SQLite-backed scheduler/i).first()).toBeVisible();

  // Deliverables page shows the persisted artifact.
  await page.getByRole("link", { name: "Deliverables", exact: true }).first().click();
  await expect(page).toHaveURL(/\/artifacts$/);
  await expect(page.getByRole("heading", { name: "Robotics Company Comparison" })).toBeVisible();
  await expect(page.getByText(/\.md/).first()).toBeVisible();

  // Memory page contains the new episodic summary of the completed task.
  await page.getByRole("link", { name: "Memory", exact: true }).first().click();
  await expect(page).toHaveURL(/\/memory$/);
  await expect(page.getByText(/Research five robotics companies/i).first()).toBeVisible();
  await expect(page.getByText("Episodic").first()).toBeVisible();

  // Tasks list reflects completion.
  await page.getByRole("link", { name: "Tasks", exact: true }).first().click();
  await expect(page).toHaveURL(/\/tasks$/);
  await expect(page.getByText("Research five robotics companies").first()).toBeVisible();
  await expect(page.getByText("Completed").first()).toBeVisible();
  expect(errors).toEqual([]);
});
