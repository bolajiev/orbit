import { expect, test } from "@playwright/test";
import { E2E_PASSWORD, uniqueEmail, watchPageErrors } from "./helpers";

test("landing page explains the product and routes to auth", async ({ page }) => {
  const errors = watchPageErrors(page);
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: /Close the tab\. Orbit keeps going\./ }),
  ).toBeVisible();
  await expect(page.getByText("One closed tab. One finished run.")).toBeVisible();
  await expect(page.getByText("Robotics Company Comparison").first()).toBeVisible();
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow).toBeLessThanOrEqual(1);
  await page.getByRole("link", { name: "Create your workspace" }).first().click();
  await expect(page).toHaveURL(/\/register$/);
  await expect(
    page.getByRole("heading", { name: /Give Orbit its first goal\./ }),
  ).toBeVisible();
  expect(errors).toEqual([]);
});

test("unauthenticated visitors are redirected to login", async ({ page }) => {
  await page.goto("/overview");
  await expect(page).toHaveURL(/\/login$/);
  await expect(
    page.getByRole("heading", { name: /Sign in to your workspace\./ }),
  ).toBeVisible();
  await page.goto("/tasks");
  await expect(page).toHaveURL(/\/login$/);
});

test("register, reload session, sign out and sign back in through the UI", async ({ page }) => {
  const errors = watchPageErrors(page);
  const email = uniqueEmail("auth-ui");

  await page.goto("/register");
  await expect(
    page.getByRole("heading", { name: /Give Orbit its first goal\./ }),
  ).toBeVisible();
  await page.getByLabel("Your name").fill("UI Tester");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(E2E_PASSWORD);
  await page.getByRole("button", { name: /Create workspace/ }).click();
  await expect(page).toHaveURL(/\/overview$/, { timeout: 20_000 });
  await expect(page.getByRole("heading", { name: "Overview", level: 1 })).toBeVisible();
  await expect(page.getByText("Give Orbit a goal")).toBeVisible();
  await expect(page.getByText("UI Tester").first()).toBeVisible();

  // Session survives a full page reload.
  await page.reload();
  await expect(page.getByRole("heading", { name: "Overview", level: 1 })).toBeVisible();
  await expect(page).toHaveURL(/\/overview$/);

  // Sign out via sidebar control.
  await page.getByTitle("Sign out").click();
  await expect(page).toHaveURL(/\/login$/);

  // Wrong password shows controlled error.
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("wrong-password-123");
  await page.getByRole("button", { name: /Sign in/ }).click();
  await expect(page.getByText("Invalid email or password.")).toBeVisible();

  // Correct login works.
  await page.getByLabel("Password").fill(E2E_PASSWORD);
  await page.getByRole("button", { name: /Sign in/ }).click();
  await expect(page).toHaveURL(/\/overview$/, { timeout: 20_000 });
  await expect(page.getByRole("heading", { name: "Overview", level: 1 })).toBeVisible();
  expect(errors).toEqual([]);
});

test("all primary navigation screens render for a new workspace", async ({ page, request }) => {
  const errors = watchPageErrors(page);
  const email = uniqueEmail("nav");
  const res = await page.context().request.post("http://127.0.0.1:3010/api/auth/register", {
    data: { email, password: E2E_PASSWORD, display_name: "Navigator" },
  });
  expect(res.status()).toBe(201);
  await page.goto("/overview");

  const routes: Array<[string, RegExp]> = [
    ["Overview", /\/overview$/],
    ["Tasks", /\/tasks$/],
    ["Projects", /\/projects$/],
    ["Memory", /\/memory$/],
    ["Deliverables", /\/artifacts$/],
    ["Integrations", /\/integrations$/],
    ["Settings", /\/settings$/],
  ];
  for (const [label, urlPattern] of routes) {
    await page.getByRole("link", { name: label, exact: true }).first().click();
    await expect(page).toHaveURL(urlPattern);
    await expect(page.getByRole("heading", { name: label === "Deliverables" ? "Deliverables" : label, level: 1 })).toBeVisible();
  }
  await expect(page.getByText("Deterministic planner")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Security posture" })).toBeVisible();
  expect(errors).toEqual([]);
});
