const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const SymbolIndex = require(path.join(__dirname, '..', 'assets', 'symbol-index.js'));

const RUST = {
  suffixes: ['.rs'],
  lineComments: ['//'],
  blockComments: [['/*', '*/']],
  quotes: [['"', '"', true, true]],
  rawStrings: true,
  charLiterals: true,
  commentsStartWords: false,
};

const indexOf = (files, declarations) => SymbolIndex.of({ languages: { rust: RUST }, files, declarations });
const whole = lines => ({ status: 'modified', binary: false, full: true, hunks: [{ o: 1, n: 1, l: lines.map(line => ' ' + line) }] });
const added = lines => ({ status: 'added', binary: false, full: true, hunks: [{ o: 1, n: 1, l: lines.map(line => '+' + line) }] });
const linked = html => [...html.matchAll(/<a class="sym" data-peek="symbol:(\w+)"[^>]*>(\w+)<\/a>/g)].map(m => m[1]);

test('definitions are ranked by qualifier, then file, then directory', () => {
  const index = indexOf(
    ['cli/a/src/use.rs', 'cli/a/src/near.rs', 'cli/b/far.rs', 'cli/b/typed.rs'],
    [
      [2, 'new', 1, 3, 'function', 'new', ''],
      [1, 'new', 1, 3, 'function', 'new', ''],
      [0, 'new', 9, 12, 'function', 'new', ''],
      [3, 'new', 4, 6, 'function', 'new', 'Project'],
    ],
  );
  const ranked = SymbolIndex.definitionsOf(index, 'new', { path: 'cli/a/src/use.rs', side: 'new', qualifier: 'Project' });
  assert.deepEqual(ranked.map(d => d.path), ['cli/b/typed.rs', 'cli/a/src/use.rs', 'cli/a/src/near.rs', 'cli/b/far.rs']);
  const unqualified = SymbolIndex.definitionsOf(index, 'new', { path: 'cli/a/src/use.rs', side: 'new', qualifier: '' });
  assert.equal(unqualified[0].path, 'cli/a/src/use.rs');
});

test('a definition the use\'s side no longer holds ranks after one it does', () => {
  const index = indexOf(
    ['src/fetch.rs', 'src/ports.rs'],
    [[0, 'old', 166, 171, 'function', 'new', 'Unavailable'], [1, 'new', 107, 110, 'function', 'new', 'Unavailable']],
  );
  const ranked = SymbolIndex.definitionsOf(index, 'new', { path: 'src/fetch.rs', side: 'new', qualifier: 'Unavailable' });
  assert.deepEqual(ranked.map(d => [d.path, d.side]), [['src/ports.rs', 'new'], ['src/fetch.rs', 'old']]);
});

test('a name with more than five definitions shows the best five', () => {
  const files = Array.from({ length: 7 }, (_, n) => `src/m${n}.rs`);
  const index = indexOf(files, files.map((_, n) => [n, 'new', 1, 1, 'function', 'run', '']));
  const ranked = SymbolIndex.definitionsOf(index, 'run', { path: 'src/m6.rs', side: 'new', qualifier: '' });
  assert.equal(ranked.length, 5);
  assert.equal(ranked[0].path, 'src/m6.rs');
});

test('a definition on both sides of one file is shown once, from the side of the use', () => {
  const index = indexOf(['src/a.rs'], [[0, 'new', 4, 6, 'function', 'run', ''], [0, 'old', 2, 3, 'function', 'run', '']]);
  assert.deepEqual(SymbolIndex.definitionsOf(index, 'run', { path: 'src/a.rs', side: 'old', qualifier: '' }).map(d => [d.side, d.line]), [['old', 2]]);
  assert.deepEqual(SymbolIndex.definitionsOf(index, 'run', { path: 'src/a.rs', side: 'new', qualifier: '' }).map(d => [d.side, d.line]), [['new', 4]]);
});

test('uses of a name leave out its declaration lines and stop at fifty', () => {
  const index = indexOf(['src/a.rs'], [[0, 'new', 1, 3, 'function', 'paced', '']]);
  const lines = ['fn paced() {', '}', '', ...Array.from({ length: 60 }, () => 'paced();')];
  const uses = SymbolIndex.usesOf(index, { 'src/a.rs': whole(lines) }, 'paced');
  assert.equal(uses.total, 60);
  assert.equal(uses.uses.length, 50);
  assert.deepEqual(uses.uses[0], { path: 'src/a.rs', line: 4 });
});

test('uses in prose files, strings and comments are not counted', () => {
  const index = indexOf(['src/a.rs'], [[0, 'new', 1, 1, 'function', 'paced', '']]);
  const diff = {
    'src/a.rs': whole(['fn paced() {}', '// paced is called below', 'let s = "paced";', '/* paced', 'paced */', 'paced();']),
    'CHANGELOG.md': added(['- `paced` now waits']),
    'skills/run/SKILL.md': added(['Call paced first.']),
  };
  assert.deepEqual(SymbolIndex.usesOf(index, diff, 'paced'), { total: 1, uses: [{ path: 'src/a.rs', line: 6 }] });
});

test('uses are worked out once per name', () => {
  const index = indexOf(['src/a.rs'], [[0, 'new', 1, 1, 'function', 'paced', '']]);
  const diff = { 'src/a.rs': whole(['fn paced() {}', 'paced();']) };
  const first = SymbolIndex.usesOf(index, diff, 'paced');
  diff['src/a.rs'] = whole(['fn paced() {}']);
  assert.equal(SymbolIndex.usesOf(index, diff, 'paced'), first);
});

test('identifiers are linked outside tags, strings and comments only', () => {
  const index = indexOf(['src/a.rs'], [[0, 'new', 1, 1, 'function', 'serve', ''], [0, 'new', 2, 2, 'type', 'Service', '']]);
  const html = '<span class="hljs-keyword">let</span> <span class="hljs-variable">s</span> = <span class="hljs-title class_">Service</span>::<span class="hljs-title function_ invoke__">serve</span>(<span class="hljs-string">&quot;serve(Service)&quot;</span>); <span class="hljs-comment">// serve(Service)</span>';
  const [out] = SymbolIndex.linkIdentifiers(index, [html], 'src/a.rs', 'new');
  assert.deepEqual(linked(out), ['Service', 'serve']);
  assert.ok(out.includes('<span class="hljs-title function_ invoke__"><a class="sym" data-peek="symbol:serve"'), out);
  assert.ok(out.includes('<span class="hljs-string">&quot;serve(Service)&quot;</span>'), out);
  assert.ok(out.includes('<span class="hljs-comment">// serve(Service)</span>'), out);
  assert.ok(/<a class="sym"[^>]* tabindex="-1">/.test(out));
});

test('an identifier with no definition is left as text', () => {
  const index = indexOf(['src/a.rs'], [[0, 'new', 1, 1, 'function', 'serve', '']]);
  const html = 'unknown(Missing::thing());';
  assert.deepEqual(SymbolIndex.linkIdentifiers(index, [html], 'src/a.rs', 'new'), [html]);
});

test('a file the index does not hold is left as it is', () => {
  const index = indexOf(['src/a.rs'], [[0, 'new', 1, 1, 'function', 'serve', '']]);
  assert.deepEqual(SymbolIndex.linkIdentifiers(index, ['serve();'], 'README.md', 'new'), ['serve();']);
  assert.deepEqual(SymbolIndex.linkIdentifiers(SymbolIndex.of(null), ['serve();'], 'src/a.rs', 'new'), ['serve();']);
});

test('a local binding that shares a function\'s name is not linked', () => {
  const index = indexOf(['src/a.rs'], [[0, 'new', 1, 1, 'function', 'step', ''], [0, 'new', 2, 5, 'function', 'walk', '']]);
  const lines = ['fn step() {}', 'fn walk() {', '    let step = 3; step(step);', '    step', '}'];
  const out = SymbolIndex.linkIdentifiers(index, lines, 'src/a.rs', 'new');
  assert.deepEqual(linked(out[2]), ['step']);
  assert.ok(out[2].startsWith('    let step = 3; <a class="sym"'), out[2]);
  assert.deepEqual(linked(out[3]), []);
});

test('a parameter that shares a type\'s name is not linked inside its function', () => {
  const index = indexOf(
    ['src/show.js'],
    [[0, 'new', 1, 1, 'class', 'View', ''], [0, 'new', 2, 4, 'function', 'show', ''], [0, 'new', 5, 5, 'function', 'render', '']],
  );
  const lines = ['class View {}', 'function show(View, { Other }) {', '  return View.render() && Other;', '}', 'function render() {}'];
  const out = SymbolIndex.linkIdentifiers(index, lines, 'src/show.js', 'new');
  assert.deepEqual(linked(out[2]), ['render']);
  assert.deepEqual(linked(out[0]), ['View']);
});

test('a parameter or closure called like a function is not linked to a function of its name', () => {
  const index = indexOf(
    ['src/a.rs'],
    [[0, 'new', 1, 1, 'function', 'serve', ''], [0, 'new', 2, 6, 'function', 'served_when', ''], [0, 'new', 7, 7, 'function', 'f', '']],
  );
  const lines = [
    'fn serve() {}',
    'fn served_when(ready: &dyn Fn() -> bool, map: HashMap<K, V>,',
    '    serve: &mut dyn FnMut(&Attempts) -> Served,',
    ') -> Served {',
    '    let f = move |x| x; f(serve(&attempts))',
    '}',
    'fn f() {}',
  ];
  const out = SymbolIndex.linkIdentifiers(index, lines, 'src/a.rs', 'new');
  assert.deepEqual(linked(out[4]), []);
  assert.deepEqual(linked(out[0]), ['serve']);
});

test('a lower-case name in value position is not linked to a type or function', () => {
  const index = indexOf(
    ['src/a.rs'],
    [
      [0, 'new', 1, 1, 'function', 'paced', ''],
      [0, 'new', 2, 2, 'type', 'Service', ''],
      [0, 'new', 3, 3, 'macro', 'ensure', ''],
      [0, 'new', 4, 4, 'function', 'new', 'Project'],
      [0, 'new', 5, 5, 'module', 'engine', ''],
    ],
  );
  const lines = [
    'let f = paced; let g = service; paced(1);',
    'let s: Service = Service::default(); ensure!(s); ensure;',
    'Project::new(); engine::start(); x.paced();',
  ];
  const out = SymbolIndex.linkIdentifiers(index, lines, 'src/a.rs', 'new');
  assert.deepEqual(out.map(linked), [['paced'], ['Service', 'Service', 'ensure'], ['new', 'engine', 'paced']]);
});

test('a qualified use names its qualifier, so its definition ranks first', () => {
  const index = indexOf(['src/a.rs', 'src/b.rs'], [[0, 'new', 9, 9, 'function', 'new', 'Other'], [1, 'new', 1, 1, 'function', 'new', 'Project']]);
  const [out] = SymbolIndex.linkIdentifiers(index, ['Project::new();'], 'src/a.rs', 'new');
  const from = out.match(/data-from="([^"]*)"/)[1];
  const site = SymbolIndex.useSite(index, from);
  assert.deepEqual(site, { path: 'src/a.rs', side: 'new', qualifier: 'Project' });
  assert.equal(SymbolIndex.definitionsOf(index, 'new', site)[0].qualifier, 'Project');
});

test('the names a set of changed lines uses come in order of first use', () => {
  const index = indexOf(
    ['src/a.rs'],
    [[0, 'new', 1, 1, 'function', 'serve', ''], [0, 'new', 2, 2, 'type', 'Service', ''], [0, 'new', 3, 3, 'function', 'paced', '']],
  );
  const diff = {
    'src/a.rs': whole(['fn serve() {}', 'struct Service;', 'fn paced() {}', 'paced(Service::new()); // serve()', 'serve(); paced();']),
  };
  assert.deepEqual(SymbolIndex.usedIn(index, diff, 'src/a.rs', ['new:5', 'new:4']), ['serve', 'paced', 'Service']);
  assert.deepEqual(SymbolIndex.usedIn(index, diff, 'NOTES.md', ['new:1']), []);
});
