(function (root) {
  'use strict';

  const DEEPEST_INDENT = 3;

  function shapeFor(seed) {
    let state = 2166136261;
    for (const char of String(seed)) state = Math.imul(state ^ char.charCodeAt(0), 16777619) >>> 0;
    return () => {
      state = (state + 0x6d2b79f5) >>> 0;
      let mixed = Math.imul(state ^ (state >>> 15), state | 1);
      mixed ^= mixed + Math.imul(mixed ^ (mixed >>> 7), mixed | 61);
      return ((mixed ^ (mixed >>> 14)) >>> 0) / 4294967296;
    };
  }

  const between = (next, low, high) => Math.round(low + next() * (high - low));

  function textLines(seed, count) {
    const next = shapeFor(seed);
    return Array.from({ length: count }, (_, k) => (k === count - 1 ? between(next, 38, 66) : between(next, 72, 98)));
  }

  function nextIndent(next, previous, k) {
    if (k === 1) return 1;
    const step = [-1, 0, 0, 1][Math.floor(next() * 4)];
    return Math.min(DEEPEST_INDENT, Math.max(0, previous + step));
  }

  function codeLines(seed, count) {
    const next = shapeFor(seed);
    const lines = [];
    for (let k = 0; k < count; k++) {
      const indent = k === 0 ? 0 : nextIndent(next, lines[k - 1].indent, k);
      lines.push({ indent, width: between(next, 20, 70 - indent * 4) });
    }
    return lines;
  }

  const Skeletons = { textLines, codeLines };
  if (typeof module === 'object' && module.exports) module.exports = Skeletons;
  else root.Skeletons = Skeletons;
})(typeof window !== 'undefined' ? window : globalThis);
