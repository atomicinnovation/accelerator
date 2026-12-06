(function (root) {
  'use strict';

  const KINDS = {
    decision: { label: 'Verdict', opts: [['approve', 'Approve', 'ok'], ['request-changes', 'Request changes', 'bad'], ['comment', 'Comment', 'warn']] },
    design: { label: 'Design decision', open: 'No verdict yet', opts: [['agree', 'Agree', 'ok'], ['question', 'Question', 'warn'], ['disagree', 'Disagree', 'bad']] },
    chapter: { label: 'Sign-off', open: 'Not signed off', opts: [['understood', 'Signed off', 'ok'], ['concerns', 'Concerns', 'warn'], ['blocking', 'Blocking', 'bad']] },
    passage: { label: 'Passage', open: 'Not read yet', opts: [['ok', 'Read', 'ok'], ['question', 'Question', 'warn'], ['issue', 'Issue', 'bad']] },
    bulk: { label: 'Bulk region', open: 'Not confirmed', opts: [['ok', 'Confirmed', 'ok'], ['question', 'Question', 'warn'], ['issue', 'Issue', 'bad']] },
    invariant: { label: 'Invariant', open: 'No verdict yet', opts: [['ok', 'Holds', 'ok'], ['question', 'Unsure', 'warn'], ['issue', 'Broken', 'bad']] },
    ledger: { label: 'Removal site', open: 'Not checked', opts: [['ok', 'Safe', 'ok'], ['question', 'Unsure', 'warn'], ['issue', 'Unsafe', 'bad']] },
    finding: { label: 'Triage', open: 'Not triaged', opts: [['block', 'Block merge', 'bad'], ['fix-now', 'Fix in PR', 'warn'], ['follow-up', 'Follow-up', 'info'], ['reject', 'Reject', 'none']] },
    file: { label: 'File', opts: [['ok', 'Reviewed', 'ok'], ['skip', 'Skimmed', 'none'], ['issue', 'Issue', 'bad']] },
    commit: { label: 'Commit', opts: [['ok', 'Reviewed', 'ok'], ['skip', 'Skimmed', 'none'], ['issue', 'Issue', 'bad']] },
    commitfile: { label: 'File in commit', opts: [['ok', 'Reviewed', 'ok'], ['skip', 'Skimmed', 'none'], ['issue', 'Issue', 'bad']] },
  };

  const LINKED = {
    decision: ['design', 'design'],
    invariant: ['inv', 'invariant'],
    passage: ['passage', 'passage'],
    chapter: ['chapter', 'chapter'],
    finding: ['finding', 'finding'],
    ledger: ['ledger', 'ledger'],
  };
  const KIND_RECORDED_UNDER = Object.fromEntries(Object.values(LINKED));

  const GLYPHS = { open: '', ok: '✓', warn: '?', bad: '✕', info: '↻', none: '–' };

  function targetOf(itemKind, id) {
    const linked = LINKED[itemKind];
    return linked ? `${linked[0]}:${id}` : null;
  }

  function kindRecordedUnder(target) {
    const at = String(target || '').indexOf(':');
    return at < 0 ? null : KIND_RECORDED_UNDER[target.slice(0, at)] || null;
  }

  function of(target, record, readElsewhere = []) {
    const recordedUnder = kindRecordedUnder(target);
    if (!recordedUnder) return null;
    const kind = KINDS[(record || {}).kind] || KINDS[recordedUnder];
    const chosen = kind.opts.find(([value]) => value === (record || {}).status);
    if (chosen) return { target, tone: chosen[2], said: chosen[1] };
    if (readElsewhere.length) return { target, tone: 'ok', said: `Read via ${readElsewhere.join(', ')}` };
    return { target, tone: 'open', said: kind.open };
  }

  const glyphOf = tone => GLYPHS[tone];

  const givenEarlier = (record, head) => !!(record && record.head && head && record.head !== head);
  const needsRecording = (record, status, head) => ((record || {}).status || '') !== status || (!!status && givenEarlier(record, head));
  const judgedBeforeRevision = (record, seen) => !!(record && record.seen && seen && record.seen !== seen);
  const afterPress = (record, value, head, seen) => ((record || {}).status === value && !givenEarlier(record, head) && !judgedBeforeRevision(record, seen) ? '' : value);

  const VerdictMarks = { KINDS, targetOf, kindRecordedUnder, of, glyphOf, needsRecording, afterPress };
  if (typeof module === 'object' && module.exports) module.exports = VerdictMarks;
  else root.VerdictMarks = VerdictMarks;
})(typeof window !== 'undefined' ? window : globalThis);
