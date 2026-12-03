(function (root) {
  'use strict';

  const clamp = (value, low, high) => Math.min(Math.max(value, low), high);

  function place({ link, card, screen, margin }) {
    const ceiling = screen.top + margin, floor = screen.height - margin;
    const below = floor - (link.bottom + margin), above = (link.top - margin) - ceiling;
    const alongTheLink = clamp(link.left, margin, screen.width - card.width - margin);
    const whole = { maxHeight: card.height };

    if (card.height <= below) return { ...whole, top: link.bottom + margin, left: alongTheLink };
    if (card.height <= above) return { ...whole, top: link.top - margin - card.height, left: alongTheLink };

    const screenHeight = floor - ceiling;
    if (card.height > screenHeight) return { top: ceiling, left: alongTheLink, maxHeight: screenHeight };

    const level = clamp((link.top + link.bottom - card.height) / 2, ceiling, floor - card.height);
    const toTheRight = link.right + margin, toTheLeft = link.left - margin - card.width;
    if (toTheRight + card.width <= screen.width - margin) return { ...whole, top: level, left: toTheRight };
    if (toTheLeft >= margin) return { ...whole, top: level, left: toTheLeft };
    return { ...whole, top: clamp(link.bottom + margin, ceiling, floor - card.height), left: alongTheLink };
  }

  const PeekPlacement = { place };
  if (typeof module === 'object' && module.exports) module.exports = PeekPlacement;
  else root.PeekPlacement = PeekPlacement;
})(typeof window !== 'undefined' ? window : globalThis);
