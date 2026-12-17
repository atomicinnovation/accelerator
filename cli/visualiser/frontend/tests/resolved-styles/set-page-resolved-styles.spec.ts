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

function style(locator: Locator, property: keyof CSSStyleDeclaration) {
  return locator.evaluate(
    (element, name) => String(getComputedStyle(element)[name]),
    property,
  );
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

test("an outline's pair is drawn as a tag with square corners", async ({
  page,
}) => {
  await page.goto("/library/topic-research/agentic-eval-harnesses/outline.md");
  const pair = page
    .getByRole("article")
    .getByText("researched", { exact: true })
    .first()
    .locator("xpath=ancestor::*[@data-look][1]");

  expect(await style(pair, "borderTopLeftRadius")).toBe("4px");
});
