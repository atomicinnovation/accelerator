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

  function remember(storage, deck, { hash, entry, scrollY, at }) {
    const place = read(storage, deck) || { positions: {} };
    place.positions[entry] = scrollY;
    if (hash) Object.assign(place, { hash, scrollY });
    if (at) place.savedAt = at;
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

  function lastSavedAt(storage, deck) {
    const place = read(storage, deck);
    return place && Number.isFinite(place.savedAt) ? place.savedAt : null;
  }

  const VIEW_TOP = 'top';

  function anchoredAt(anchors, { scrollY, readingLine }) {
    const anchor = anchors.filter(each => each.top <= readingLine)
      .reduce((nearest, each) => (!nearest || each.top >= nearest.top ? each : nearest), null);
    return anchor ? { anchor: anchor.id, offset: scrollY - anchor.top } : { anchor: VIEW_TOP, offset: scrollY };
  }

  function scrollFor(place, topOf) {
    const top = place.anchor === VIEW_TOP ? 0 : place.anchor ? topOf(place.anchor) : null;
    return top === null || top === undefined ? place.scrollY : Math.max(0, top + place.offset);
  }

  const unseen = place => !place.anchor && !(place.scrollY > 0);

  function supersedes(place, stored) {
    const seenAt = Date.parse(place.savedAt);
    if (!Number.isFinite(seenAt)) return false;
    return !stored || unseen(stored) || !(Date.parse(stored.savedAt) >= seenAt);
  }

  const SAME_READING_MS = 5000;

  function resumed(kept, { hash, savedHere, routes }) {
    if (!kept || unseen(kept) || !kept.hash || !routes.includes(viewOf(kept.hash))) return null;
    const keptAt = Date.parse(kept.savedAt);
    if (!Number.isFinite(keptAt)) return null;
    if (savedHere !== null && savedHere !== undefined && savedHere - keptAt > SAME_READING_MS) return null;
    if (hash && !reopenedAt(hash, kept)) return null;
    return kept;
  }

  const PlaceMemory = { remember, recall, keyOf, lastSavedAt, VIEW_TOP, anchoredAt, scrollFor, unseen, supersedes, resumed };
  if (typeof module === 'object' && module.exports) module.exports = PlaceMemory;
  else root.PlaceMemory = PlaceMemory;
})(typeof window !== 'undefined' ? window : globalThis);
