import { expect, test } from "@playwright/test";
import {
  apiRegister,
  gatewayLog,
  resetGatewayLog,
  watchPageErrors,
} from "./helpers";

test.beforeEach(async ({ request }) => {
  await resetGatewayLog(request);
});

test("connector page shows connected gateway providers and runs a real gateway test", async ({
  page,
  request,
}) => {
  const errors = watchPageErrors(page);
  await apiRegister(page.context().request, undefined, "Connector Tester");
  await page.goto("/integrations");
  await expect(
    page.getByRole("heading", { name: "Sprites connector gateway detected" }),
  ).toBeVisible();
  await expect(page.getByText("2 connected")).toBeVisible();

  const githubCard = page
    .locator(".orbit-card")
    .filter({ has: page.getByRole("heading", { name: "GitHub", exact: true }) });
  await expect(githubCard.getByText("Connected", { exact: true })).toBeVisible();
  await expect(githubCard.getByText(/sprites\/gateway|gateway\/github|conn_gh/i).first()).toBeVisible();
  await expect(githubCard.getByText("github.create_issue")).toBeVisible();

  await githubCard.getByRole("button", { name: "Test connection" }).click();
  await expect(githubCard.getByText(/Last test succeeded/)).toBeVisible({ timeout: 15_000 });
  await expect(githubCard.getByText(/Read rate-limit metadata/)).toBeVisible();

  const boxCard = page
    .locator(".orbit-card")
    .filter({ has: page.getByRole("heading", { name: "Box", exact: true }) });
  await expect(boxCard.getByText("Connected", { exact: true })).toBeVisible();
  await boxCard.getByRole("button", { name: "Test connection" }).click();
  await expect(boxCard.getByText(/Last test succeeded/)).toBeVisible({ timeout: 15_000 });

  // OpenRouter is listed as available setup (not fabricated as connected).
  const openrouterCard = page
    .locator(".orbit-card")
    .filter({ has: page.getByRole("heading", { name: "OpenRouter", exact: true }) });
  await expect(openrouterCard.getByText("Setup required")).toBeVisible();
  await expect(openrouterCard.getByRole("button", { name: "Test connection" })).toBeDisabled();
  expect(errors).toEqual([]);
});

test("external GitHub write pauses for approval, executes once, and can be rejected", async ({
  page,
  request,
}) => {
  const errors = watchPageErrors(page);
  await apiRegister(page.context().request, undefined, "Approval Tester");
  await page.goto("/overview");

  // 1) Approve flow
  await page
    .locator("#composer textarea")
    .fill(
      "Open a GitHub issue in acme/robot titled 'E2E approval proof' about connector verification",
    );
  await page.getByRole("button", { name: /Start task/ }).click();
  await expect(page).toHaveURL(/\/tasks\/tsk_[a-z0-9]+$/);
  await expect(page.getByRole("heading", { name: "Approval required" })).toBeVisible({
    timeout: 20_000,
  });
  await expect(page.getByText(/Open a GitHub issue in acme\/robot/).first()).toBeVisible();
  await expect(page.getByText("External write").first()).toBeVisible();
  await expect(page.getByText(/target: github:acme\/robot/i)).toBeVisible();
  await expect(page.getByText("Approvals").first()).toBeVisible();

  // No external request has been sent before approval.
  expect(await gatewayLog(request)).toEqual([]);

  await page.getByRole("button", { name: "Approve action" }).click();
  await expect(page.getByRole("heading", { name: "Task completed" })).toBeVisible({
    timeout: 20_000,
  });
  await expect(page.getByText(/Opened GitHub issue #17/i).first()).toBeVisible();
  await expect(page.getByText("Approved").first()).toBeVisible();
  const approvedLog = await gatewayLog(request);
  expect(approvedLog.length).toBe(1);
  expect(approvedLog[0].method).toBe("POST");
  expect(approvedLog[0].title).toBe("E2E approval proof");

  // 2) Reject flow: no further external write.
  await page.goto("/overview");
  await page
    .locator("#composer textarea")
    .fill(
      "Open a GitHub issue in acme/robot titled 'Should be rejected in UI' about UI approval rejection",
    );
  await page.getByRole("button", { name: /Start task/ }).click();
  await expect(page).toHaveURL(/\/tasks\/tsk_[a-z0-9]+$/);
  await expect(page.getByRole("heading", { name: "Approval required" })).toBeVisible({
    timeout: 20_000,
  });
  await page.getByPlaceholder("Optional note or rejection reason…").fill("Not needed right now");
  await page.getByRole("button", { name: "Reject", exact: true }).click();
  await expect(page.getByRole("heading", { name: /Task failed/ })).toBeVisible({
    timeout: 20_000,
  });
  await expect(page.getByText("APPROVAL_REJECTED").first()).toBeVisible();
  await expect(page.getByText(/rejected by the user/i).first()).toBeVisible();
  expect((await gatewayLog(request)).length).toBe(1);
  expect(errors).toEqual([]);
});
