(function (root) {
  'use strict';

  const VerdictMarks = typeof module === 'object' && module.exports ? require('./verdict-marks.js') : root.VerdictMarks;

  const BOOKKEEPING = new Set(['target', 'kind', 'status', 'note', 'head', 'claimed', 'updatedAt']);
  const metaOf = record => Object.fromEntries(Object.entries(record).filter(([key]) => !BOOKKEEPING.has(key)));

  const said = record => !!(record.status || record.note);
  const later = (one, other) => String(other.updatedAt || '') > String(one.updatedAt || '') ? other : one;

  function renamedByTarget(records, renames) {
    const byTarget = new Map((records || []).map(record => [record.target, record]));
    const renamed = new Map();
    Object.entries(renames || {}).forEach(([from, to]) => {
      const record = byTarget.get(from);
      if (record && said(record)) renamed.set(to, [...(renamed.get(to) || []), record]);
    });
    return [...renamed].map(([to, olds]) => ({ to, olds, standing: byTarget.get(to), latest: olds.reduce(later) }));
  }

  function pending(records, renames) {
    return renamedByTarget(records, renames)
      .filter(({ standing }) => !standing)
      .map(({ to, latest: record }) => ({
        target: to, kind: VerdictMarks.kindRecordedUnder(to) || record.kind || 'finding', status: record.status || '', note: record.note || '',
        head: record.head, claimed: record.claimed, meta: metaOf(record),
      }));
  }

  function conflicts(records, renames) {
    return renamedByTarget(records, renames).flatMap(({ to, olds, standing, latest }) => {
      const held = standing || latest;
      return olds
        .filter(old => old !== held)
        .filter(old => (old.status || '') !== (held.status || '') || (old.note && old.note !== (held.note || '')))
        .map(old => ({ from: old.target, to, status: old.status || '', note: old.note || '', updatedAt: old.updatedAt }));
    });
  }

  const current = (records, renames) => (records || []).filter(record => !(record.target in (renames || {})));

  const givenBefore = (record, other) => Date.parse(record.updatedAt) < Date.parse(other.updatedAt);

  function asGiven(records, renames) {
    const renamedTo = new Map();
    (records || []).filter(record => record.target in (renames || {})).forEach(record => {
      const to = renames[record.target], held = renamedTo.get(to);
      renamedTo.set(to, held ? later(held, record) : record);
    });
    const standing = current(records, renames);
    const copied = new Set(standing.map(record => record.target));
    const timed = standing.map(record => {
      const original = renamedTo.get(record.target);
      return original && givenBefore(original, record) ? { ...record, updatedAt: original.updatedAt } : record;
    });
    const uncopied = [...renamedTo].filter(([to]) => !copied.has(to))
      .map(([to, record]) => ({ ...record, target: to, kind: VerdictMarks.kindRecordedUnder(to) || record.kind }));
    return [...timed, ...uncopied];
  }

  const COMMIT_TARGETS = ['commit:', 'commitfile:', 'lines:commit:'];

  function ofCommits(records, commitRenames) {
    const renames = {};
    for (const { target } of records || []) {
      const prefix = COMMIT_TARGETS.find(each => target.startsWith(each));
      if (!prefix) continue;
      const rest = target.slice(prefix.length), at = rest.indexOf(':');
      const sha = at < 0 ? rest : rest.slice(0, at), path = at < 0 ? '' : rest.slice(at);
      const now = (commitRenames || {})[sha];
      if (now) renames[target] = prefix + now + path;
    }
    return renames;
  }

  const TargetRenames = { pending, conflicts, current, asGiven, ofCommits };
  if (typeof module === 'object' && module.exports) module.exports = TargetRenames;
  else root.TargetRenames = TargetRenames;
})(typeof window !== 'undefined' ? window : globalThis);
