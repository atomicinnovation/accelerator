(function (root) {
  'use strict';

  const IDLE_MS = 2 * 60 * 1000;
  const MIN_SPAN_MS = 5000;
  const WRITE_EVERY_MS = 30000;
  const DOC_LIMIT_BYTES = 200 * 1024;
  const ACTIVITY_DOC_BUDGET = 1000;
  const TRY_LATER = new Set(['unavailable', 'resource_exhausted']);
  const WRITE_AT_ONCE = new Set(['hidden', 'close']);
  const UNMARKABLE = ['peek:', 'ask:'];

  const started = at => ({ open: null, countedTo: at, lastInputAt: at, visible: true, spans: [] });

  function credited(state, at) {
    const { open } = state;
    if (!open || !state.visible) return { ...state, countedTo: at };
    const activeUntil = Math.min(at, state.lastInputAt + IDLE_MS);
    const gained = Math.max(0, activeUntil - state.countedTo);
    return { ...state, countedTo: at, open: { ...open, activeMs: open.activeMs + gained } };
  }

  const kept = open => open && open.activeMs >= MIN_SPAN_MS;

  function closed(state) {
    return { ...state, open: null, spans: kept(state.open) ? [...state.spans, state.open] : state.spans };
  }

  const sameItem = (open, event) => !!open && open.route === event.route && open.item === event.item;

  function next(state, event) {
    const now = credited(state, event.at);
    switch (event.type) {
      case 'open': {
        const touched = { ...now, lastInputAt: event.at };
        if (sameItem(now.open, event)) return touched;
        return {
          ...closed(touched),
          open: { route: event.route, item: event.item ?? null, from: new Date(event.at).toISOString(), activeMs: 0 },
        };
      }
      case 'input': return { ...now, lastInputAt: event.at };
      case 'hidden': return { ...now, visible: false };
      case 'visible': return { ...now, visible: true, lastInputAt: event.at };
      case 'close': return closed(now);
      default: return now;
    }
  }

  function spansSoFar(state, at) {
    const now = credited(state, at);
    return kept(now.open) ? [...now.spans, now.open] : now.spans;
  }

  function whenToWrite(lastWriteAt, now, reason) {
    if (WRITE_AT_ONCE.has(reason)) return { now: true };
    const due = lastWriteAt + WRITE_EVERY_MS;
    return now >= due ? { now: true } : { inMs: due - now };
  }

  const visitId = (now, random) => `${new Date(now).toISOString()}~${Math.floor(random * 36 ** 6).toString(36)}`;

  const bytesOf = value => new TextEncoder().encode(JSON.stringify(value)).length;

  function documentsFor(visit, spans, head) {
    const emptyBytes = bytesOf({ visit, head, spans: [] });
    const documents = [];
    let current = null, bytes = 0;
    for (const span of spans) {
      const spanBytes = bytesOf(span) + 1;
      if (!current || bytes + spanBytes > DOC_LIMIT_BYTES) {
        const id = documents.length ? `${visit}-${documents.length + 1}` : visit;
        current = { id, body: { visit, head, spans: [] } };
        documents.push(current);
        bytes = emptyBytes;
      }
      current.body.spans.push(span);
      bytes += spanBytes;
    }
    return documents;
  }

  const hasRoom = documentsHeld => documentsHeld < ACTIVITY_DOC_BUDGET;
  const afterRefusal = code => (TRY_LATER.has(code) ? 'try-later' : 'stop');

  const bodyOf = held => (held && held.data) || held || {};
  const visitsOf = documents => (documents || []).filter(held => held && Array.isArray(bodyOf(held).spans));

  function dwell(documents) {
    const spans = visitsOf(documents).flatMap(each => bodyOf(each).spans);
    const summed = key => spans.reduce((totals, span) => {
      const at = span[key];
      if (at !== null && at !== undefined) totals[at] = (totals[at] || 0) + span.activeMs;
      return totals;
    }, {});
    return {
      activeMs: spans.reduce((ms, span) => ms + span.activeMs, 0),
      byRoute: summed('route'),
      byItem: summed('item'),
      spans,
    };
  }

  function pathsReadAs(item) {
    const [prefix, ...rest] = item.split(':');
    if (prefix === 'file') return [rest.join(':')];
    if (prefix === 'commitfile') {
      const [sha, ...filePath] = rest;
      return [filePath.join(':'), `commit:${sha}:${filePath.join(':')}`];
    }
    return [];
  }

  function openedNotMarked(itemDwell, records, renames) {
    const byTarget = new Map((records || []).map(record => [record.target, record]));
    const alsoKnownAs = target => [target, (renames || {})[target],
      ...Object.entries(renames || {}).filter(([, to]) => to === target).map(([from]) => from)].filter(Boolean);
    const given = target => alsoKnownAs(target).some(each => (byTarget.get(each) || {}).status);
    const linesRead = item => pathsReadAs(item).some(each => ((byTarget.get(`lines:${each}`) || {}).lines || []).length);
    return Object.entries(itemDwell || {})
      .filter(([item]) => !UNMARKABLE.some(prefix => item.startsWith(prefix)) && !given(item) && !linesRead(item))
      .map(([item, activeMs]) => ({ item, activeMs }))
      .sort((a, b) => b.activeMs - a.activeMs || (a.item < b.item ? -1 : 1));
  }

  const ReviewActivity = {
    started, next, spansSoFar, whenToWrite, visitId, documentsFor, hasRoom, afterRefusal, visitsOf, dwell, openedNotMarked,
    IDLE_MS, MIN_SPAN_MS, WRITE_EVERY_MS, DOC_LIMIT_BYTES, ACTIVITY_DOC_BUDGET,
  };
  if (typeof module === 'object' && module.exports) module.exports = ReviewActivity;
  else root.ReviewActivity = ReviewActivity;
})(typeof window !== 'undefined' ? window : globalThis);
