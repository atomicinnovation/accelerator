const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const ReviewKeys = require(path.join(__dirname, '..', 'assets', 'review-keys.js'));

const press = (key, over = {}) => ({ key, shiftKey: false, metaKey: false, ctrlKey: false, altKey: false, inField: false, ...over });
const on = (route, over = {}) => ({ route, treeFocused: false, helpOpen: false, menuOpen: false, ...over });
const commandFor = (key, context = on('files'), pressed = {}) => ReviewKeys.commandFor(press(key, pressed), context);

const ON_BOTH = {
  j: 'next-file', k: 'previous-file', ']': 'next-chunk', '[': 'previous-chunk', n: 'next-unread', N: 'previous-unread',
  m: 'mark-chunk', M: 'mark-file', r: 'reviewed', s: 'skimmed', i: 'issue', Backspace: 'clear-verdict', z: 'undo',
  x: 'toggle-selected', X: 'select-shown', Escape: 'deselect', '/': 'focus-search', u: 'toggle-still-to-read',
  g: 'cycle-grouping', '?': 'help', f: 'focus-files', c: 'focus-content',
};

test('each shortcut resolves to its command in All files and By commit', () => {
  for (const [key, command] of Object.entries(ON_BOTH)) {
    assert.equal(commandFor(key, on('files')), command, key);
    assert.equal(commandFor(key, on('commits')), command, key);
  }
});

test('J and K step between commits, in By commit only', () => {
  assert.equal(commandFor('J', on('commits')), 'next-commit');
  assert.equal(commandFor('K', on('commits')), 'previous-commit');
  assert.equal(commandFor('J', on('files')), null);
});

const ON_THE_TOUR = { j: 'next-passage', k: 'previous-passage', r: 'read-passage', R: 'read-routine-run', '?': 'help' };

test('no shortcut works outside the views that read code', () => {
  for (const key of [...Object.keys(ON_BOTH), ...Object.keys(ON_THE_TOUR)]) assert.equal(commandFor(key, on('overview')), null, key);
});

test('on the tour j and k move between passages', () => {
  assert.equal(commandFor('j', on('tour')), 'next-passage');
  assert.equal(commandFor('k', on('tour')), 'previous-passage');
});

test('on the tour r reads the passage and R reads the routine run', () => {
  assert.equal(commandFor('r', on('tour')), 'read-passage');
  assert.equal(commandFor('R', on('tour')), 'read-routine-run');
});

test('on the tour only its own keys work', () => {
  for (const key of Object.keys(ON_BOTH)) assert.equal(commandFor(key, on('tour')), ON_THE_TOUR[key] || null, key);
});

test("the tour's keys are listed under their own group in help", () => {
  const onTheTour = ReviewKeys.BINDINGS.filter(binding => binding.routes.includes('tour'));

  assert.deepEqual(Object.fromEntries(onTheTour.map(binding => [binding.keys[0], binding.command])), ON_THE_TOUR);
  assert.ok(onTheTour.every(binding => binding.group === 'Reading the plan'));
});

test('j on All files still moves to the next file', () => {
  assert.equal(commandFor('j', on('files')), 'next-file');
  assert.equal(commandFor('R', on('files')), null);
});

test('typing in a note on the tour triggers nothing, and Esc leaves the note', () => {
  assert.equal(commandFor('r', on('tour'), { inField: true }), null);
  assert.equal(commandFor('Escape', on('tour'), { inField: true }), 'blur-field');
});

test('a press with Meta, Control or Alt is left to the browser', () => {
  assert.equal(commandFor('j', on('files'), { metaKey: true }), null);
  assert.equal(commandFor('r', on('files'), { ctrlKey: true }), null);
  assert.equal(commandFor('z', on('files'), { altKey: true }), null);
});

test('typing in a field triggers nothing, and Esc leaves the field', () => {
  assert.equal(commandFor('j', on('files'), { inField: true }), null);
  assert.equal(commandFor('/', on('files'), { inField: true }), null);
  assert.equal(commandFor('Escape', on('files'), { inField: true }), 'blur-field');
});

test('a lower-case and an upper-case key are different shortcuts', () => {
  assert.equal(commandFor('j', on('commits')), 'next-file');
  assert.equal(commandFor('J', on('commits')), 'next-commit');
  assert.equal(commandFor('m'), 'mark-chunk');
  assert.equal(commandFor('M'), 'mark-file');
});

test('the arrow keys move through the tree only while it has focus', () => {
  const tree = on('files', { treeFocused: true });

  assert.equal(commandFor('ArrowDown', tree), 'tree-next');
  assert.equal(commandFor('ArrowUp', tree), 'tree-previous');
  assert.equal(commandFor('ArrowLeft', tree), 'tree-collapse');
  assert.equal(commandFor('ArrowRight', tree), 'tree-expand');
  assert.equal(commandFor('ArrowDown', on('files')), null);
});

test('while the shortcut list is open, only Esc and ? work, and both close it', () => {
  const helpOpen = on('files', { helpOpen: true });

  assert.equal(commandFor('Escape', helpOpen), 'close-help');
  assert.equal(commandFor('?', helpOpen), 'close-help');
  assert.equal(commandFor('j', helpOpen), null);
});

test('while a filter menu is open, keys are left to the menu', () => {
  assert.equal(commandFor('Escape', on('files', { menuOpen: true })), null);
  assert.equal(commandFor('j', on('files', { menuOpen: true })), null);
});

test('every binding is labelled and grouped, and no key is bound twice on a view', () => {
  for (const binding of ReviewKeys.BINDINGS) {
    assert.ok(binding.label, binding.command);
    assert.ok(binding.group, binding.command);
    assert.ok(binding.keys.length, binding.command);
  }
  for (const route of ['files', 'commits', 'tour']) {
    for (const tree of [false, true]) {
      const keys = ReviewKeys.BINDINGS
        .filter(binding => binding.routes.includes(route) && (!binding.inTree || tree))
        .flatMap(binding => binding.keys);
      assert.equal(new Set(keys).size, keys.length, `${route} ${tree}`);
    }
  }
});

test('f and c move the keyboard between the file list and the code, even from the list', () => {
  const tree = on('files', { treeFocused: true });

  assert.equal(commandFor('f', tree), 'focus-files');
  assert.equal(commandFor('c', tree), 'focus-content');
});
