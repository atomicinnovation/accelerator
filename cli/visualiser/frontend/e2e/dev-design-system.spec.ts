import { DARK_COLOR_TOKENS, LIGHT_COLOR_TOKENS } from "../src/styles/tokens";
import { hexToRgb } from "../tests/lib/expected-colours";
import { expect, test } from "./fixtures.js";
import { accentFaint, lookOf } from "./inline-link-look.js";

// Behavioural e2e for the DevDesignSystem (/dev) reference page — the scroll-spy,
// deep-link landing, hash sync, and in-page theme toggle that were deferred from
// Phases 5–6 (empty stub sections had no height to scroll between; the sections
// now carry content). The scroll container is RootLayout's <main>, marked with
// `data-scroll-root`.
const SCROLL_ROOT = "[data-scroll-root]";

// The landing scroll and the scroll-spy run on animation frames and
// IntersectionObserver dispatches, which a loaded machine can starve for
// several seconds.
const FRAME_DRIVEN = { timeout: 20_000 };

const hash = (page: import("@playwright/test").Page) =>
  page.evaluate(() => window.location.hash);
const scrollTop = (root: import("@playwright/test").Locator) =>
  root.evaluate((el) => el.scrollTop);
const activeSection = (page: import("@playwright/test").Page) =>
  page.locator('nav a[aria-current="location"]');
const theme = (page: import("@playwright/test").Page) =>
  page.evaluate(() => document.documentElement.dataset.theme ?? "");
const bgColour = (chip: import("@playwright/test").Locator) =>
  chip.evaluate((el) => getComputedStyle(el).backgroundColor);

test.describe("DevDesignSystem (/dev)", () => {
  test("deep-link /dev#colors lands on the page with Colours active", async ({
    page,
  }) => {
    await page.goto("/dev#colors");
    await expect(page).toHaveURL(/\/dev#colors$/);
    // The DEV marquee marks the page (rendered twice for the seamless loop).
    await expect(
      page.getByText("Design system reference").first(),
    ).toBeVisible();
    // The Colours TOC entry is active and exposes it to assistive tech.
    await expect(page.locator('a[title="Colours — #colors"]')).toHaveAttribute(
      "aria-current",
      "location",
    );
  });

  test("scroll-spy advances the active section + hash, never pinned to Colours", async ({
    page,
  }) => {
    await page.goto("/dev");
    await expect(activeSection(page)).toHaveAttribute("href", "#overview");
    await expect.poll(() => hash(page)).toBe("");

    await page.locator(SCROLL_ROOT).evaluate((el) => {
      el.scrollTo({ top: el.scrollHeight * 0.6, behavior: "auto" });
    });

    // The hash advances to a later section — never stuck on overview, and
    // crucially never pinned to #colors (the prototype's single-dispatch bug).
    await expect
      .poll(() => hash(page), FRAME_DRIVEN)
      .toMatch(/^#(?!colors$|overview$)/);

    // Exactly one TOC entry is active, and it matches the written hash.
    await expect(activeSection(page)).toHaveCount(1);
    await expect(activeSection(page)).toHaveAttribute(
      "href",
      await hash(page),
      FRAME_DRIVEN,
    );
  });

  test("scrolling back to the top clears the hash to bare /dev", async ({
    page,
  }) => {
    await page.goto("/dev#code");
    const scrollRoot = page.locator(SCROLL_ROOT);
    await expect
      .poll(() => scrollTop(scrollRoot), FRAME_DRIVEN)
      .toBeGreaterThan(0);
    await scrollRoot.evaluate((el) => {
      el.scrollTo({ top: 0, behavior: "auto" });
    });
    await expect.poll(() => hash(page), FRAME_DRIVEN).toBe("");
  });

  test("the Overview theme flip changes data-theme and the --ac-bg surface swatch", async ({
    page,
  }) => {
    await page.goto("/dev#colors");
    const chip = page.locator('[data-token="--ac-bg"] > div').first();
    const before = await theme(page);

    // The prototype's only theme control is the Overview "flip to …" card link
    // (the dev chrome has no toggle). It flips to the opposite theme.
    await page.getByRole("button", { name: /flip to (light|dark)/i }).click();
    await expect.poll(() => theme(page)).not.toBe(before);

    // The surface swatch's computed colour follows the new theme's --ac-bg token
    // (the colours section is theme-responsive; the two token values differ).
    const after = await theme(page);
    const expected =
      after === "dark"
        ? DARK_COLOR_TOKENS["ac-bg"]
        : LIGHT_COLOR_TOKENS["ac-bg"];
    await expect.poll(() => bgColour(chip)).toBe(hexToRgb(expected));
    expect(hexToRgb(LIGHT_COLOR_TOKENS["ac-bg"])).not.toBe(
      hexToRgb(DARK_COLOR_TOKENS["ac-bg"]),
    );
  });

  test("the Links demo's inline link tints on hover and is never underlined", async ({
    page,
  }) => {
    await page.goto("/dev#buttons");
    const inlineLink = page
      .getByTestId("ds-links")
      .getByRole("link", { name: "a reference in text" });

    await inlineLink.hover();

    const tint = await accentFaint(page);
    await expect
      .poll(() => lookOf(inlineLink))
      .toEqual({ textDecorationLine: "none", backgroundColor: tint });
  });
});
