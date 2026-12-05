const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const ReadingFrames = require(path.join(__dirname, '..', 'assets', 'reading-frames.js'));

const passage = (id, over = {}) => ({
  id, file: 'src/a.rs', start: 1, end: 1, weight: 'essential', part: 'production', ...over,
});

function rowsOf(lines) {
  let o = 1, n = 1;
  return lines.map(line => {
    if (line[0] === '+') return { t: 1, o: 0, n: n++ };
    if (line[0] === '-') return { t: -1, o: o++, n: 0 };
    return { t: 0, o: o++, n: n++ };
  });
}
const unchanged = count => Array.from({ length: count }, () => ' ');
const keyOf = row => (row.t === 1 ? 'new:' + row.n : row.t === -1 ? 'old:' + row.o : null);
const ownedBy = owners => key => owners[key] || null;
const shapeOf = segments => segments.map(({ kind, id, first, last }) => (id ? `${kind} ${id} ${first}-${last}` : `${kind} ${first}-${last}`));

test('consecutive passages on one file make one frame', () => {
  const frames = ReadingFrames.framesOf([passage('a', { start: 1, end: 2 }), passage('b', { start: 5, end: 6 })]);

  assert.deepEqual(frames, [{ file: 'src/a.rs', part: 'production', passages: ['a', 'b'], first: 0, last: 1 }]);
});

test('a passage on another file starts a new frame', () => {
  const frames = ReadingFrames.framesOf([passage('a'), passage('b', { file: 'src/b.rs' }), passage('c', { start: 9, end: 9 })]);

  assert.deepEqual(frames.map(frame => [frame.file, frame.passages]), [
    ['src/a.rs', ['a']], ['src/b.rs', ['b']], ['src/a.rs', ['c']],
  ]);
  assert.deepEqual(frames.map(frame => [frame.first, frame.last]), [[0, 0], [1, 1], [2, 2]]);
});

test('a passage on the other side of its file starts a new frame', () => {
  const frames = ReadingFrames.framesOf([
    passage('a', { start: 291, end: 345 }), passage('r', { side: 'old', start: 350, end: 360 }), passage('s', { side: 'old', start: 366, end: 419 }),
  ]);

  assert.deepEqual(frames.map(frame => frame.passages), [['a'], ['r', 's']]);
});

test('the tests part starts a new frame even on the same file', () => {
  const frames = ReadingFrames.framesOf([passage('a'), passage('t', { start: 9, end: 9, part: 'tests' })]);

  assert.deepEqual(frames.map(frame => [frame.part, frame.passages]), [['production', ['a']], ['tests', ['t']]]);
});

test('a passage reading back up its file starts a new frame', () => {
  const frames = ReadingFrames.framesOf([passage('a', { start: 20, end: 30 }), passage('b', { start: 2, end: 4 })]);

  assert.deepEqual(frames.map(frame => frame.passages), [['a'], ['b']]);
});

test("the tests part is the frames after the chapter's last production frame", () => {
  const frames = ReadingFrames.framesOf([
    passage('a'), passage('t1', { file: 't.rs', part: 'tests' }), passage('b', { file: 'src/b.rs' }),
    passage('t2', { file: 't.rs', part: 'tests' }), passage('t3', { file: 'u.rs', part: 'tests' }),
  ]);

  assert.equal(ReadingFrames.testsPartFrom(frames), 3);
  assert.equal(ReadingFrames.testsPartFrom(ReadingFrames.framesOf([passage('a')])), -1);
});

test("a frame's segments are its passages in order, folded runs between", () => {
  const rows = rowsOf(['+a', ...unchanged(10), '+b']);
  const segments = ReadingFrames.segmentsOf(rows, [passage('a', { start: 1, end: 1 }), passage('b', { start: 12, end: 12 })],
    ownedBy({ 'new:1': 'a', 'new:12': 'b' }));

  assert.deepEqual(shapeOf(segments), ['passage a 0-0', 'context 1-3', 'fold 4-7', 'context 8-10', 'passage b 11-11']);
});

test('unchanged lines next to a passage are kept as context up to three lines', () => {
  const rows = rowsOf([...unchanged(2), '+a', ' ', '+b']);
  const segments = ReadingFrames.segmentsOf(rows, [passage('a', { start: 3, end: 3 }), passage('b', { start: 5, end: 5 })],
    ownedBy({ 'new:3': 'a', 'new:5': 'b' }));

  assert.deepEqual(shapeOf(segments), ['context 0-1', 'passage a 2-2', 'context 3-3', 'passage b 4-4']);
});

test('the rest of the file before and after is folded', () => {
  const rows = rowsOf([...unchanged(8), '+a', ...unchanged(8)]);
  const segments = ReadingFrames.segmentsOf(rows, [passage('a', { start: 9, end: 9 })], ownedBy({ 'new:9': 'a' }));

  assert.deepEqual(shapeOf(segments), ['fold 0-4', 'context 5-7', 'passage a 8-8', 'context 9-11', 'fold 12-16']);
});

test('a single line left between context is shown rather than folded', () => {
  const rows = rowsOf([...unchanged(4), '+a']);
  const segments = ReadingFrames.segmentsOf(rows, [passage('a', { start: 5, end: 5 })], ownedBy({ 'new:5': 'a' }));

  assert.deepEqual(shapeOf(segments), ['context 0-3', 'passage a 4-4']);
});

test('a single line after lines read elsewhere is shown rather than folded', () => {
  const rows = rowsOf(['+a', ...unchanged(5), '+x', ' ']);
  const segments = ReadingFrames.segmentsOf(rows, [passage('a', { start: 1, end: 1 })], ownedBy({ 'new:1': 'a', 'new:7': 'x' }));

  assert.deepEqual(shapeOf(segments), ['passage a 0-0', 'context 1-3', 'fold 4-5', 'elsewhere x 6-6', 'context 7-7']);
});

test('a lone changed line no passage owns is folded, not shown as context', () => {
  const rows = rowsOf(['+a', '+z', '+x']);
  const segments = ReadingFrames.segmentsOf(rows, [passage('a', { start: 1, end: 1 })], ownedBy({ 'new:1': 'a', 'new:3': 'x' }));

  assert.deepEqual(shapeOf(segments), ['passage a 0-0', 'fold 1-1', 'elsewhere x 2-2']);
});

test('a passage takes the removed rows it owns and the unchanged rows in its range', () => {
  const rows = rowsOf(['-x', '+a', ' ', '+b']);
  const segments = ReadingFrames.segmentsOf(rows, [passage('a', { start: 1, end: 3 })],
    ownedBy({ 'old:1': 'a', 'new:1': 'a', 'new:3': 'a' }));

  assert.deepEqual(shapeOf(segments), ['passage a 0-3']);
});

test('a passage on unchanged lines only is drawn over its range', () => {
  const rows = rowsOf([...unchanged(3), '+a']);
  const segments = ReadingFrames.segmentsOf(rows, [passage('u', { start: 1, end: 2 }), passage('a', { start: 4, end: 4 })],
    ownedBy({ 'new:4': 'a' }));

  assert.deepEqual(shapeOf(segments), ['passage u 0-1', 'context 2-2', 'passage a 3-3']);
});

test('an old-side passage is drawn over its base lines', () => {
  const rows = rowsOf([' ', '-x', '-y', ' ']);
  const segments = ReadingFrames.segmentsOf(rows, [passage('r', { side: 'old', start: 2, end: 3 })],
    ownedBy({ 'old:2': 'r', 'old:3': 'r' }));

  assert.deepEqual(shapeOf(segments), ['context 0-0', 'passage r 1-2', 'context 3-3']);
});

test('lines owned by a passage of another frame fold as elsewhere, naming it', () => {
  const rows = rowsOf(['+a', ...unchanged(5), '+x', ' ', '+x', ...unchanged(5), '+b']);
  const owners = { 'new:1': 'a', 'new:7': 'x', 'new:9': 'x', 'new:15': 'b' };
  const segments = ReadingFrames.segmentsOf(rows, [passage('a', { start: 1, end: 1 }), passage('b', { start: 15, end: 15 })], ownedBy(owners));

  assert.deepEqual(shapeOf(segments), [
    'passage a 0-0', 'context 1-3', 'fold 4-5', 'elsewhere x 6-8', 'fold 9-10', 'context 11-13', 'passage b 14-14',
  ]);
});

test('changed lines no passage owns are folded, not shown as context', () => {
  const rows = rowsOf(['+a', ' ', '+z', '+z', ' ']);
  const segments = ReadingFrames.segmentsOf(rows, [passage('a', { start: 1, end: 1 })], ownedBy({ 'new:1': 'a' }));

  assert.deepEqual(shapeOf(segments), ['passage a 0-0', 'context 1-1', 'fold 2-4']);
});

test('every row of the file sits in exactly one segment', () => {
  const rows = rowsOf([...unchanged(7), '-o', '+a', ...unchanged(9), '+x', ...unchanged(6), '+b', ...unchanged(12)]);
  const owners = { 'old:8': 'a', 'new:8': 'a', 'new:18': 'x', 'new:25': 'b' };
  const segments = ReadingFrames.segmentsOf(rows, [passage('a', { start: 8, end: 8 }), passage('b', { start: 25, end: 25 })], ownedBy(owners));

  const covered = segments.flatMap(({ first, last }) => Array.from({ length: last - first + 1 }, (_, k) => first + k));
  assert.deepEqual(covered, rows.map((_, i) => i));
});

test('adjacent routine passages in a frame form one run', () => {
  const runs = ReadingFrames.routineRuns([
    passage('e'), passage('r1', { weight: 'routine' }), passage('r2', { weight: 'routine' }), passage('r3', { weight: 'routine' }),
  ]);

  assert.deepEqual(runs, [['r1', 'r2', 'r3']]);
});

test('a supporting passage between two routine ones breaks the run', () => {
  const runs = ReadingFrames.routineRuns([
    passage('r1', { weight: 'routine' }), passage('s', { weight: 'supporting' }), passage('r2', { weight: 'routine' }),
  ]);

  assert.deepEqual(runs, [['r1'], ['r2']]);
});

test('the next and previous passage follow reading order across frames and chapters', () => {
  const order = ['one-p1', 'one-p2', 'two-p1'];

  assert.equal(ReadingFrames.stepFrom(order, 'one-p2', 1), 'two-p1');
  assert.equal(ReadingFrames.stepFrom(order, 'two-p1', -1), 'one-p2');
  assert.equal(ReadingFrames.stepFrom(order, 'two-p1', 1), null);
  assert.equal(ReadingFrames.stepFrom(order, 'one-p1', -1), null);
  assert.equal(ReadingFrames.stepFrom(order, null, 1), 'one-p1');
});

test('passageAt finds the owner of a line key', () => {
  const owners = ReadingFrames.ownersOf([
    passage('a', { owns: ['new:3-5', 'old:4'] }), passage('b', { file: 'src/b.rs', owns: ['new:1'] }),
  ]);

  assert.equal(ReadingFrames.passageAt(owners, 'src/a.rs', 'new:4'), 'a');
  assert.equal(ReadingFrames.passageAt(owners, 'src/a.rs', 'old:4'), 'a');
  assert.equal(ReadingFrames.passageAt(owners, 'src/b.rs', 'new:1'), 'b');
  assert.equal(ReadingFrames.passageAt(owners, 'src/a.rs', 'new:6'), null);
  assert.equal(ReadingFrames.passageAt(owners, 'src/c.rs', 'new:1'), null);
});

test('every row is keyed as a line of its side, and an unchanged row by none', () => {
  const rows = rowsOf(['-x', '+a', ' ']);

  assert.deepEqual(rows.map(ReadingFrames.keyOf), rows.map(keyOf));
});

test("a file's frame holds every passage of the file in file order", () => {
  const frame = ReadingFrames.fileFrame('src/a.rs', [
    passage('one-p1', { start: 20, end: 24 }), passage('one-p2', { file: 'src/b.rs' }),
    passage('two-p1', { start: 3, end: 6 }), passage('two-t1', { start: 40, end: 44, part: 'tests' }),
  ]);

  assert.deepEqual(frame, { file: 'src/a.rs', part: null, passages: ['two-p1', 'one-p1', 'two-t1'], first: 0, last: 3 });
});

test("a file's frame places an old-side passage where its base lines are drawn", () => {
  const rows = rowsOf(['+a', '-x', '-y', ' ', '+b']);
  const frame = ReadingFrames.fileFrame('src/a.rs', [
    passage('b', { start: 3, end: 3 }), passage('r', { side: 'old', start: 1, end: 2 }), passage('a', { start: 1, end: 1 }),
  ], rows);

  assert.deepEqual(frame.passages, ['a', 'r', 'b']);
});

test('a file no passage reads has an empty frame', () => {
  assert.deepEqual(ReadingFrames.fileFrame('src/z.rs', [passage('a')]), { file: 'src/z.rs', part: null, passages: [], first: -1, last: -1 });
});

const changed = row => row.t !== 0;

test('in a whole file, changed lines no passage owns are shown with their context', () => {
  const rows = rowsOf(['+a', ...unchanged(8), '+z', ...unchanged(8)]);
  const segments = ReadingFrames.segmentsOf(rows, [passage('a', { start: 1, end: 1 })], ownedBy({ 'new:1': 'a' }), { shown: changed });

  assert.deepEqual(shapeOf(segments), ['passage a 0-0', 'context 1-3', 'fold 4-5', 'context 6-12', 'fold 13-17']);
});

test('a file in no passage shows its changed lines with context and folds the rest', () => {
  const rows = rowsOf([...unchanged(5), '+z', ...unchanged(5)]);
  const segments = ReadingFrames.segmentsOf(rows, [], ownedBy({}), { shown: changed });

  assert.deepEqual(shapeOf(segments), ['fold 0-1', 'context 2-8', 'fold 9-10']);
});

test('an unchanged row the view must show is kept with its context', () => {
  const rows = rowsOf(['+a', ...unchanged(12)]);
  const segments = ReadingFrames.segmentsOf(rows, [passage('a', { start: 1, end: 1 })], ownedBy({ 'new:1': 'a' }), { shown: (row, i) => i === 9 });

  assert.deepEqual(shapeOf(segments), ['passage a 0-0', 'context 1-3', 'fold 4-5', 'context 6-12']);
});

const BULK = {
  id: 'r-b1', weight: 'bulk', part: 'production',
  owns: { 'meta/plan.md': ['new:2-7', 'old:3'], 'meta/work.md': ['new:4'] },
  covers: { 'meta/plan.md': ['new:2-5', 'old:3'], 'meta/work.md': [] },
  toRead: { 'meta/plan.md': ['new:6-7'], 'meta/work.md': ['new:4'] },
};

test('a bulk passage reads one leg in each file it owns lines of', () => {
  assert.deepEqual(ReadingFrames.legsOf(BULK).map(({ file, side, start, end, owns, covers, toRead }) => ({ file, side, start, end, owns, covers, toRead })), [
    { file: 'meta/plan.md', side: 'new', start: 2, end: 7, owns: ['new:2-7', 'old:3'], covers: ['new:2-5', 'old:3'], toRead: ['new:6-7'] },
    { file: 'meta/work.md', side: 'new', start: 4, end: 4, owns: ['new:4'], covers: [], toRead: ['new:4'] },
  ]);
  assert.deepEqual(ReadingFrames.legsOf(passage('a')), [passage('a')]);
});

test('a leg owning only removed lines reads them on the base side', () => {
  const [leg] = ReadingFrames.legsOf({ ...BULK, owns: { 'src/fetch.rs': ['old:210-262'] }, covers: {}, toRead: {} });

  assert.deepEqual([leg.side, leg.start, leg.end, leg.covers], ['old', 210, 262, []]);
});

test('a bulk passage over two files makes a frame on each', () => {
  const frames = ReadingFrames.framesOf([passage('a', { file: 'meta/plan.md' }), BULK]);

  assert.deepEqual(frames.map(frame => [frame.file, frame.passages]), [
    ['meta/plan.md', ['a', 'r-b1']], ['meta/work.md', ['r-b1']],
  ]);
});

test('the owner index holds a bulk passage in each file it owns', () => {
  const owners = ReadingFrames.ownersOf([BULK]);

  assert.equal(ReadingFrames.passageAt(owners, 'meta/plan.md', 'old:3'), 'r-b1');
  assert.equal(ReadingFrames.passageAt(owners, 'meta/work.md', 'new:4'), 'r-b1');
});

test('a file\'s frame holds the leg of a bulk passage there', () => {
  assert.deepEqual(ReadingFrames.fileFrame('meta/work.md', [passage('a'), BULK]).passages, ['r-b1']);
});

test('covered rows of a bulk leg fold, and the rows it leaves to read show with their context', () => {
  const rows = rowsOf(['+', '+', '+', '+', '+', '+', ' ', '+', '+', '+']);
  const toRead = new Set(['new:9']);

  assert.deepEqual(shapeOf(ReadingFrames.bulkStretches(rows, 0, 9, toRead, { context: 1 })), [
    'covered 0-6', 'context 7-9',
  ]);
});

test('covered rows the reader opened the file at show with their context', () => {
  const rows = rowsOf(['+', '+', '+', '+', '+', '+', ' ', '+', '+', '+']);
  const opened = row => row.n === 2;

  assert.deepEqual(shapeOf(ReadingFrames.bulkStretches(rows, 0, 9, new Set(), { context: 1, shown: opened })), [
    'context 0-2', 'covered 3-9',
  ]);
});
