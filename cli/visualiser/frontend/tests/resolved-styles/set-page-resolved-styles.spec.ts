import { expect, type Locator, type Page, test } from "@playwright/test";
import { LIGHT_COLOR_TOKENS } from "../../src/styles/tokens";
import { DETAIL_ROUTE_SLUGS } from "../lib/detail-route-slugs";
import { hexToRgb, resolveToken } from "../lib/expected-colours";

const PLANNING = "/library/topic-research/llm-agent-planning";
const DECOMPOSITION_WEB =
  "findings/01-how-do-llm-agents-decompose-and-plan-multi-step-tasks-web.md";
const HARDWARE_WEB =
  "findings/06-which-hardware-trains-agent-models-fastest-web.md";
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

function sourcesOf(page: Page): Locator {
  return page
    .locator("[data-document-pane]")
    .getByRole("region", { name: "Sources" });
}

function tierMark(sources: Locator, title: string, label: string): Locator {
  return sources
    .getByRole("listitem")
    .filter({ hasText: title })
    .getByText(label, { exact: true })
    .locator("xpath=ancestor::*[@data-look][1]");
}

test.describe("a member's sources", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto(`${PLANNING}/${DECOMPOSITION_WEB}`);
  });

  test("draw each tier in its own colour, background and pip", async ({
    page,
  }) => {
    const sources = sourcesOf(page);
    const tiers = [
      {
        mark: tierMark(sources, "Hierarchical Task Planning", "tier-1"),
        color: "--ac-accent",
        background: "--ac-accent-faint",
      },
      {
        mark: tierMark(sources, "Decomposition patterns", "tier-2"),
        color: "--ac-fg",
        background: "--ac-bg-sunken",
      },
      {
        mark: tierMark(sources, "Self-Correcting Planners", "tier-3"),
        color: "--ac-fg-muted",
        background: null,
      },
    ];
    for (const tier of tiers) {
      expect(await style(tier.mark, "color")).toBe(
        await resolveToken(page, tier.color),
      );
      expect(await style(tier.mark, "backgroundColor")).toBe(
        tier.background === null
          ? "rgba(0, 0, 0, 0)"
          : await resolveToken(page, tier.background),
      );
    }
    const [filled, hollow, faded] = tiers.map((tier) =>
      tier.mark.locator("[data-pip]"),
    );
    expect(await style(filled, "backgroundColor")).toBe(
      await resolveToken(page, "--ac-accent"),
    );
    expect(await style(hollow, "borderTopStyle")).toBe("solid");
    expect(await style(hollow, "backgroundColor")).toBe("rgba(0, 0, 0, 0)");
    expect(await style(faded, "opacity")).toBe("0.4");
  });

  test("draw retracted and withdrawn in red", async ({ page }) => {
    const sources = sourcesOf(page);
    const red = await resolveToken(page, "--ac-mark-red");

    for (const mark of [
      tierMark(sources, "Self-Correcting Planners", "retracted"),
      tierMark(sources, "Plan Repair in Practice", "withdrawn"),
    ]) {
      expect(await style(mark, "color")).toBe(red);
      expect(await style(mark, "backgroundColor")).toBe(
        await resolveToken(page, "--ac-mark-red-bg"),
      );
    }
  });

  test("draw a rejected tier's label in amber beside its text in ink", async ({
    page,
  }) => {
    const entry = sourcesOf(page)
      .getByRole("listitem")
      .filter({ hasText: "Untiered survey" });
    const label = entry.getByText("unrecognised tier", { exact: true });
    const text = entry.getByText("tier-4", { exact: true });

    expect(await style(label, "color")).toBe(
      await resolveToken(page, "--ac-mark-amber"),
    );
    expect(await style(label, "backgroundColor")).toBe(
      await resolveToken(page, "--ac-mark-amber-bg"),
    );
    expect(await style(text, "color")).toBe(
      await resolveToken(page, "--ac-fg"),
    );
    expect(await style(text, "fontWeight")).toBe("500");
  });

  test("ring the unread notice's summary on keyboard focus and keep its lines as written", async ({
    page,
  }) => {
    const sources = sourcesOf(page);
    const summary = sources.locator("summary");
    await summary.focus();

    expect(await style(summary, "outlineStyle")).toBe("solid");
    expect(await style(summary, "outlineWidth")).toBe("2px");
    expect(await style(summary, "outlineColor")).toBe(
      await resolveToken(page, "--ac-accent"),
    );
    await summary.press("Enter");
    expect(await style(sources.locator("pre"), "whiteSpace")).toBe("pre");
  });
});

test("a member with no sources draws its empty state with a dashed border, at the prose's line height", async ({
  page,
}) => {
  await page.goto(`${PLANNING}/${HARDWARE_WEB}`);
  const empty = sourcesOf(page).getByText("No sources found.");

  expect(await style(empty, "borderTopStyle")).toBe("dashed");
  expect(await style(empty, "lineHeight")).toBe("21.45px");
});
