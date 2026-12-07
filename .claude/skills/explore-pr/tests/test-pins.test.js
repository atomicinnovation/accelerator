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

const SymbolIndex = require(path.join(__dirname, '..', 'assets', 'symbol-index.js'));
const RUST = {
  suffixes: ['.rs'], lineComments: ['//'], blockComments: [['/*', '*/']], quotes: [['"', '"', true, true]],
  rawStrings: true, charLiterals: true, commentsStartWords: false,
};
const added = lines => ({ status: 'added', binary: false, full: true, hunks: [{ o: 0, n: 1, l: lines.map(line => '+' + line) }] });
const STORE_TESTS = [
  '/// Reads a record from a fixture file.',
  'fn load(path: &str) -> Record {',
  '    todo!()',
  '}',
  'fn record() -> Record {',
  '    Record::new(7)',
  '}',
  '',
  '#[test]',
  'fn syncs() {',
  '    store(&record());',
  '}',
  '#[test]',
  'fn writes() {',
  '    store(&record());',
  '}',
  '#[test]',
  'fn loads() {',
  '    let r = load("fixtures/record.json");',
  '}',
];
const DIFF = {
  'src/store.rs': added(['pub fn store(record: &Record) {', '}']),
  'tests/store.rs': added(STORE_TESTS),
  'tests/fixtures/record.json': added(['{ "id": 7 }']),
  'tests/paths.rs': added(['#[test]', 'fn finds() {', '    fixture_dir();', '}']),
};
const symbols = () => SymbolIndex.of({
  languages: { rust: RUST },
  files: ['src/store.rs', 'tests/store.rs', 'tests/paths.rs'],
  declarations: [
    [0, 'new', 1, 2, 'function', 'store', ''],
    [1, 'new', 2, 4, 'function', 'load', ''],
    [1, 'new', 5, 7, 'function', 'record', ''],
    [1, 'new', 10, 12, 'test', 'syncs', ''],
    [1, 'new', 14, 16, 'test', 'writes', ''],
    [1, 'new', 18, 20, 'test', 'loads', ''],
    [2, 'new', 2, 4, 'test', 'finds', ''],
  ],
  outside: [{ path: 'tests/common/mod.rs', line: 3, end: 5, kind: 'function', name: 'fixture_dir', qualifier: '', text: 'pub fn fixture_dir() -> PathBuf {\n    todo!()\n}' }],
});
const layerOf = file => (file.startsWith('tests/') ? 'tests' : 'prod');
const testsPassage = (id, owns, fields = {}) => ({ id, part: 'tests', file: 'tests/store.rs', weight: 'supporting', owns, ...fields });
const LOADER = testsPassage('s-t1', ['new:1-4'], { weight: 'routine' });
const MAKER = testsPassage('s-t2', ['new:5-8'], { note: 'The record every store test writes.' });
const SYNCS = testsPassage('s-t3', ['new:9-12']);
const WRITES = testsPassage('s-t4', ['new:13-16']);
const LOADS = testsPassage('s-t5', ['new:17-20'], { testsHeld: [{ name: 'loads', line: 18 }] });
const FIXTURE = {
  id: 's-b1', weight: 'bulk', part: 'tests', owns: { 'tests/fixtures/record.json': ['new:1'] }, note: 'Read by the load test.',
  claim: { kind: 'fixture', loadedBy: ['tests/store.rs::loads'] }, spans: [{ file: 'tests/fixtures/record.json' }],
};
const PRODUCTION = { id: 's-p1', part: 'production', file: 'src/store.rs', weight: 'supporting', owns: ['new:1-2'], note: 'Stores.' };
const firstUsesOf = (passages, diff = DIFF) => TestPins.firstUses(passages, symbols(), diff, { layerOf });
const entriesOf = (uses, id) => (uses.get(id) || []).map(each => [each.kind, each.name]);

test('a helper is a non-test declaration in a test-layer file that a test passage uses', () => {
  const uses = firstUsesOf([PRODUCTION, LOADER, MAKER, SYNCS]);

  assert.deepEqual(entriesOf(uses, 's-t3'), [['helper', 'record']]);
  assert.deepEqual([...uses.keys()], ['s-t3']);
});

test('a helper is first used by the earliest test passage in reading order whose changed lines call it', () => {
  const uses = firstUsesOf([LOADER, MAKER, WRITES, SYNCS]);

  assert.deepEqual(entriesOf(uses, 's-t4'), [['helper', 'record']]);
  assert.equal(uses.has('s-t3'), false);
});

test('a helper used only by its own passage is not listed', () => {
  const owner = testsPassage('s-t2', ['new:5-12'], { note: 'The record, and a test that stores it.' });

  assert.equal(firstUsesOf([LOADER, owner]).size, 0);
});

test('a fixture is a changed non-source file under a tests directory whose basename a test passage names', () => {
  const uses = firstUsesOf([LOADER, MAKER, SYNCS, LOADS, FIXTURE]);

  assert.deepEqual(entriesOf(uses, 's-t5'), [['helper', 'load'], ['fixture', 'record.json']]);
  const fixture = uses.get('s-t5')[1];
  assert.deepEqual([fixture.path, fixture.explainedBy, fixture.explanation], ['tests/fixtures/record.json', 's-b1', 'Read by the load test.']);
});

test('a fixture claim\'s loadedBy marks the passage holding that test as its first use when it comes earlier', () => {
  const rewritten = { 11: '    load("record.json");', 19: '    let r = load(FIXTURE);' };
  const lines = STORE_TESTS.map((line, k) => rewritten[k + 1] || line);
  const naming = testsPassage('s-t3', ['new:9-12']);

  const uses = firstUsesOf([LOADS, naming, FIXTURE], { ...DIFF, 'tests/store.rs': added(lines) });

  assert.deepEqual(entriesOf(uses, 's-t5'), [['helper', 'load'], ['fixture', 'record.json']]);
  assert.deepEqual(entriesOf(uses, 's-t3'), []);
});

test('the explanation of a helper is the note of the passage that owns its declaration line, or that passage\'s title', () => {
  const titled = testsPassage('s-t2', ['new:5-8'], { weight: 'essential', title: 'One record for every test' });

  const [helper] = firstUsesOf([LOADER, MAKER, SYNCS]).get('s-t3');
  const [titledHelper] = firstUsesOf([LOADER, titled, SYNCS]).get('s-t3');

  assert.deepEqual([helper.path, helper.line, helper.explainedBy, helper.explanation], ['tests/store.rs', 5, 's-t2', 'The record every store test writes.']);
  assert.equal(titledHelper.explanation, 'One record for every test');
});

test('a helper whose owning passage is routine is explained by its declaration line and doc comment', () => {
  const [helper] = firstUsesOf([LOADER, MAKER, LOADS]).get('s-t5');

  assert.deepEqual(
    [helper.name, helper.explainedBy, helper.explanation, helper.declaration, helper.doc],
    ['load', 's-t1', '', 'fn load(path: &str) -> Record {', 'Reads a record from a fixture file.'],
  );
});

test('a helper declared in a file no passage owns has no explanation but is still listed', () => {
  const [helper] = firstUsesOf([testsPassage('s-t8', ['new:1-4'], { file: 'tests/paths.rs' })]).get('s-t8');

  assert.deepEqual(
    [helper.name, helper.path, helper.explainedBy, helper.explanation, helper.declaration],
    ['fixture_dir', 'tests/common/mod.rs', null, '', 'pub fn fixture_dir() -> PathBuf {'],
  );
});

const OPENING_TESTS = [
  'fn open() -> Store {',
  '    Store::default()',
  '}',
  '#[test]',
  'fn reads_a_file() {',
  '    let file = File::open("a.json");',
  '    file.open();',
  '    reader().open();',
  '    other::open();',
  '}',
  '#[test]',
  'fn opens_the_store() {',
  '    support::open();',
  '    open();',
  '}',
];
const openingSymbols = () => SymbolIndex.of({
  languages: { rust: RUST },
  files: ['tests/support.rs'],
  declarations: [[0, 'new', 1, 3, 'function', 'open', ''], [0, 'new', 5, 10, 'test', 'reads_a_file', ''], [0, 'new', 12, 15, 'test', 'opens_the_store', '']],
});
const openingPassage = (id, owns) => testsPassage(id, owns, { file: 'tests/support.rs' });
const openingFirstUses = (lines, passages) => TestPins.firstUses(passages, openingSymbols(), { 'tests/support.rs': added(lines) }, { layerOf });

test('a free helper is used only where it is called as itself, not as a method or through another path', () => {
  const uses = openingFirstUses(OPENING_TESTS, [openingPassage('o-t1', ['new:1-3']), openingPassage('o-t2', ['new:4-10']), openingPassage('o-t3', ['new:11-15'])]);

  assert.deepEqual([...uses.keys()], ['o-t3']);
  assert.deepEqual(entriesOf(uses, 'o-t3'), [['helper', 'open']]);
});

test('a free helper is used where it is called through its own module', () => {
  const throughItsModule = OPENING_TESTS.filter(line => line !== '    open();');

  const uses = openingFirstUses(throughItsModule, [openingPassage('o-t1', ['new:1-3']), openingPassage('o-t2', ['new:4-10']), openingPassage('o-t3', ['new:11-14'])]);

  assert.deepEqual([...uses.keys()], ['o-t3']);
  assert.deepEqual(entriesOf(uses, 'o-t3'), [['helper', 'open']]);
});

test('a Python helper\'s docstring is its doc comment', () => {
  const python = { suffixes: ['.py'], lineComments: ['#'], blockComments: [], quotes: [['"""', '"""', true, true], ['"', '"', false, true]] };
  const diff = { 'tests/test_store.py': added(['def stored():', '    """The record every test stores."""', '    return 7', 'def test_syncs():', '    stored()']) };
  const index = SymbolIndex.of({
    languages: { python }, files: ['tests/test_store.py'],
    declarations: [[0, 'new', 1, 3, 'function', 'stored', ''], [0, 'new', 4, 5, 'test', 'test_syncs', '']],
  });
  const passages = [
    testsPassage('p-t1', ['new:1-3'], { file: 'tests/test_store.py', weight: 'routine' }),
    testsPassage('p-t2', ['new:4-5'], { file: 'tests/test_store.py' }),
  ];

  const [helper] = TestPins.firstUses(passages, index, diff, { layerOf }).get('p-t2');

  assert.deepEqual([helper.declaration, helper.doc], ['def stored():', 'The record every test stores.']);
});

const MISMATCHES = testPassage('f-t1', [], {
  file: 'tests/fetch.rs',
  cases: [{ name: 'an_absent_ticket_is_refused', line: 4 }, { name: 'a_live_ticket_is_refused', line: 12 }],
  familyTable: {
    columns: ['seed(&…, 20);', '+ wait();'],
    rows: [
      { name: 'an_absent_ticket_is_refused', values: ['ABSENT', '—'] },
      { name: 'a_live_ticket_is_refused', values: ['LIVE', 'wait_for(`tick`);'] },
    ],
  },
});

test('a family table is a matrix of its cases by the places they differ', () => {
  const matrix = TestPins.familyMatrix(MISMATCHES);

  assert.equal(matrix.kind, 'matrix');
  assert.equal(matrix.id, 'family-f-t1');
  assert.equal(matrix.title, 'Where the 2 cases differ');
  assert.deepEqual([matrix.rowLabel, matrix.colLabel], ['Case', 'Where it differs']);
  assert.deepEqual(matrix.rows, [
    { text: 'an_absent_ticket_is_refused', link: 'tests/fetch.rs:4' },
    { text: 'a_live_ticket_is_refused', link: 'tests/fetch.rs:12' },
  ]);
  assert.deepEqual(matrix.cols, ['`seed(&…, 20);`', '`+ wait();`']);
});

test('a case\'s value is code, and a place it has nothing is a quiet dash', () => {
  const [absent, live] = TestPins.familyMatrix(MISMATCHES).cells;

  assert.deepEqual(absent, ['`ABSENT`', { text: '—', tone: 'none' }]);
  assert.deepEqual(live, ['`LIVE`', 'wait_for(`tick`);']);
});

test('a family too varied for a table has no matrix', () => {
  assert.equal(TestPins.familyMatrix({ ...MISMATCHES, familyTable: undefined }), null);
});
