(function (root) {
  'use strict';

  const ROUTINE = 'routine', TESTS = 'tests', PRODUCTION = 'production';
  const SHORTEST_FOLD = 2;

  const sideOf = passage => passage.side || 'new';
  const partOf = passage => passage.part || PRODUCTION;
  const readsOnFrom = (before, passage) => sideOf(before) === sideOf(passage) && passage.start > before.end;
  const continues = (frame, before, passage) => frame.file === passage.file && frame.part === partOf(passage) && readsOnFrom(before, passage);

  const BULK = 'bulk';

  function numbersOn(spans, side) {
    return spans.filter(span => span.startsWith(side + ':')).flatMap(span => {
      const [first, last = first] = span.split(':')[1].split('-').map(Number);
      return [first, last];
    });
  }

  function extentOf(owns) {
    const side = numbersOn(owns, 'new').length ? 'new' : 'old', numbers = numbersOn(owns, side);
    return numbers.length ? { side, start: Math.min(...numbers), end: Math.max(...numbers) } : { side, start: null, end: null };
  }

  function legsOf(passage) {
    if (passage.weight !== BULK) return [passage];
    return Object.entries(passage.owns || {}).map(([file, owns]) => ({
      ...passage, file, ...extentOf(owns), owns,
      covers: (passage.covers || {})[file] || [], toRead: (passage.toRead || {})[file] || [],
    }));
  }

  function framesOf(passages) {
    const frames = [];
    let before = null;
    passages.forEach((passage, at) => legsOf(passage).forEach(leg => {
      const frame = frames[frames.length - 1];
      if (frame && continues(frame, before, leg)) {
        if (!frame.passages.includes(leg.id)) frame.passages.push(leg.id);
        frame.last = at;
      } else {
        frames.push({ file: leg.file, part: partOf(leg), passages: [leg.id], first: at, last: at });
      }
      before = leg;
    }));
    return frames;
  }

  function testsPartFrom(frames) {
    let from = frames.length;
    while (from > 0 && frames[from - 1].part === TESTS) from--;
    return from < frames.length ? from : -1;
  }

  const keyOf = row => (row.t === 1 ? 'new:' + row.n : row.t === -1 ? 'old:' + row.o : null);
  const isUnchanged = row => row.t === 0;

  function inRange(passage, row) {
    const line = sideOf(passage) === 'old' ? (row.t !== 1 && row.o) : (row.t !== -1 && row.n);
    return !!line && line >= passage.start && line <= passage.end;
  }

  function rowsHeldBy(rows, passage, ownerOf) {
    const held = [];
    rows.forEach((row, i) => {
      const key = keyOf(row);
      if ((key && ownerOf(key) === passage.id) || inRange(passage, row)) held.push(i);
    });
    return held.length ? { first: held[0], last: held[held.length - 1] } : null;
  }

  function contextFrom(rows, from, to, step, context) {
    let count = 0;
    for (let i = from; count < context && i >= Math.min(from, to) && i <= Math.max(from, to) && isUnchanged(rows[i]); i += step) count++;
    return count;
  }

  function stretchesOf(first, last, visible) {
    const stretches = [];
    for (let i = first; i <= last; i++) {
      const shown = visible.has(i), stretch = stretches[stretches.length - 1];
      if (stretch && stretch.shown === shown) stretch.last = i;
      else stretches.push({ shown, first: i, last: i });
    }
    return stretches;
  }

  function plainStretch(rows, first, last, { afterPassage, beforePassage, context, shown }) {
    if (first > last) return [];
    const visible = new Set();
    const reveal = (from, to) => { for (let i = Math.max(from, first); i <= Math.min(to, last); i++) visible.add(i); };
    if (afterPassage) reveal(first, first + contextFrom(rows, first, last, 1, context) - 1);
    if (beforePassage) reveal(last - contextFrom(rows, last, first, -1, context) + 1, last);
    if (shown) for (let i = first; i <= last; i++) if (shown(rows[i], i)) reveal(i - context, i + context);
    const tooShortToFold = ({ first: from, last: to }) => to - from + 1 < SHORTEST_FOLD && rows.slice(from, to + 1).every(isUnchanged);
    const segments = [];
    stretchesOf(first, last, visible).forEach(stretch => {
      const kind = stretch.shown || tooShortToFold(stretch) ? 'context' : 'fold';
      const before = segments[segments.length - 1];
      if (before && before.kind === 'context' && kind === 'context') before.last = stretch.last;
      else segments.push({ kind, first: stretch.first, last: stretch.last });
    });
    return segments;
  }

  function elsewhereRuns(rows, first, last, ownerOf, inFrame) {
    const runs = [];
    for (let i = first; i <= last; i++) {
      const owner = keyOf(rows[i]) && ownerOf(keyOf(rows[i]));
      if (!owner || inFrame.has(owner)) continue;
      let end = i;
      for (let k = i + 1; k <= last; k++) {
        const key = keyOf(rows[k]);
        if (!key && isUnchanged(rows[k])) continue;
        if (key && ownerOf(key) === owner) end = k;
        else break;
      }
      runs.push({ kind: 'elsewhere', id: owner, first: i, last: end });
      i = end;
    }
    return runs;
  }

  function between(rows, first, last, ownerOf, inFrame, ends) {
    const segments = [];
    let from = first;
    elsewhereRuns(rows, first, last, ownerOf, inFrame).forEach(run => {
      segments.push(...plainStretch(rows, from, run.first - 1, { ...ends, afterPassage: ends.afterPassage && from === first, beforePassage: false }), run);
      from = run.last + 1;
    });
    segments.push(...plainStretch(rows, from, last, { ...ends, afterPassage: ends.afterPassage && from === first }));
    return segments;
  }

  function segmentsOf(rows, passages, ownerOf, { context = 3, shown = null } = {}) {
    const inFrame = new Set(passages.map(passage => passage.id));
    const segments = [];
    let cursor = 0, afterPassage = false;
    passages.forEach(passage => {
      const held = rowsHeldBy(rows, passage, ownerOf);
      if (!held || held.last < cursor) {
        segments.push({ kind: 'passage', id: passage.id, first: cursor, last: cursor - 1 });
        return;
      }
      const first = Math.max(held.first, cursor);
      segments.push(...between(rows, cursor, first - 1, ownerOf, inFrame, { afterPassage, beforePassage: true, context, shown }));
      segments.push({ kind: 'passage', id: passage.id, first, last: held.last });
      cursor = held.last + 1;
      afterPassage = true;
    });
    segments.push(...between(rows, cursor, rows.length - 1, ownerOf, inFrame, { afterPassage, beforePassage: false, context, shown }));
    return segments;
  }

  const legOn = (passage, path) => legsOf(passage).find(leg => leg.file === path);

  function fileFrame(path, passages, rows = []) {
    const reading = passages.map((passage, at) => at).filter(at => legOn(passages[at], path));
    const placeOf = passage => {
      const row = rows.findIndex(each => inRange(passage, each));
      return row < 0 ? rows.length + passage.start : row;
    };
    const places = new Map(reading.map(at => [passages[at], placeOf(legOn(passages[at], path))]));
    const inFileOrder = [...places.keys()].sort((a, b) => places.get(a) - places.get(b));
    return {
      file: path, part: null, passages: inFileOrder.map(passage => passage.id),
      first: reading.length ? reading[0] : -1, last: reading.length ? reading[reading.length - 1] : -1,
    };
  }

  function routineRuns(passages) {
    const runs = [];
    let run = null;
    passages.forEach(passage => {
      if (passage.weight !== ROUTINE) { run = null; return; }
      if (!run) runs.push(run = []);
      run.push(passage.id);
    });
    return runs;
  }

  function stepFrom(order, id, by) {
    const next = order[order.indexOf(id) + by];
    return next === undefined ? null : next;
  }

  function keysOf(span) {
    const [side, range] = span.split(':');
    const [first, last = first] = range.split('-').map(Number);
    return Array.from({ length: last - first + 1 }, (_, k) => side + ':' + (first + k));
  }

  function ownersOf(passages) {
    const owners = {};
    passages.flatMap(legsOf).forEach(leg => (leg.owns || []).flatMap(keysOf).forEach(key => {
      (owners[leg.file] = owners[leg.file] || {})[key] = leg.id;
    }));
    return owners;
  }

  function bulkStretches(rows, first, last, toRead, { context = 3, shown = () => false } = {}) {
    return plainStretch(rows, first, last, { context, shown: row => toRead.has(keyOf(row)) || shown(row) })
      .map(stretch => (stretch.kind === 'fold' ? { ...stretch, kind: 'covered' } : stretch));
  }

  const passageAt = (owners, path, key) => (owners[path] && owners[path][key]) || null;

  const ReadingFrames = {
    framesOf, legsOf, legOn, testsPartFrom, fileFrame, segmentsOf, bulkStretches, routineRuns, stepFrom, ownersOf, passageAt, keyOf, keysOf,
  };
  if (typeof module === 'object' && module.exports) module.exports = ReadingFrames;
  else root.ReadingFrames = ReadingFrames;
})(typeof window !== 'undefined' ? window : globalThis);
