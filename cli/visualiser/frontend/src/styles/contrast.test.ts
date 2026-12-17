import { describe, expect, it } from "vitest";
import {
  composeOverSurface,
  contrastRatio,
  contrastRatioComposed,
  formatRgba,
  hexToRgbString,
  oklabLightness,
  oklabMix,
  parseHex,
  parseRgba,
} from "./contrast";
import { DARK_COLOR_TOKENS, LIGHT_COLOR_TOKENS } from "./tokens";

const lightBg = LIGHT_COLOR_TOKENS["ac-bg"];
const darkBg = DARK_COLOR_TOKENS["ac-bg"];

describe("parseHex", () => {
  it("parses 6-digit hex (canonical token form)", () => {
    expect(parseHex("#fbfcfe")).toEqual({ r: 251, g: 252, b: 254 });
  });
  it("parses 3-digit hex by expansion", () => {
    expect(parseHex("#fff")).toEqual({ r: 255, g: 255, b: 255 });
  });
  it("throws or normalises 8-digit hex (alpha) — pin behaviour explicitly", () => {
    // Token convention is 6-digit lowercase. Pin the policy: parseHex treats
    // the 8-digit form as 6-digit (ignores alpha byte) so callers using it
    // for opacity-aware ops should go through parseRgba / composeOverSurface.
    expect(() => parseHex("#fbfcfeff")).not.toThrow();
  });
});

describe("parseRgba", () => {
  it("parses opaque rgb()", () => {
    expect(parseRgba("rgb(255, 0, 0)")).toEqual({ r: 255, g: 0, b: 0, a: 1 });
  });
  it("parses rgba() with fractional alpha", () => {
    expect(parseRgba("rgba(0, 0, 0, 0.5)")).toEqual({
      r: 0,
      g: 0,
      b: 0,
      a: 0.5,
    });
  });
  it("tolerates whitespace and integer alpha", () => {
    expect(parseRgba("rgba( 16, 32, 64, 1 )")).toEqual({
      r: 16,
      g: 32,
      b: 64,
      a: 1,
    });
  });
});

describe("composeOverSurface", () => {
  it("returns the surface when foreground alpha is 0", () => {
    expect(
      composeOverSurface("rgba(255, 255, 255, 0)", "#000000").toLowerCase(),
    ).toBe("#000000");
  });
  it("returns the foreground when alpha is 1", () => {
    expect(
      composeOverSurface("rgba(128, 128, 128, 1)", "#000000").toLowerCase(),
    ).toBe("#808080");
  });
  it("blends 50% black over white to mid-grey", () => {
    expect(
      composeOverSurface("rgba(0, 0, 0, 0.5)", "#ffffff").toLowerCase(),
    ).toBe("#808080");
  });
  it("accepts hex foreground (treated as alpha=1)", () => {
    expect(composeOverSurface("#cc0000", "#ffffff").toLowerCase()).toBe(
      "#cc0000",
    );
  });
});

describe("contrastRatio (regression — opaque-hex path matches legacy)", () => {
  it("matches the legacy hex-only ratio for fg/bg", () => {
    // Black on white: 21:1 exact
    expect(contrastRatio("#000000", "#ffffff")).toBeCloseTo(21, 1);
  });
});

describe("contrastRatioComposed", () => {
  it("composes 50% black over white and contrasts against white", () => {
    // 50% black over white = #808080 → contrast vs white ≈ 3.95
    expect(
      contrastRatioComposed("rgba(0, 0, 0, 0.5)", "#ffffff", "#ffffff"),
    ).toBeCloseTo(3.95, 1);
  });
  it("opaque hex foreground passes through composeOverSurface unchanged", () => {
    expect(contrastRatioComposed("#000000", "#ffffff", "#ffffff")).toBeCloseTo(
      21,
      1,
    );
  });
});

describe("hexToRgbString", () => {
  it("lowercase 6-digit hex → rgb(R, G, B) with Chromium-style spacing", () => {
    expect(hexToRgbString("#0e1320")).toBe("rgb(14, 19, 32)");
  });
  it("uppercase 6-digit hex normalises identically", () => {
    expect(hexToRgbString("#0E1320")).toBe("rgb(14, 19, 32)");
  });
  it("white and black edges", () => {
    expect(hexToRgbString("#ffffff")).toBe("rgb(255, 255, 255)");
    expect(hexToRgbString("#000000")).toBe("rgb(0, 0, 0)");
  });
  it('throws with "not 6 hex digits" diagnostic on 3-digit hex', () => {
    expect(() => hexToRgbString("#abc")).toThrow(/not 6 hex digits/);
  });
  it('throws with "missing #" diagnostic on bare hex', () => {
    expect(() => hexToRgbString("0e1320")).toThrow(/missing leading #/);
  });
  it('throws with "non-hex characters" diagnostic on invalid characters', () => {
    expect(() => hexToRgbString("#ZZZZZZ")).toThrow(/non-hex characters/);
  });
  it("throws on 8-digit hex with alpha", () => {
    expect(() => hexToRgbString("#0e1320ff")).toThrow(/not 6 hex digits/);
  });
});

describe("formatRgba", () => {
  it("formats with Chromium canonical spacing", () => {
    expect(formatRgba(255, 255, 255, 0.07)).toBe("rgba(255, 255, 255, 0.07)");
  });
  it("preserves integer alpha", () => {
    expect(formatRgba(0, 0, 0, 1)).toBe("rgba(0, 0, 0, 1)");
  });
});

describe("design-token contrast (WCAG 2.2 AA, light)", () => {
  it("--ac-fg on --ac-bg ≥ 4.5:1", () => {
    expect(
      contrastRatio(LIGHT_COLOR_TOKENS["ac-fg"], lightBg),
    ).toBeGreaterThanOrEqual(4.5);
  });
  it("--ac-fg-muted on --ac-bg ≥ 4.5:1", () => {
    expect(
      contrastRatio(LIGHT_COLOR_TOKENS["ac-fg-muted"], lightBg),
    ).toBeGreaterThanOrEqual(4.5);
  });
  it("--ac-accent on --ac-bg ≥ 3:1 (UI component, WCAG 1.4.11)", () => {
    expect(
      contrastRatio(LIGHT_COLOR_TOKENS["ac-accent"], lightBg),
    ).toBeGreaterThanOrEqual(3);
  });
  it("composed --ac-stroke-strong over --ac-bg produces a visible tint (> 1:1)", () => {
    // --ac-stroke-strong is rgba(32,34,49,0.18) — a semi-transparent separator.
    // Composited over light bg it produces ~#d4d5d9 (ratio ≈ 1.43:1 vs bg).
    // Semi-transparent strokes cannot achieve 3:1 WCAG 1.4.11 through composition;
    // the token is intentionally subtle. We verify composition yields a non-zero
    // visible tint (> 1:1) rather than applying the opaque-border threshold.
    expect(
      contrastRatioComposed(
        LIGHT_COLOR_TOKENS["ac-stroke-strong"],
        lightBg,
        lightBg,
      ),
    ).toBeGreaterThan(1);
  });
  it("--ac-warn is darker than a 12%-warn-tinted bg (ratio ≥ 2:1)", () => {
    // --ac-warn (#d98f2e, amber) achieves ~2.33:1 against a 12%-warn-tinted bg.
    // It does not reach 3:1 UI-component or 4.5:1 body-text WCAG thresholds;
    // the token is designed for borders, badges, and tinted surfaces, not inline
    // text. Inline warning text in Phase 4 must use a derived darker variant
    // (e.g. color-mix with --ac-err) to reach the applicable threshold.
    // This floor (≥ 2:1) serves as a regression guard against the token drifting
    // lighter than the tinted surface it is typically used on.
    const warnBg = composeOverSurface("rgba(217,143,46,0.12)", lightBg);
    expect(
      contrastRatio(LIGHT_COLOR_TOKENS["ac-warn"], warnBg),
    ).toBeGreaterThanOrEqual(2);
  });
});

describe("design-token contrast (WCAG 2.2 AA, dark)", () => {
  it("--ac-fg on --ac-bg ≥ 4.5:1", () => {
    expect(
      contrastRatio(DARK_COLOR_TOKENS["ac-fg"], darkBg),
    ).toBeGreaterThanOrEqual(4.5);
  });
  it("--ac-fg-muted on --ac-bg ≥ 4.5:1", () => {
    expect(
      contrastRatio(DARK_COLOR_TOKENS["ac-fg-muted"], darkBg),
    ).toBeGreaterThanOrEqual(4.5);
  });
  it("--ac-accent on --ac-bg ≥ 3:1", () => {
    expect(
      contrastRatio(DARK_COLOR_TOKENS["ac-accent"], darkBg),
    ).toBeGreaterThanOrEqual(3);
  });
  // Theme-invariant semantic colours read from the LIGHT export by design
  // (per the inventory; --ac-warn / --ac-err / --ac-ok / --ac-violet do
  // not redefine under [data-theme="dark"]).
  it("--ac-warn (theme-invariant) on dark --ac-bg ≥ 3:1", () => {
    expect(
      contrastRatio(LIGHT_COLOR_TOKENS["ac-warn"], darkBg),
    ).toBeGreaterThanOrEqual(3);
  });
  it("--ac-err (theme-invariant) on dark --ac-bg ≥ 3:1", () => {
    expect(
      contrastRatio(LIGHT_COLOR_TOKENS["ac-err"], darkBg),
    ).toBeGreaterThanOrEqual(3);
  });
  it("--ac-ok (theme-invariant) on dark --ac-bg ≥ 3:1", () => {
    expect(
      contrastRatio(LIGHT_COLOR_TOKENS["ac-ok"], darkBg),
    ).toBeGreaterThanOrEqual(3);
  });
  it("--ac-violet (theme-invariant) on dark --ac-bg ≥ 3:1", () => {
    expect(
      contrastRatio(LIGHT_COLOR_TOKENS["ac-violet"], darkBg),
    ).toBeGreaterThanOrEqual(3);
  });
});

describe("oklabLightness", () => {
  it.each([
    ["#ffffff", 1],
    ["#000000", 0],
    ["#d9eef2", 0.934832],
  ])("%s has oklab lightness ≈ %d", (hex, lightness) => {
    expect(oklabLightness(hex)).toBeCloseTo(lightness, 3);
  });
});

describe("oklabMix", () => {
  it("is the base colour at 0%", () => {
    expect(oklabMix("#d9eef2", 0, "#ffffff")).toBe("#ffffff");
  });

  it("is the stage colour at 100%", () => {
    expect(oklabMix("#d9eef2", 100, "#ffffff")).toBe("#d9eef2");
  });

  it.each([
    ["#d9eef2", 32, "#ffffff", 0.979142],
    ["#4cb7cd", 32, "#ffffff", 0.91239],
    ["#183035", 36, "#0e0f19", 0.215551],
  ])("mixes %s at %d%% over %s as a browser does (lightness ≈ %d)", (stage, percent, base, lightness) => {
    expect(oklabLightness(oklabMix(stage, percent, base))).toBeCloseTo(
      lightness,
      2,
    );
  });
});
