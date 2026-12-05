const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const Saving = require(path.join(__dirname, '..', 'assets', 'saving.js'));

const LONGEST_ID = 200;
const deepPath = 'cli/research-cli/tests/fixtures/legacy-arxiv-queue/'.repeat(4) + 'README.md';

test('a record is kept under its target, with every character the store would misread escaped', () => {
  assert.equal(Saving.idFor('passage:pacing-s1'), 'passage:pacing-s1');
  assert.equal(Saving.idFor('file:cli/a b.rs'), 'file:cli~2fa~20b.rs');
});

test('a target too long for the store is kept under a shortened id the store accepts', () => {
  const id = Saving.idFor(`commitfile:${'c'.repeat(40)}:${deepPath}`);

  assert.ok(id.length <= LONGEST_ID, id.length);
  assert.ok(id.startsWith('commitfile:ccc'));
});

test('two long targets that differ only at the end are kept apart', () => {
  const a = Saving.idFor(`lines:${deepPath}a.rs`), b = Saving.idFor(`lines:${deepPath}b.rs`);

  assert.notEqual(a, b);
});

test('a long target is kept under the same id every time', () => {
  assert.equal(Saving.idFor(`lines:${deepPath}`), Saving.idFor(`lines:${deepPath}`));
});

test('a store that is busy or unreachable is asked again, waiting longer each time', () => {
  const first = Saving.afterRefusal('unavailable', 0), second = Saving.afterRefusal('unavailable', 1);

  assert.equal(first.then, 'retry');
  assert.ok(second.inMs > first.inMs);
  assert.equal(Saving.afterRefusal(undefined, 0).then, 'retry');
});

test('waiting to ask again never grows past half a minute', () => {
  assert.equal(Saving.afterRefusal('unavailable', 20).inMs, 30000);
});

test('a record the store will never accept is set aside, and the others carry on saving', () => {
  assert.deepEqual(Saving.afterRefusal('invalid_argument', 0), { then: 'set-aside' });
});

test('only a refusal of permission makes the page read-only', () => {
  assert.deepEqual(Saving.afterRefusal('permission_denied', 0), { then: 'read-only' });
  assert.deepEqual(Saving.afterRefusal('unauthenticated', 0), { then: 'read-only' });
});
