const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const TargetRenames = require(path.join(__dirname, '..', 'assets', 'target-renames.js'));

const RENAMES = { 'own:claims-1': 'finding:N-claims-1', 'own:claims-2': 'finding:N-claims-2', 'own:store-1': 'finding:N-store-1' };
const OLD = {
  target: 'own:claims-1', kind: 'finding', status: 'block', note: 'Stale.', head: 'abc', claimed: [], label: 'New observation in Claims', where: 'src/a.rs:2',
};

test('a verdict on a renamed target is copied to its new target, head and all', () => {
  assert.deepEqual(TargetRenames.pending([OLD], RENAMES), [{
    target: 'finding:N-claims-1', kind: 'finding', status: 'block', note: 'Stale.', head: 'abc', claimed: [],
    meta: { label: 'New observation in Claims', where: 'src/a.rs:2' },
  }]);
});

test('a note alone is copied too', () => {
  const noted = { target: 'own:claims-2', kind: 'finding', note: 'Ask.' };

  assert.deepEqual(TargetRenames.pending([noted], RENAMES).map(copy => [copy.target, copy.status, copy.note]), [['finding:N-claims-2', '', 'Ask.']]);
});

test('once the new target has a record nothing more is copied', () => {
  assert.deepEqual(TargetRenames.pending([OLD, { target: 'finding:N-claims-1', kind: 'finding', status: '' }], RENAMES), []);
});

test('a record with neither a verdict nor a note is not copied', () => {
  assert.deepEqual(TargetRenames.pending([{ target: 'own:store-1', kind: 'finding', status: '', note: '' }], RENAMES), []);
});

test('a rename whose old target has no record is ignored', () => {
  assert.deepEqual(TargetRenames.pending([], RENAMES), []);
  assert.deepEqual(TargetRenames.pending([OLD], undefined), []);
});

const COMMIT_RECORDS = [
  { target: 'commit:old1', kind: 'commit', status: 'ok' },
  { target: 'commitfile:old1:src/a.rs', kind: 'commitfile', status: 'issue', note: 'Look again.' },
  { target: 'lines:commit:old1:src/gone.rs', kind: 'lines', status: 'marked', lines: ['new:3'] },
  { target: 'commit:kept', kind: 'commit', status: 'ok' },
  { target: 'file:src/a.rs', kind: 'file', status: 'ok' },
];

test('a commit a rewrite gave a new SHA takes its verdict, its files\' verdicts and its line marks with it', () => {
  assert.deepEqual(TargetRenames.ofCommits(COMMIT_RECORDS, { old1: 'new1' }), {
    'commit:old1': 'commit:new1',
    'commitfile:old1:src/a.rs': 'commitfile:new1:src/a.rs',
    'lines:commit:old1:src/gone.rs': 'lines:commit:new1:src/gone.rs',
  });
});

test('no commit is renamed when no rewrite carried one over', () => {
  assert.deepEqual(TargetRenames.ofCommits(COMMIT_RECORDS, undefined), {});
});

test('a renamed record keeps its own kind, and a line mark its lines', () => {
  const copies = TargetRenames.pending(COMMIT_RECORDS, TargetRenames.ofCommits(COMMIT_RECORDS, { old1: 'new1' }));

  assert.deepEqual(copies.map(copy => [copy.target, copy.kind]), [
    ['commit:new1', 'commit'], ['commitfile:new1:src/a.rs', 'commitfile'], ['lines:commit:new1:src/gone.rs', 'lines'],
  ]);
  assert.deepEqual(copies[2].meta.lines, ['new:3']);
  assert.equal(copies[2].status, 'marked');
});

test('a stop verdict copied to its passage takes the kind passages are recorded under, head and claim kept', () => {
  const stop = { target: 'stop:claims-s1', kind: 'stop', status: 'ok', head: 'abc', claimed: ['new:2-3'] };

  assert.deepEqual(TargetRenames.pending([stop], { 'stop:claims-s1': 'passage:claims-s1' }), [{
    target: 'passage:claims-s1', kind: 'passage', status: 'ok', note: '', head: 'abc', claimed: ['new:2-3'], meta: {},
  }]);
});

test('a record whose target was renamed no longer stands, so it is counted once, under its new target', () => {
  const stop = { target: 'stop:claims-s1', kind: 'stop', status: 'ok', head: 'abc' };
  const passage = { target: 'passage:claims-s1', kind: 'passage', status: 'ok', head: 'abc' };
  const file = { target: 'file:src/a.rs', kind: 'file', status: 'ok' };

  assert.deepEqual(TargetRenames.current([stop, passage, file], { 'stop:claims-s1': 'passage:claims-s1' }), [passage, file]);
  assert.deepEqual(TargetRenames.current([file], undefined), [file]);
});

const STOP_RENAMES = { 'stop:claims-s1': 'passage:claims-s1' };

test('a stop verdict and its passage copy are read once, as given when the stop verdict was', () => {
  const stop = { target: 'stop:claims-s1', kind: 'stop', status: 'ok', claimed: ['new:2-3'], updatedAt: '2026-11-26T10:00:00.000Z' };
  const copy = { target: 'passage:claims-s1', kind: 'passage', status: 'ok', claimed: ['new:2-3'], updatedAt: '2026-11-28T09:00:00.000Z' };

  assert.deepEqual(TargetRenames.asGiven([stop, copy], STOP_RENAMES), [{ ...copy, updatedAt: stop.updatedAt }]);
});

test('a passage verdict given before any stop verdict keeps its own time', () => {
  const stop = { target: 'stop:claims-s1', kind: 'stop', status: 'ok', updatedAt: '2026-11-28T09:00:00.000Z' };
  const passage = { target: 'passage:claims-s1', kind: 'passage', status: 'issue', updatedAt: '2026-11-26T10:00:00.000Z' };

  assert.deepEqual(TargetRenames.asGiven([stop, passage], STOP_RENAMES), [passage]);
});

test('a stop verdict not yet copied is read under its passage', () => {
  const stop = { target: 'stop:claims-s1', kind: 'stop', status: 'ok', claimed: ['new:2-3'], updatedAt: '2026-11-26T10:00:00.000Z' };
  const file = { target: 'file:src/a.rs', kind: 'file', status: 'ok', updatedAt: '2026-11-26T10:05:00.000Z' };

  assert.deepEqual(TargetRenames.asGiven([stop, file], STOP_RENAMES), [
    file, { ...stop, target: 'passage:claims-s1', kind: 'passage' },
  ]);
  assert.deepEqual(TargetRenames.asGiven([file], undefined), [file]);
});
