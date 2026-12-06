const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const TestPins = require(path.join(__dirname, '..', 'assets', 'test-pins.js'));

const testPassage = (id, pins, fields = {}) => ({ id, part: 'tests', file: 'tests/store.rs', pins, ...fields });
const DISK = {
  id: 'disk',
  decisions: [{ id: 'd-sync', decision: 'Sync after every write', pinnedIn: [] }],
  abstractions: [{ id: 'a-disk', name: 'Disk', pinnedIn: ['disk-t2'] }],
  invariants: [
    { id: 'disk-i1', text: 'A store syncs after it writes.', pinnedIn: ['disk-t1', 'disk-t3'] },
    { id: 'disk-i2', text: 'A record ends in its checksum.', pinnedIn: [] },
    { id: 'disk-i3', text: 'A store never writes twice.', pinnedIn: [], pinnedBy: ['tests/store.rs::writes_once'] },
  ],
  risks: [{ id: 'disk-r1', level: 'high', text: 'A crash loses a record.', pinnedIn: [] }, { level: 'low', text: 'Unnamed.' }],
  passages: [
    { id: 'disk-p1', part: 'production', file: 'src/store.rs', carries: ['d-port'] },
    testPassage('disk-t1', ['disk-i1']),
    testPassage('disk-t2', ['a-disk', 'd-port']),
    testPassage('disk-t3', ['disk-i1', 'ac-2']),
  ],
};
const CONTENT = {
  design: { decisions: [{ id: 'd-port', decision: 'Reach the disk through a port', pinnedIn: ['disk-t2'] }] },
  chapters: [DISK, { id: 'other', invariants: [{ id: 'other-i1', text: 'Elsewhere.', pinnedIn: [] }], passages: [] }],
  acs: [
    { n: 1, label: 'Writes are durable', tests: [{ ref: 'syncs', hits: [{ file: 'tests/store.rs', name: 'syncs', line: 3 }] }], pinnedIn: [] },
    { n: 2, label: 'Records load', tests: [{ ref: 'loads', hits: [] }], pinnedIn: ['disk-t3'] },
    { n: 3, label: 'Nothing pins this', tests: [{ ref: 'gone', hits: [] }], pinnedIn: [] },
  ],
};

test('the pin map lists the chapter\'s declared items and those its test passages pin, in declaration order', () => {
  const map = TestPins.pinMap(DISK, CONTENT);

  assert.deepEqual(map.map(row => [row.kind, row.id]), [
    ['decision', 'd-sync'],
    ['abstraction', 'a-disk'],
    ['invariant', 'disk-i1'],
    ['invariant', 'disk-i2'],
    ['invariant', 'disk-i3'],
    ['risk', 'disk-r1'],
    ['decision', 'd-port'],
    ['criterion', 'ac-2'],
  ]);
  assert.deepEqual(map.find(row => row.id === 'disk-i1'), {
    kind: 'invariant', id: 'disk-i1', label: 'A store syncs after it writes.', pinned: true,
    passages: ['disk-t1', 'disk-t3'], tests: [],
  });
  assert.equal(map.find(row => row.id === 'ac-2').label, 'Records load');
  assert.deepEqual(map.find(row => row.id === 'disk-i3').tests, ['tests/store.rs::writes_once']);
});

test('an item is pinned by pinnedBy, by pinnedIn or by a resolved criterion test', () => {
  assert.equal(TestPins.isPinned({ pinnedBy: ['tests/a.rs::one'] }), true);
  assert.equal(TestPins.isPinned({ pinnedIn: ['c-t1'] }), true);
  assert.equal(TestPins.isPinned(CONTENT.acs[0]), true);
  assert.equal(TestPins.isPinned(CONTENT.acs[2]), false);
  assert.equal(TestPins.isPinned({ pinnedBy: [], pinnedIn: [] }), false);
  assert.equal(TestPins.isPinned({}), false);
});

test('the pin map flags each item nothing pins', () => {
  const unpinned = TestPins.pinMap(DISK, CONTENT).filter(row => !row.pinned).map(row => row.id);

  assert.deepEqual(unpinned, ['d-sync', 'disk-i2', 'disk-r1']);
});

test('a criterion\'s resolved tests are the tests named beside it', () => {
  const chapter = { ...DISK, passages: [testPassage('disk-t1', ['ac-1'])] };

  const row = TestPins.pinMap(chapter, CONTENT).find(each => each.id === 'ac-1');

  assert.deepEqual(row.tests, ['tests/store.rs::syncs']);
  assert.equal(row.pinned, true);
});

test('a pin heading starts where a test passage\'s first pin differs from the previous one\'s', () => {
  const passages = [
    testPassage('c-t1', [], { weight: 'routine' }),
    testPassage('c-t2', ['c-i1', 'd-port']),
    testPassage('c-t3', ['c-i1']),
    testPassage('c-t4', undefined, { weight: 'routine' }),
    testPassage('c-t5', ['d-port', 'c-i1']),
    testPassage('c-t6', ['c-i1']),
  ];

  assert.deepEqual(TestPins.pinRuns(passages), [
    { pin: null, passages: ['c-t1'] },
    { pin: 'c-i1', passages: ['c-t2', 'c-t3', 'c-t4'] },
    { pin: 'd-port', passages: ['c-t5'] },
    { pin: 'c-i1', passages: ['c-t6'] },
  ]);
});

test('passages outside the tests part start no pin run', () => {
  const passages = [{ id: 'c-p1', part: 'production', pins: ['c-i1'] }, testPassage('c-t1', ['c-i1'])];

  assert.deepEqual(TestPins.pinRuns(passages), [{ pin: 'c-i1', passages: ['c-t1'] }]);
});

test('a chapter with no test passages maps only what it declares', () => {
  const across = TestPins.pinMap({ id: 'other', invariants: CONTENT.chapters[1].invariants, passages: [] }, CONTENT);

  assert.deepEqual(across.map(row => [row.id, row.pinned]), [['other-i1', false]]);
});

test('the deck\'s pin map lists each item once, the design\'s and every criterion included', () => {
  const map = TestPins.deckPinMap(CONTENT);

  assert.deepEqual(map.map(row => row.id), [
    'd-sync', 'a-disk', 'disk-i1', 'disk-i2', 'disk-i3', 'disk-r1', 'd-port', 'ac-2', 'other-i1', 'ac-1', 'ac-3',
  ]);
  assert.deepEqual(map.filter(row => !row.pinned).map(row => row.id), ['d-sync', 'disk-i2', 'disk-r1', 'other-i1', 'ac-3']);
});
