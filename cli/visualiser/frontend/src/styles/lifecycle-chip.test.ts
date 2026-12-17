import { describe, expect, it } from "vitest";
import chipCss from "../components/Chip/Chip.module.css?raw";
import { contrastRatio, oklabLightness, oklabMix } from "./contrast";
import {
  DARK_COLOR_TOKENS,
  DARK_LIFECYCLE_MIX_TOKENS,
  LIGHT_COLOR_TOKENS,
  LIGHT_LIFECYCLE_MIX_TOKENS,
} from "./tokens";

const RAMP_TOKENS = [
  "ac-lifecycle-briefed",
  "ac-lifecycle-outlined",
  "ac-lifecycle-researching",
  "ac-lifecycle-synthesised",
  "ac-lifecycle-complete",
] as const;

function percentOf(mix: string): number {
  return Number.parseFloat(mix);
}

function blendsOf(
  colours: Record<string, string>,
  mixes: Record<string, string>,
): string[] {
  const fill = percentOf(mixes["ac-lifecycle-fill-mix"]);
  return RAMP_TOKENS.map((token) =>
    oklabMix(colours[token], fill, colours["ac-bg-raised"]),
  );
}

describe.each([
  ["light", LIGHT_COLOR_TOKENS, LIGHT_LIFECYCLE_MIX_TOKENS],
  ["dark", DARK_COLOR_TOKENS, DARK_LIFECYCLE_MIX_TOKENS],
] as const)("lifecycle chip blend (%s theme)", (_theme, colours, mixes) => {
  const blends = blendsOf(colours, mixes);

  it.each(
    blends.map((blend, i) => [i + 1, blend] as const),
  )("stage %d (%s) carries its text at 4.5:1 or more", (_stage, blend) => {
    expect(
      contrastRatio(colours["ac-lifecycle-fg"], blend),
    ).toBeGreaterThanOrEqual(4.5);
  });
});

describe("lifecycle chip blend lightness", () => {
  it("steps down from the first stage to the last in the light theme", () => {
    const lightness = blendsOf(
      LIGHT_COLOR_TOKENS,
      LIGHT_LIFECYCLE_MIX_TOKENS,
    ).map(oklabLightness);
    expect(lightness[0]).toBeCloseTo(0.979, 2);
    expect(lightness[4]).toBeCloseTo(0.912, 2);
    for (let i = 1; i < lightness.length; i++) {
      expect(lightness[i]).toBeLessThan(lightness[i - 1]);
    }
  });

  it("steps up from the first stage to the last in the dark theme", () => {
    const lightness = blendsOf(
      DARK_COLOR_TOKENS,
      DARK_LIFECYCLE_MIX_TOKENS,
    ).map(oklabLightness);
    for (let i = 1; i < lightness.length; i++) {
      expect(lightness[i]).toBeGreaterThan(lightness[i - 1]);
    }
  });
});

describe("lifecycle chip stylesheet", () => {
  it.each(
    RAMP_TOKENS.map((token, i) => [i + 1, token] as const),
  )("lifecycle-stage-%d names the ramp's %s colour", (stage, token) => {
    expect(chipCss).toMatch(
      new RegExp(
        `\\[data-variant='lifecycle-stage-${stage}'\\]\\s*\\{\\s*--chip-lifecycle-stage:\\s*var\\(--${token}\\);\\s*\\}`,
      ),
    );
  });

  it("blends every stage's fill and edge with the mix tokens", () => {
    const shared = chipCss.match(
      /\[data-variant\^='lifecycle-stage-'\]\s*\{([^}]*)\}/,
    )?.[1];
    expect(shared).toMatch(
      /background:\s*color-mix\(\s*in oklab,\s*var\(--chip-lifecycle-stage\)\s+var\(--ac-lifecycle-fill-mix\),\s*var\(--ac-bg-raised\)\s*\)/,
    );
    expect(shared).toMatch(
      /border-color:\s*color-mix\(\s*in oklab,\s*var\(--chip-lifecycle-stage\)\s+var\(--ac-lifecycle-edge-mix\),\s*var\(--ac-lifecycle-fg\)\s*\)/,
    );
  });
});
