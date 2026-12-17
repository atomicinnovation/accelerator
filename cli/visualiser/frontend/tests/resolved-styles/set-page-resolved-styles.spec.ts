import { expect, type Locator, type Page, test } from "@playwright/test";
import { DETAIL_ROUTE_SLUGS } from "../lib/detail-route-slugs";

const PLANNING = "/library/topic-research/llm-agent-planning";

function setNavigation(page: Page): Locator {
  return page.getByRole("navigation", { name: "Set navigation" });
}

async function eyebrowRecipe(eyebrow: Locator) {
  return eyebrow.evaluate((element) => {
    const style = getComputedStyle(element);
    return {
      fontFamily: style.fontFamily,
      fontSize: style.fontSize,
      letterSpacing: style.letterSpacing,
      textTransform: style.textTransform,
      color: style.color,
    };
  });
}

test("the set header's eyebrow shares the page eyebrow's recipe", async ({
  page,
}) => {
  await page.goto(`/library/plans/${DETAIL_ROUTE_SLUGS.plans}`);
  const pageEyebrow = await eyebrowRecipe(
    page.locator('[data-slot="eyebrow"]'),
  );

  await page.goto(PLANNING);
  const setEyebrow = setNavigation(page).locator('[data-slot="eyebrow"]');

  expect(await eyebrowRecipe(setEyebrow)).toEqual(pageEyebrow);
});
