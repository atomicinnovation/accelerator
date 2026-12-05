(function (root) {
  'use strict';

  const ADDED = 1, REMOVED = -1;

  function of(diff) {
    const arrivals = new Map(), departures = new Map();
    const byLine = (index, path) => index.get(path) || index.set(path, new Map()).get(path);
    Object.entries(diff || {}).forEach(([destination, file]) => (file.moves || []).forEach(move => {
      move.runs.forEach(([at, from, length]) => {
        for (let i = 0; i < length; i++) {
          byLine(arrivals, destination).set(at + i, { from: { path: move.from.path, line: from + i }, first: at + i === move.start });
          byLine(departures, move.from.path).set(from + i, { to: { path: destination, line: at + i } });
        }
      });
    }));
    function row(path, r) {
      if (r.t === ADDED) return arrivals.get(path)?.get(r.n) || null;
      if (r.t === REMOVED) return departures.get(path)?.get(r.o) || null;
      return null;
    }
    return { row };
  }

  const MovedLines = { of };
  if (typeof module === 'object' && module.exports) module.exports = MovedLines;
  else root.MovedLines = MovedLines;
})(typeof window !== 'undefined' ? window : globalThis);
