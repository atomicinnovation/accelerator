(function (root) {
  'use strict';

  const ROUTINE = 'routine', TESTS = 'tests', PRODUCTION = 'production';
  const SHORTEST_FOLD = 2;

  const sideOf = passage => passage.side || 'new';
  const partOf = passage => passage.part || PRODUCTION;
  const readsOnFrom = (before, passage) => sideOf(before) !== sideOf(passage) || passage.start > before.end;
  const continues = (frame, before, passage) => frame.file === passage.file && frame.part === partOf(passage) && readsOnFrom(before, passage);

  function framesOf(passages) {
    const frames = [];
    passages.forEach((passage, at) => {
      const frame = frames[frames.length - 1];
      if (frame && continues(frame, passages[at - 1], passage)) {
        frame.passages.push(passage.id);
        frame.last = at;
      } else {
        frames.push({ file: passage.file, part: partOf(passage), passages: [passage.id], first: at, last: at });
      }
    });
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

  function plainStretch(rows, first, last, { afterPassage, beforePassage, context }) {
    if (first > last) return [];
    const lead = afterPassage ? contextFrom(rows, first, last, 1, context) : 0;
    const trail = beforePassage ? contextFrom(rows, last, first, -1, context) : 0;
    const middle = { first: first + lead, last: last - trail };
    const length = middle.last - middle.first + 1;
    const tooShortToFold = length < SHORTEST_FOLD && rows.slice(middle.first, middle.last + 1).every(isUnchanged);
    if (tooShortToFold) return [{ kind: 'context', first, last }];
    return [
      ...(lead ? [{ kind: 'context', first, last: first + lead - 1 }] : []),
      { kind: 'fold', ...middle },
      ...(trail ? [{ kind: 'context', first: last - trail + 1, last }] : []),
    ];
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

  function segmentsOf(rows, passages, ownerOf, { context = 3 } = {}) {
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
      segments.push(...between(rows, cursor, first - 1, ownerOf, inFrame, { afterPassage, beforePassage: true, context }));
      segments.push({ kind: 'passage', id: passage.id, first, last: held.last });
      cursor = held.last + 1;
      afterPassage = true;
    });
    segments.push(...between(rows, cursor, rows.length - 1, ownerOf, inFrame, { afterPassage, beforePassage: false, context }));
    return segments;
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
    passages.forEach(passage => (passage.owns || []).flatMap(keysOf).forEach(key => {
      (owners[passage.file] = owners[passage.file] || {})[key] = passage.id;
    }));
    return owners;
  }

  const passageAt = (owners, path, key) => (owners[path] && owners[path][key]) || null;

  const ReadingFrames = {
    framesOf, testsPartFrom, segmentsOf, routineRuns, stepFrom, ownersOf, passageAt, keyOf,
  };
  if (typeof module === 'object' && module.exports) module.exports = ReadingFrames;
  else root.ReadingFrames = ReadingFrames;
})(typeof window !== 'undefined' ? window : globalThis);
