const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const PeekPlacement = require(path.join(__dirname, '..', 'assets', 'peek-placement.js'));

const MARGIN = 12;
const screen = { width: 1440, height: 1000, top: 60 };
const linkAt = (top, left = 200, height = 20, width = 120) => ({ top, bottom: top + height, left, right: left + width });
const card = (height, width = 560) => ({ width, height });
const place = (link, size, over = {}) => PeekPlacement.place({ link, card: size, screen: { ...screen, ...over }, margin: MARGIN });

const visibleWhole = (spot, size, within = screen) => spot.maxHeight === undefined
  && spot.top >= within.top && spot.top + size.height <= within.height;
const overlaps = (spot, size, link) => !(spot.top + (spot.maxHeight ?? size.height) <= link.top
  || spot.top >= link.bottom || spot.left + size.width <= link.left || spot.left >= link.right);

test('a card that fits below its link opens just below it', () => {
  const link = linkAt(200);
  const spot = place(link, card(300));
  assert.equal(spot.top, link.bottom + MARGIN);
  assert.equal(spot.maxHeight, undefined);
});

test('a card with no room below but room above opens just above its link', () => {
  const link = linkAt(800);
  const spot = place(link, card(400));
  assert.equal(spot.top, link.top - MARGIN - 400);
  assert.equal(spot.maxHeight, undefined);
});

test('a card too tall for either side opens beside its link, whole, when the screen holds it', () => {
  const link = linkAt(500);
  const size = card(800);
  const spot = place(link, size);
  assert.ok(visibleWhole(spot, size), JSON.stringify(spot));
  assert.ok(!overlaps(spot, size, link), JSON.stringify(spot));
});

test('beside its link, a card prefers the side with room for its width', () => {
  const nearTheRight = linkAt(500, 1100);
  const size = card(800);
  const spot = place(nearTheRight, size);
  assert.ok(spot.left + size.width <= nearTheRight.left - MARGIN + 1, JSON.stringify(spot));
});

test('with no room beside its link either, a card still opens whole, over the page', () => {
  const narrow = { width: 700 };
  const link = linkAt(500, 100, 20, 500);
  const size = card(800, 560);
  const spot = place(link, size, narrow);
  assert.ok(visibleWhole(spot, size), JSON.stringify(spot));
  assert.ok(spot.left >= MARGIN && spot.left + size.width <= narrow.width - MARGIN);
});

test('a card of a fractional height that opens whole is held to no height', () => {
  for (const at of [200, 800, 500]) assert.equal(place(linkAt(at), card(300.4)).maxHeight, undefined);
});

test('only a card taller than the whole screen scrolls, filling the screen below the top bar', () => {
  const link = linkAt(500);
  const spot = place(link, card(1200));
  assert.equal(spot.top, screen.top + MARGIN);
  assert.equal(spot.maxHeight, screen.height - screen.top - 2 * MARGIN);
});

test('a card below or above its link starts at the link and stays on the screen', () => {
  const nearTheRightEdge = linkAt(200, 1300);
  const spot = place(nearTheRightEdge, card(300));
  assert.equal(spot.left, screen.width - 560 - MARGIN);
  assert.equal(place(linkAt(200, 2), card(300)).left, MARGIN);
  assert.equal(place(linkAt(200, 400), card(300)).left, 400);
});
