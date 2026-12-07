(function (root) {
  'use strict';

  const LANDING_VIEW = '#overview';

  const keyOf = deck => `${deck}:place`;
  const viewOf = hash => String(hash).replace(/^#/, '').split('/')[0];

  function read(storage, deck) {
    try {
      const place = JSON.parse(storage.getItem(keyOf(deck)));
      return place && typeof place === 'object' ? { positions: {}, ...place } : null;
    } catch (e) { return null; }
  }

  function remember(storage, deck, { hash, entry, scrollY }) {
    const place = read(storage, deck) || { positions: {} };
    place.positions[entry] = scrollY;
    if (hash) Object.assign(place, { hash, scrollY });
    try { storage.setItem(keyOf(deck), JSON.stringify(place)); } catch (e) { /* storage unavailable */ }
  }

  const reopenedAt = (hash, place) => !!place.hash
    && (hash === place.hash || hash === '#' + viewOf(place.hash));

  function recall(storage, deck, { hash, entry, routes }) {
    const place = read(storage, deck);
    if (!place) return null;
    if (hash && entry !== null) return entry in place.positions ? { hash, scrollY: place.positions[entry] } : null;
    if (hash && !reopenedAt(hash, place)) return null;
    if (!place.hash) return null;
    if (!routes.includes(viewOf(place.hash))) return { hash: LANDING_VIEW, scrollY: null };
    return { hash: place.hash, scrollY: place.scrollY ?? null };
  }

  const PlaceMemory = { remember, recall, keyOf };
  if (typeof module === 'object' && module.exports) module.exports = PlaceMemory;
  else root.PlaceMemory = PlaceMemory;
})(typeof window !== 'undefined' ? window : globalThis);
