import { expect, test } from "@playwright/test";
import {
  DASHBOARD_URL,
  E2E_PASSWORD,
  apiCreateProject,
  apiRegister,
  uniqueEmail,
} from "./helpers";

test("browser closure does not stop the task; reopening shows persisted state", async ({
  browser,
}) => {
  const email = uniqueEmail("closure");
  const ctx1 = await browser.newContext({ baseURL: DASHBOARD_URL });
  const reg = await ctx1.request.post(`${DASHBOARD_URL}/api/auth/register`, {
    data: { email, password: E2E_PASSWORD, display_name: "Closure Tester" },
  });
  expect(reg.status()).toBe(201);
  const csrf = (await reg.json()).csrf_token;
  const projRes = await ctx1.request.post(`${DASHBOARD_URL}/api/projects`, {
    headers: { "X-CSRF-Token": csrf },
    data: { name: "Closure Project", description: "Task must survive browser closure" },
  });
  expect(projRes.status()).toBe(201);
  const project = await projRes.json();

  const taskRes = await ctx1.request.post(`${DASHBOARD_URL}/api/tasks`, {
    headers: { "X-CSRF-Token": csrf },
    data: {
      objective:
        "Prepare a project status brief for Closure Project and deliver a Markdown report",
      project_id: project.project.id,
    },
  });
  expect(taskRes.status()).toBe(201);
  const task = await taskRes.json();

  // Close the entire browser context immediately after submitting, without waiting.
  await ctx1.close();
  await new Promise((resolve) => setTimeout(resolve, 3500));

  // A brand new browser context logs in and sees persisted progress.
  const ctx2 = await browser.newContext({ baseURL: DASHBOARD_URL });
  const login = await ctx2.request.post(`${DASHBOARD_URL}/api/auth/login`, {
    data: { email, password: E2E_PASSWORD },
  });
  expect(login.status()).toBe(200);
  const page2 = await ctx2.newPage();
  await page2.goto(`/tasks/${task.id}`);
  await expect(page2.getByRole("heading", { name: "Task completed" })).toBeVisible({
    timeout: 20_000,
  });
  await expect(page2.getByText("Task created").first()).toBeVisible();
  await expect(page2.getByText("Planning started").first()).toBeVisible();
  await expect(page2.getByRole("button", { name: "View report" })).toBeVisible();
  await expect(page2.getByText(/Project Status/i).first()).toBeVisible();

  await page2.goto("/overview");
  await expect(page2.getByRole("heading", { name: "Overview", level: 1 })).toBeVisible();
  await expect(page2.getByText(/1 completed total/i)).toBeVisible();
  await expect(page2.getByText("Project Status Brief").first()).toBeVisible();

  await page2.goto("/tasks");
  await expect(
    page2.getByText(/Prepare a project status brief for Closure Project/).first(),
  ).toBeVisible();
  await expect(page2.getByText("Completed").first()).toBeVisible();
  await ctx2.close();
});
