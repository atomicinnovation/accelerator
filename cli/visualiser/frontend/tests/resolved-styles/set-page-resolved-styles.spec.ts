import { expect, type Locator, type Page, test } from "@playwright/test";
import { LIGHT_COLOR_TOKENS } from "../../src/styles/tokens";
import { DETAIL_ROUTE_SLUGS } from "../lib/detail-route-slugs";
import { hexToRgb } from "../lib/expected-colours";

const PLANNING = "/library/topic-research/llm-agent-planning";
const DECOMPOSITION_WEB =
  "findings/01-how-do-llm-agents-decompose-and-plan-multi-step-tasks-web.md";
const DEEPEST_FOLLOW_UP = "Where do decomposed plans first break down?";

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

test("a level note reads its question small in the body colour", async ({
  page,
}) => {
  await page.goto(`${PLANNING}/${DECOMPOSITION_WEB}`);
  const question = setNavigation(page).getByText(DEEPEST_FOLLOW_UP).last();

  expect(await style(question, "fontSize")).toBe("12px");
  expect(await style(question, "color")).toBe(
    hexToRgb(LIGHT_COLOR_TOKENS["ac-fg"]),
  );
});

test("a level note with no follow-ups says so in italics", async ({ page }) => {
  await page.goto(`${PLANNING}/${DECOMPOSITION_WEB}`);
  const none = setNavigation(page).getByText("no follow-ups").first();

  expect(await style(none, "fontStyle")).toBe("italic");
});

test("a set-level error's link reads at its sentence's size", async ({
  page,
}) => {
  await page.goto("/library/topic-research/llm-agent-planning-set-error");
  const link = page
    .getByRole("alert")
    .getByRole("link", { name: "Open manifest.md" });

  expect(await style(link, "fontSize")).toBe("13px");
});
