import { expect, test } from "@playwright/test";
import {
  DASHBOARD_URL,
  E2E_PASSWORD,
  apiCreateProject,
  apiRegister,
  loginViaApiIntoContext,
  uniqueEmail,
  watchPageErrors,
} from "./helpers";

test("memory create, search, cross-session persistence and delete", async ({
  page,
  browser,
  request,
}) => {
  const errors = watchPageErrors(page);
  const email = uniqueEmail("memory");
  const api = page.context().request;
  const auth = await apiRegister(api, email, "Memory Tester");
  const project = await apiCreateProject(api, auth.csrf, "Memory Project");
  await page.goto("/memory");
  await expect(page.getByRole("heading", { name: "Memory", level: 1 })).toBeVisible();

  await page.getByRole("button", { name: "Add memory" }).first().click();
  await page
    .getByLabel("What should Orbit remember?")
    .fill("Persisted preference: always include retrieval timestamps in research citations.");
  await page.getByLabel("Scope").selectOption(project.id);
  await page.getByRole("button", { name: "Save memory" }).click();
  await expect(
    page.getByText("Persisted preference: always include retrieval timestamps in research citations."),
  ).toBeVisible();
  await expect(page.getByText("Long-term").first()).toBeVisible();

  // Full-text search finds the memory.
  const search = page.getByLabel("Search memories");
  await search.fill("retrieval timestamps");
  await expect(page.getByText("Persisted preference: always include")).toBeVisible();
  await search.fill("unrelated zephyr term");
  await expect(page.getByText("No memories match your search")).toBeVisible();
  await search.fill("");

  // A new browser context (fresh login) still sees the memory: persistence across sessions.
  await page.context().close();
  const ctx2 = await browser.newContext({ baseURL: DASHBOARD_URL });
  await loginViaApiIntoContext(ctx2, email, E2E_PASSWORD);
  const page2 = await ctx2.newPage();
  await page2.goto("/memory");
  const text =
    "Persisted preference: always include retrieval timestamps in research citations.";
  const card = page2.locator(".orbit-card").filter({ hasText: text }).first();
  await expect(card).toBeVisible();
  await expect(card.getByText("Memory Project")).toBeVisible();

  // Delete the memory with confirmation.
  await card.getByTitle("Delete memory").click();
  const dialog = page2.getByRole("dialog");
  await expect(dialog).toBeVisible();
  await dialog.getByRole("button", { name: "Delete memory" }).click();
  await expect(page2.getByText(text)).toHaveCount(0);
  await ctx2.close();
  expect(errors).toEqual([]);
});

test("project creation, task search and filters work through the UI", async ({
  page,
  request,
}) => {
  const errors = watchPageErrors(page);
  const api = page.context().request;
  const auth = await apiRegister(api, undefined, "Projects Tester");
  await page.goto("/projects");
  await page.getByRole("button", { name: "New project" }).first().click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Name").fill("UI Launch Project");
  await dialog.getByLabel("Description").fill("A project created through the browser");
  await dialog.getByRole("button", { name: "Create project" }).click();
  await expect(page.getByRole("heading", { name: "UI Launch Project" })).toBeVisible();
  await expect(page.getByText("A project created through the browser")).toBeVisible();

  // Fetch project id through shared cookies, then create a task in that project.
  const projectsRes = await api.get("http://127.0.0.1:3010/api/projects");
  const project = (await projectsRes.json()).projects.find(
    (p: any) => p.name === "UI Launch Project",
  );
  const taskRes = await api.post("http://127.0.0.1:3010/api/tasks", {
    headers: { "X-CSRF-Token": auth.csrf },
    data: {
      objective: "Prepare a project status brief for UI Launch Project and deliver a Markdown report",
      project_id: project.id,
    },
  });
  expect(taskRes.status()).toBe(201);
  const task = await taskRes.json();

  await page.goto("/projects");
  await expect(page.getByText("1 task").first()).toBeVisible();
  await page.getByRole("link", { name: "View project tasks" }).click();
  await expect(page).toHaveURL(/\/tasks\?project=/);
  await expect(page.getByText("UI Launch Project").first()).toBeVisible();
  await expect(page.getByText(/project status brief/i).first()).toBeVisible();

  // Search no-match shows empty state; clear filters restores.
  await page.getByLabel("Search tasks").fill("zzz-no-such-objective-zzz");
  await expect(page.getByText("No tasks match these filters")).toBeVisible();
  await page.getByRole("button", { name: "Clear filters" }).click();
  await expect(page.getByText(task.id).first()).toBeVisible();

  // Status filter works (Completed → task visible; Failed → empty).
  await page.getByRole("button", { name: "Failed", exact: true }).click();
  await expect(page.getByText("No tasks match these filters")).toBeVisible();
  await page.getByRole("button", { name: "All", exact: true }).click();
  await expect(page.getByText(task.id).first()).toBeVisible();
  expect(errors).toEqual([]);
});
