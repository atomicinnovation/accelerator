(function (root) {
  'use strict';

  const VerdictMarks = typeof module === 'object' && module.exports ? require('./verdict-marks.js') : root.VerdictMarks;

  const BOOKKEEPING = new Set(['target', 'kind', 'status', 'note', 'head', 'claimed', 'updatedAt']);
  const metaOf = record => Object.fromEntries(Object.entries(record).filter(([key]) => !BOOKKEEPING.has(key)));

  function pending(records, renames) {
    const byTarget = new Map((records || []).map(record => [record.target, record]));
    return Object.entries(renames || {})
      .filter(([from, to]) => byTarget.has(from) && !byTarget.has(to))
      .map(([from, to]) => [byTarget.get(from), to])
      .filter(([record]) => record.status || record.note)
      .map(([record, to]) => ({
        target: to, kind: VerdictMarks.kindRecordedUnder(to) || record.kind || 'finding', status: record.status || '', note: record.note || '',
        head: record.head, claimed: record.claimed, meta: metaOf(record),
      }));
  }

  const current = (records, renames) => (records || []).filter(record => !(record.target in (renames || {})));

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

  const TargetRenames = { pending, current, ofCommits };
  if (typeof module === 'object' && module.exports) module.exports = TargetRenames;
  else root.TargetRenames = TargetRenames;
})(typeof window !== 'undefined' ? window : globalThis);
