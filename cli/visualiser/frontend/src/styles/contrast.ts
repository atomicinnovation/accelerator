export function parseHex(hex: string): { r: number; g: number; b: number } {
  const h = hex.replace("#", "");
  if (h.length === 3) {
    return {
      r: parseInt(h[0] + h[0], 16),
      g: parseInt(h[1] + h[1], 16),
      b: parseInt(h[2] + h[2], 16),
    };
  }
  return {
    r: parseInt(h.slice(0, 2), 16),
    g: parseInt(h.slice(2, 4), 16),
    b: parseInt(h.slice(4, 6), 16),
  };
}

export function parseRgba(value: string): {
  r: number;
  g: number;
  b: number;
  a: number;
} {
  const m = value.match(
    /rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*([\d.]+))?\s*\)/,
  );
  if (!m) throw new Error(`parseRgba: cannot parse "${value}"`);
  return {
    r: parseInt(m[1], 10),
    g: parseInt(m[2], 10),
    b: parseInt(m[3], 10),
    a: m[4] !== undefined ? parseFloat(m[4]) : 1,
  };
}

export function composeOverSurface(fg: string, surfaceHex: string): string {
  const s = parseHex(surfaceHex);
  let fr: number, fg_g: number, fb: number, fa: number;
  if (fg.startsWith("#")) {
    const p = parseHex(fg);
    fr = p.r;
    fg_g = p.g;
    fb = p.b;
    fa = 1;
  } else {
    const p = parseRgba(fg);
    fr = p.r;
    fg_g = p.g;
    fb = p.b;
    fa = p.a;
  }
  const r = Math.round(fa * fr + (1 - fa) * s.r);
  const g = Math.round(fa * fg_g + (1 - fa) * s.g);
  const b = Math.round(fa * fb + (1 - fa) * s.b);
  return `#${[r, g, b].map((v) => v.toString(16).padStart(2, "0")).join("")}`;
}

function linearize(c: number): number {
  const n = c / 255;
  return n <= 0.04045 ? n / 12.92 : ((n + 0.055) / 1.055) ** 2.4;
}

function relativeLuminance({
  r,
  g,
  b,
}: {
  r: number;
  g: number;
  b: number;
}): number {
  return 0.2126 * linearize(r) + 0.7152 * linearize(g) + 0.0722 * linearize(b);
}

export function contrastRatio(fg: string, bg: string): number {
  const l1 = relativeLuminance(parseHex(fg));
  const l2 = relativeLuminance(parseHex(bg));
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

export function contrastRatioComposed(
  fgRgbaOrHex: string,
  bgHex: string,
  surfaceHex: string,
): number {
  return contrastRatio(composeOverSurface(fgRgbaOrHex, surfaceHex), bgHex);
}

// hexToRgbString deliberately rejects 3-digit shorthand — the
// prototype palette uses 6-digit hex exclusively, and accepting
// shorthand silently here would mask typos. parseHex (the older
// sibling) accepts shorthand for backwards-compatibility; it is
// intentionally not reused here.
export function hexToRgbString(hex: string): string {
  if (!hex.startsWith("#")) {
    throw new Error(`hexToRgbString: missing leading # — got "${hex}"`);
  }
  const body = hex.slice(1);
  if (body.length !== 6) {
    throw new Error(
      `hexToRgbString: not 6 hex digits — got "${hex}" (${body.length} chars after #)`,
    );
  }
  if (!/^[0-9a-f]{6}$/i.test(body)) {
    throw new Error(
      `hexToRgbString: non-hex characters in body — got "${hex}"`,
    );
  }
  const { r, g, b } = parseHex(hex);
  return `rgb(${r}, ${g}, ${b})`;
}

// formatRgba returns the Chromium canonical rgba() form so
// resolved-colour assertions on rgba-valued tokens (e.g.
// --code-stroke) canonicalise once instead of inlining the format
// string per Playwright spec.
export function formatRgba(r: number, g: number, b: number, a: number): string {
  return `rgba(${r}, ${g}, ${b}, ${a})`;
}

interface Oklab {
  l: number;
  a: number;
  b: number;
}

function delinearize(c: number): number {
  const n = c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055;
  return Math.round(Math.min(1, Math.max(0, n)) * 255);
}

function oklabFromHex(hex: string): Oklab {
  const { r, g, b } = parseHex(hex);
  const [lr, lg, lb] = [linearize(r), linearize(g), linearize(b)];
  const l = Math.cbrt(
    0.4122214708 * lr + 0.5363325363 * lg + 0.0514459929 * lb,
  );
  const m = Math.cbrt(
    0.2119034982 * lr + 0.6806995451 * lg + 0.1073969566 * lb,
  );
  const s = Math.cbrt(
    0.0883024619 * lr + 0.2817188376 * lg + 0.6299787005 * lb,
  );
  return {
    l: 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    a: 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
    b: 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
  };
}

function hexFromOklab({ l: lightness, a, b }: Oklab): string {
  const l = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (lightness - 0.0894841775 * a - 1.291485548 * b) ** 3;
  const channels = [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ];
  return `#${channels
    .map((c) => delinearize(c).toString(16).padStart(2, "0"))
    .join("")}`;
}

export function oklabLightness(hex: string): number {
  return oklabFromHex(hex).l;
}

export function oklabMix(stage: string, percent: number, base: string): string {
  const weight = percent / 100;
  const from = oklabFromHex(stage);
  const to = oklabFromHex(base);
  const mixed = (key: keyof Oklab) =>
    weight * from[key] + (1 - weight) * to[key];
  return hexFromOklab({ l: mixed("l"), a: mixed("a"), b: mixed("b") });
}
