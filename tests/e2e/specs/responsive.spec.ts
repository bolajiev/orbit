import { expect, test } from "@playwright/test";
import { apiRegister, watchPageErrors } from "./helpers";

test.describe("mobile responsive layout", () => {
  test.use({ viewport: { width: 390, height: 844 } });

  test("mobile navigation works and pages do not overflow horizontally", async ({
    page,
    request,
  }) => {
    const errors = watchPageErrors(page);
    await page.goto("/");
    await expect(
      page.getByRole("heading", { name: /Close the tab\. Orbit keeps going\./ }),
    ).toBeVisible();
    const landingOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    expect(landingOverflow).toBeLessThanOrEqual(1);
    await apiRegister(page.context().request, undefined, "Mobile Tester");
    await page.goto("/overview");
    await expect(page.getByRole("heading", { name: "Overview", level: 1 })).toBeVisible();
    await expect(page.getByText("Give Orbit a goal")).toBeVisible();

    let overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    expect(overflow).toBeLessThanOrEqual(1);

    // Open mobile drawer and navigate to Memory.
    await page.getByRole("button", { name: "Open navigation" }).click();
    await page.locator('a[href="/memory"]:visible').first().click();
    await expect(page).toHaveURL(/\/memory$/);
    await expect(page.getByRole("heading", { name: "Memory", level: 1 })).toBeVisible();
    overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    expect(overflow).toBeLessThanOrEqual(1);

    // Tasks page is also mobile-safe.
    await page.getByRole("button", { name: "Open navigation" }).click();
    await page.locator('a[href="/tasks"]:visible').first().click();
    await expect(page).toHaveURL(/\/tasks$/);
    overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    expect(overflow).toBeLessThanOrEqual(1);
    expect(errors).toEqual([]);
  });
});
