import { expect, test } from "@playwright/test";
import { DOC_TYPE_KEYS } from "../../src/api/types";
import {
  DETAIL_ROUTE_LAYOUT,
  DETAIL_ROUTE_SLUGS,
} from "../lib/detail-route-slugs";

for (const docType of DOC_TYPE_KEYS) {
  test(`listing route renders for ${docType}`, async ({ page }) => {
    await page.goto(`/library/${docType}`);
    // Listing routes render a Page with eyebrow + heading; <article>
    // is only on detail pages. Use a heading-level-1 probe to assert
    // the page rendered something meaningful (not just the shell).
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  });

  test(`detail route renders for ${docType}`, async ({ page }) => {
    const slug = DETAIL_ROUTE_SLUGS[docType];
    await page.goto(`/library/${docType}/${slug}`);
    switch (DETAIL_ROUTE_LAYOUT[docType]) {
      case "document":
        await expect(page.locator("article")).toBeVisible();
        break;
      case "set-page":
        await expect(
          page.getByRole("navigation", { name: "Set navigation" }),
        ).toBeVisible();
        await expect(
          page.locator("[data-document-pane] article"),
        ).toBeVisible();
        break;
      case "templates":
        await expect(page.getByTestId("templates-detail-layout")).toBeVisible();
        break;
    }
  });
}
