(function (root) {
  'use strict';

  const LONGEST_ID = 200;
  const DIGEST_MARK = '~h';
  const FIRST_WAIT_MS = 500, LONGEST_WAIT_MS = 30000;
  const NEVER_ACCEPTED = new Set(['invalid_argument', 'failed_precondition', 'out_of_range']);
  const NOT_ALLOWED = new Set(['permission_denied', 'unauthenticated']);

  const escaped = target => target.replace(/[^A-Za-z0-9_.~:@+-]/g, c => '~' + c.charCodeAt(0).toString(16).padStart(2, '0'));

  function fnv1a(text, seed) {
    let hash = seed >>> 0;
    for (let i = 0; i < text.length; i++) hash = Math.imul(hash ^ text.charCodeAt(i), 16777619) >>> 0;
    return hash.toString(16).padStart(8, '0');
  }
  const digestOf = text => fnv1a(text, 2166136261) + fnv1a(text, 3735928559);

  function idFor(target) {
    const id = escaped(target);
    if (id.length <= LONGEST_ID) return id;
    const digest = DIGEST_MARK + digestOf(target);
    return id.slice(0, LONGEST_ID - digest.length) + digest;
  }

  function afterRefusal(code, attempts) {
    if (NOT_ALLOWED.has(code)) return { then: 'read-only' };
    if (NEVER_ACCEPTED.has(code)) return { then: 'set-aside' };
    return { then: 'retry', inMs: Math.min(LONGEST_WAIT_MS, FIRST_WAIT_MS * 2 ** attempts) };
  }

  const journal = (pending, setAside) => Object.fromEntries([...setAside, ...pending]);

  const newerThan = (record, stored) => !stored || String(record.updatedAt || '') > String(stored.updatedAt || '');
  const toReplay = (journalled, stored) => Object.entries(journalled || {})
    .filter(([key, record]) => record && typeof record === 'object' && newerThan(record, stored.get(key)))
    .map(([, record]) => record);

  const Saving = { idFor, afterRefusal, journal, toReplay };
  if (typeof module === 'object' && module.exports) module.exports = Saving;
  else root.Saving = Saving;
})(typeof window !== 'undefined' ? window : globalThis);
