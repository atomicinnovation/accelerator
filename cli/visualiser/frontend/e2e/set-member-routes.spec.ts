import type { Locator, Page } from "@playwright/test";
import { expect, test } from "./fixtures.js";

const SET_URL = "/library/topic-research/prompt-caching-economics";
const INVENTORY = "2026-05-26-example";

function setNavigation(page: Page): Locator {
  return page.getByRole("navigation", { name: "Set navigation" });
}

test("a member opens at its own URL", async ({ page }) => {
  await page.goto(`${SET_URL}/findings/01-cost-model.md`);
  await expect(
    page.getByRole("heading", { level: 1, name: "Cost model" }).first(),
  ).toBeVisible();
  await expect(
    setNavigation(page).locator(
      `a[href="${SET_URL}/findings/01-cost-model.md"]`,
    ),
  ).toHaveAttribute("aria-current", "page");

  await page
    .getByRole("navigation", { name: "Breadcrumb" })
    .getByRole("link", { name: "prompt-caching-economics" })
    .click();
  await expect(page).toHaveURL(new RegExp(`${SET_URL}$`));
  await expect(
    page
      .getByRole("heading", { level: 1, name: "Prompt caching economics" })
      .first(),
  ).toBeVisible();
  await expect(
    setNavigation(page).locator(`a[href="${SET_URL}/manifest.md"]`),
  ).toHaveAttribute("aria-current", "page");
});

test("a member path beneath a non-set document is not found", async ({
  page,
}) => {
  await page.goto("/library/plans/2026-01-01-first-plan/findings/a.md");
  await expect(
    page.getByRole("heading", { level: 1, name: "Document not found" }),
  ).toBeVisible();
});

test("an inventory's unslotted and asset paths are not found", async ({
  page,
  request,
}) => {
  const response = await request.get(
    `/api/sets/design-inventories/${INVENTORY}`,
  );
  const { members } = (await response.json()) as {
    members: { kind: string; setRelativePath: string }[];
  };
  expect(members).toContainEqual(
    expect.objectContaining({
      kind: "asset",
      setRelativePath: "screenshots/a.png",
    }),
  );
  expect(members.map((m) => m.setRelativePath)).not.toContain(
    "prototype-full/index.html",
  );

  for (const memberPath of ["prototype-full/index.html", "screenshots/a.png"]) {
    await page.goto(`/library/design-inventories/${INVENTORY}/${memberPath}`);
    await expect(
      page.getByRole("heading", { level: 1, name: "Document not found" }),
    ).toBeVisible();
  }
});

test("a search result for a phrase found only in a member opens the member", async ({
  page,
}) => {
  await page.goto("/library");
  await page.getByRole("searchbox", { name: "Search" }).fill("never listed");

  const result = page
    .getByRole("region", { name: "Search results" })
    .getByRole("option");
  await expect(result).toHaveCount(1);
  await expect(result).toHaveAttribute(
    "href",
    `${SET_URL}/findings/01-cost-model.md`,
  );

  await result.click();
  await expect(
    page.getByRole("heading", { level: 1, name: "Cost model" }).first(),
  ).toBeVisible();
});
