const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const MovedLines = require(path.join(__dirname, '..', 'assets', 'moved-lines.js'));

const DIFF = {
  'a.rs': { status: 'modified', hunks: [] },
  'b.rs': {
    status: 'modified',
    hunks: [],
    moves: [{ start: 40, end: 60, from: { path: 'a.rs', start: 210, end: 230 }, runs: [[40, 210, 5], [46, 216, 15]] }],
  },
  'c.rs': { status: 'added', hunks: [] },
};

test('an unchanged moved line knows where it came from', () => {
  assert.deepEqual(MovedLines.of(DIFF).row('b.rs', { t: 1, n: 42 }), { from: { path: 'a.rs', line: 212 }, first: false });
});

test('the first row of a moved block is marked first', () => {
  assert.deepEqual(MovedLines.of(DIFF).row('b.rs', { t: 1, n: 40 }), { from: { path: 'a.rs', line: 210 }, first: true });
});

test('an edited line inside a move is not marked', () => {
  assert.equal(MovedLines.of(DIFF).row('b.rs', { t: 1, n: 45 }), null);
});

test('a source line that moved away knows where it went', () => {
  assert.deepEqual(MovedLines.of(DIFF).row('a.rs', { t: -1, o: 212 }), { to: { path: 'b.rs', line: 42 } });
});

test('a context row is never moved', () => {
  assert.equal(MovedLines.of(DIFF).row('b.rs', { t: 0, o: 42, n: 42 }), null);
});

test('a file with no moves marks nothing', () => {
  const moved = MovedLines.of(DIFF);
  assert.equal(moved.row('c.rs', { t: 1, n: 1 }), null);
  assert.equal(moved.row('c.rs', { t: -1, o: 1 }), null);
  assert.equal(MovedLines.of(null).row('b.rs', { t: 1, n: 42 }), null);
});
