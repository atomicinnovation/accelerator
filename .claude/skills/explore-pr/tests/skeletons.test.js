const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const Skeletons = require(path.join(__dirname, '..', 'assets', 'skeletons.js'));

test('a paragraph still to arrive is drawn as lines of varying width ending short', () => {
  const widths = Skeletons.textLines('retire', 4);

  assert.equal(widths.length, 4);
  assert.ok(new Set(widths).size > 1, `widths vary: ${widths}`);
  widths.slice(0, -1).forEach(width => assert.ok(width >= 70 && width <= 100, `full line ${width}`));
  assert.ok(widths.at(-1) >= 35 && widths.at(-1) < 70, `last line ${widths.at(-1)}`);
});

test('the same content keeps the same shape each time it is drawn', () => {
  assert.deepEqual(Skeletons.textLines('retire', 3), Skeletons.textLines('retire', 3));
  assert.deepEqual(Skeletons.codeLines('src/store.rs:4', 6), Skeletons.codeLines('src/store.rs:4', 6));
});

test('different content takes a different shape', () => {
  const shapes = ['retire', 'disk', 'bulk', 'engine'].map(seed => JSON.stringify(Skeletons.textLines(seed, 4)));

  assert.ok(new Set(shapes).size > 1);
});

test('a single line still to arrive is a short one', () => {
  const [width] = Skeletons.textLines('retire', 1);

  assert.ok(width >= 35 && width < 70);
});

test('code still to arrive is drawn as indented lines that fit the block', () => {
  const lines = Skeletons.codeLines('src/store.rs:4', 8);

  assert.equal(lines.length, 8);
  assert.equal(lines[0].indent, 0);
  lines.forEach(({ indent, width }) => {
    assert.ok(Number.isInteger(indent) && indent >= 0 && indent <= 3, `indent ${indent}`);
    assert.ok(width >= 20 && indent * 4 + width <= 90, `width ${width} at indent ${indent}`);
  });
  assert.ok(new Set(lines.map(line => line.indent)).size > 1, 'indents vary');
  lines.slice(1).forEach((line, k) => assert.ok(line.indent <= lines[k].indent + 1, 'a line indents at most one step past the last'));
});

test('no lines are drawn for nothing still to arrive', () => {
  assert.deepEqual(Skeletons.textLines('retire', 0), []);
  assert.deepEqual(Skeletons.codeLines('retire', 0), []);
});
