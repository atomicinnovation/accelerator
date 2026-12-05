const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const Rechecks = require(path.join(__dirname, '..', 'assets', 'rechecks.js'));

const EARLIER = 'h1', NOW = 'h2';
const record = (target, kind, status, extra = {}) => ({ target, kind, status, note: '', head: EARLIER, ...extra });

test('what the reviewer raised is every concern, question or issue, and every note', () => {
  assert.equal(Rechecks.raised(record('finding:R1-01', 'finding', 'fix-now')), true);
  assert.equal(Rechecks.raised(record('finding:R1-02', 'finding', 'block')), true);
  assert.equal(Rechecks.raised(record('design:d1', 'design', 'question')), true);
  assert.equal(Rechecks.raised(record('file:a.rs', 'file', 'issue')), true);
  assert.equal(Rechecks.raised(record('passage:s1', 'passage', 'ok', { note: 'Check the bound.' })), true);
});

test('agreement, a follow-up, a rejection and the overall verdict raise nothing to re-check', () => {
  assert.equal(Rechecks.raised(record('design:d1', 'design', 'agree')), false);
  assert.equal(Rechecks.raised(record('finding:R1-03', 'finding', 'follow-up')), false);
  assert.equal(Rechecks.raised(record('finding:R1-04', 'finding', 'reject')), false);
  assert.equal(Rechecks.raised(record('decision', 'decision', 'request-changes', { note: 'Not yet.' })), false);
  assert.equal(Rechecks.raised(record('lines:a.rs', 'lines', 'marked')), false);
});

const RECORDS = [
  record('finding:R1-01', 'finding', 'fix-now'),
  record('finding:R1-02', 'finding', 'block'),
  record('design:d1', 'design', 'question'),
  record('file:a.rs', 'file', 'issue'),
  record('passage:s9', 'passage', 'issue', { head: NOW }),
  record('design:d2', 'design', 'agree'),
];
const RECHECKS = [
  { target: 'finding:R1-01', outcome: 'addressed', said: 'Now bounded.', head: NOW },
  { target: 'finding:R1-02', outcome: 'open', said: 'Unchanged.', head: NOW },
  { target: 'design:d1', outcome: 'partly', said: 'Renamed, not split.', head: NOW },
  { target: 'file:a.rs', outcome: 'addressed', said: 'Fixed.', head: EARLIER },
];

test('a re-check counts only at the head it was made at', () => {
  assert.deepEqual(Object.keys(Rechecks.standing(RECHECKS, NOW)), ['finding:R1-01', 'finding:R1-02', 'design:d1']);
});

test('what was raised before the pull request moved is sorted by what its re-check found', () => {
  assert.deepEqual(Rechecks.summary(RECORDS, RECHECKS, NOW), {
    addressed: ['finding:R1-01'],
    partly: ['design:d1'],
    open: ['finding:R1-02'],
    unchecked: ['file:a.rs'],
  });
});

test('what was raised since the pull request last moved is not yet due a re-check', () => {
  assert.ok(!Object.values(Rechecks.summary(RECORDS, RECHECKS, NOW)).flat().includes('passage:s9'));
});

test('with nothing raised there is nothing to summarise', () => {
  assert.deepEqual(Rechecks.summary([], [], NOW), { addressed: [], partly: [], open: [], unchecked: [] });
});

test('each outcome is named and toned for the page', () => {
  assert.deepEqual(Rechecks.OUTCOMES.addressed, { said: 'Addressed', tone: 'ok' });
  assert.deepEqual(Rechecks.OUTCOMES.partly, { said: 'Partly addressed', tone: 'warn' });
  assert.deepEqual(Rechecks.OUTCOMES.open, { said: 'Still open', tone: 'bad' });
});
