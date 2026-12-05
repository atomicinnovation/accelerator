(function (root) {
  'use strict';

  const VerdictMarks = typeof module === 'object' && module.exports ? require('./verdict-marks.js') : root.VerdictMarks;

  const OUTCOMES = {
    addressed: { said: 'Addressed', tone: 'ok' },
    partly: { said: 'Partly addressed', tone: 'warn' },
    open: { said: 'Still open', tone: 'bad' },
  };
  const CONCERNED = new Set(['warn', 'bad']);
  const DECIDED_AGAIN = new Set(['decision']);
  const NOT_RAISED = new Set(['lines']);

  function raised(record) {
    if (DECIDED_AGAIN.has(record.target) || NOT_RAISED.has(record.kind)) return false;
    if (record.note) return true;
    const chosen = ((VerdictMarks.KINDS[record.kind] || {}).opts || []).find(([value]) => value === record.status);
    return !!chosen && CONCERNED.has(chosen[2]);
  }

  const standing = (rechecks, head) => Object.fromEntries((rechecks || []).filter(recheck => recheck.head === head).map(recheck => [recheck.target, recheck]));

  function summary(records, rechecks, head) {
    const found = standing(rechecks, head);
    const sorted = { addressed: [], partly: [], open: [], unchecked: [] };
    for (const record of records || []) {
      if (!raised(record) || !record.head || record.head === head) continue;
      const recheck = found[record.target];
      sorted[recheck && OUTCOMES[recheck.outcome] ? recheck.outcome : 'unchecked'].push(record.target);
    }
    return sorted;
  }

  const Rechecks = { OUTCOMES, raised, standing, summary };
  if (typeof module === 'object' && module.exports) module.exports = Rechecks;
  else root.Rechecks = Rechecks;
})(typeof window !== 'undefined' ? window : globalThis);
