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
const definitionOf = (index, name, qualifier = '') => index.definitions.get(name).find(d => d.qualifier === qualifier);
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
  const uses = SymbolIndex.usesOf(index, { 'src/a.rs': whole(lines) }, definitionOf(index, 'paced'));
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
  assert.deepEqual(SymbolIndex.usesOf(index, diff, definitionOf(index, 'paced')), { total: 1, uses: [{ path: 'src/a.rs', line: 6 }], sharedBy: 1 });
});

test('uses are worked out once per definition', () => {
  const index = indexOf(['src/a.rs'], [[0, 'new', 1, 1, 'function', 'paced', '']]);
  const diff = { 'src/a.rs': whole(['fn paced() {}', 'paced();']) };
  const first = SymbolIndex.usesOf(index, diff, definitionOf(index, 'paced'));
  diff['src/a.rs'] = whole(['fn paced() {}']);
  assert.equal(SymbolIndex.usesOf(index, diff, definitionOf(index, 'paced')), first);
});

test('identifiers are linked outside tags, strings and comments only', () => {
  const index = indexOf(['src/a.rs'], [[0, 'new', 11, 11, 'function', 'serve', ''], [0, 'new', 12, 12, 'type', 'Service', '']]);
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
  const lines = ['class View {}', 'function show(View, { Other }) {', '  return View.render() && Other;', '}', 'function render() {}', 'new View();'];
  const out = SymbolIndex.linkIdentifiers(index, lines, 'src/show.js', 'new');
  assert.deepEqual(linked(out[2]), ['render']);
  assert.deepEqual(linked(out[5]), ['View']);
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
    'serve();',
  ];
  const out = SymbolIndex.linkIdentifiers(index, lines, 'src/a.rs', 'new');
  assert.deepEqual(linked(out[4]), []);
  assert.deepEqual(linked(out[7]), ['serve']);
});

test('a lower-case name in value position is not linked to a type or function', () => {
  const index = indexOf(
    ['src/a.rs'],
    [
      [0, 'new', 11, 11, 'function', 'paced', ''],
      [0, 'new', 12, 12, 'type', 'Service', ''],
      [0, 'new', 13, 13, 'macro', 'ensure', ''],
      [0, 'new', 14, 14, 'function', 'new', 'Project'],
      [0, 'new', 15, 15, 'module', 'engine', ''],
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
  assert.deepEqual(site, { path: 'src/a.rs', side: 'new', qualifier: 'Project', shape: 'call' });
  assert.equal(SymbolIndex.definitionsOf(index, 'new', site)[0].qualifier, 'Project');
});

const firstDefinitionAt = (index, html, file) => {
  const [out] = SymbolIndex.linkIdentifiers(index, [html], file, 'new');
  const [, name, from] = out.match(/data-peek="symbol:(\w+)" data-from="([^"]*)"/);
  return SymbolIndex.definitionsOf(index, name, SymbolIndex.useSite(index, from))[0];
};

test('a call ranks functions and methods before modules, types and constants, even in its own file', () => {
  const index = indexOf(
    ['tests/store.rs', 'src/lib.rs', 'src/store.rs'],
    [
      [0, 'new', 10, 10, 'module', 'store', ''],
      [0, 'new', 11, 11, 'constant', 'store', ''],
      [1, 'new', 3, 3, 'type', 'store', ''],
      [2, 'new', 5, 9, 'function', 'store', ''],
    ],
  );
  const first = firstDefinitionAt(index, 'let s = store(&path);', 'tests/store.rs');
  assert.deepEqual([first.kind, first.path], ['function', 'src/store.rs']);
});

test('a type-shaped use ranks types before functions and modules', () => {
  const index = indexOf(
    ['src/clock.rs', 'src/time/clock.rs'],
    [
      [0, 'new', 10, 12, 'function', 'Clock', ''],
      [0, 'new', 13, 13, 'module', 'Clock', ''],
      [1, 'new', 2, 8, 'type', 'Clock', ''],
    ],
  );
  assert.equal(firstDefinitionAt(index, 'let c: Clock = Clock(0);', 'src/clock.rs').kind, 'type');
});

test('within a shape, the qualifier, file and directory still decide', () => {
  const index = indexOf(
    ['src/a/use.rs', 'src/a/near.rs', 'src/far.rs'],
    [
      [2, 'new', 1, 1, 'function', 'store', ''],
      [1, 'new', 1, 1, 'function', 'store', ''],
      [0, 'new', 10, 10, 'module', 'store', ''],
    ],
  );
  assert.equal(firstDefinitionAt(index, 'store();', 'src/a/use.rs').path, 'src/a/near.rs');
  assert.equal(firstDefinitionAt(index, 'store::open();', 'src/a/use.rs').path, 'src/a/use.rs');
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

test('a declaration\'s own name stays text, while the names it uses link', () => {
  const index = indexOf(
    ['src/store.rs'],
    [
      [0, 'new', 1, 1, 'function', 'store', ''],
      [0, 'new', 2, 2, 'type', 'Store', ''],
      [0, 'new', 3, 5, 'impl', 'Store', ''],
      [0, 'new', 4, 4, 'function', 'walk', 'Store'],
      [0, 'old', 1, 1, 'function', 'store', ''],
    ],
  );
  const lines = ['fn store(path: &Path) -> Store { todo!() }', 'struct Store;', 'impl Store {', '    fn walk(&self) { walk(); }', '}'];
  const out = SymbolIndex.linkIdentifiers(index, lines, 'src/store.rs', 'new');
  assert.deepEqual(out.map(linked), [['Store'], [], ['Store'], ['walk'], []]);
  assert.ok(out[3].startsWith('    fn walk(&self)'), out[3]);
  assert.deepEqual(linked(SymbolIndex.linkIdentifiers(index, [lines[0]], 'src/store.rs', 'old')[0]), ['Store']);
  const diff = { 'src/store.rs': whole(lines) };
  assert.deepEqual(SymbolIndex.usedIn(index, diff, 'src/store.rs', ['new:2', 'new:1']), ['Store']);
});

test('uses of a method count its qualified calls, and method calls only where no other definition is nearer', () => {
  const index = indexOf(
    ['src/support.rs', 'src/ports.rs', 'tests/fetch.rs'],
    [
      [0, 'new', 1, 1, 'type', 'Project', ''],
      [0, 'new', 3, 3, 'function', 'new', 'Project'],
      [0, 'new', 4, 4, 'function', 'again', 'Project'],
      [1, 'new', 2, 2, 'function', 'new', 'Unavailable'],
    ],
  );
  const diff = {
    'src/support.rs': whole(['pub struct Project;', 'impl Project {', '    pub fn new() -> Self { Project }', '    pub fn again() -> Self { Self::new() }', '}']),
    'src/ports.rs': whole(['impl Unavailable {', '    pub fn new() -> Self { Unavailable }', '}', 'fn make() { let u = x.new(); }']),
    'tests/fetch.rs': added(['let p = Project::new();', 'let u = Unavailable::new();', 'let v = Vec::new();', 'let q = builder.new();', 'let w = HashMap::new(new);']),
  };
  const project = SymbolIndex.usesOf(index, diff, definitionOf(index, 'new', 'Project'));
  assert.deepEqual(project.uses, [{ path: 'src/support.rs', line: 4 }, { path: 'tests/fetch.rs', line: 1 }, { path: 'tests/fetch.rs', line: 4 }]);
  assert.equal(project.sharedBy, 2);
  const unavailable = SymbolIndex.usesOf(index, diff, definitionOf(index, 'new', 'Unavailable'));
  assert.deepEqual(unavailable.uses, [{ path: 'src/ports.rs', line: 4 }, { path: 'tests/fetch.rs', line: 2 }, { path: 'tests/fetch.rs', line: 4 }]);
});

test('uses of a free function or a type count its bare uses and paths through its module', () => {
  const index = indexOf(
    ['src/timing.rs', 'src/pacer.rs', 'src/main.rs'],
    [[0, 'new', 1, 1, 'function', 'paced', ''], [0, 'new', 2, 2, 'type', 'Window', ''], [1, 'new', 2, 2, 'function', 'paced', 'Pacer']],
  );
  const diff = {
    'src/timing.rs': whole(['pub fn paced() {}', 'pub struct Window;']),
    'src/pacer.rs': whole(['impl Pacer {', '    pub fn paced(&self) {}', '}']),
    'src/main.rs': added(['paced();', 'pacer.paced();', 'Pacer::paced();', 'timing::paced();', 'other::paced();', 'let w: Window = crate::Window;']),
  };
  assert.deepEqual(SymbolIndex.usesOf(index, diff, definitionOf(index, 'paced')).uses.map(use => use.line), [1, 4]);
  assert.deepEqual(SymbolIndex.usesOf(index, diff, definitionOf(index, 'paced', 'Pacer')).uses.map(use => use.line), [2, 3]);
  assert.deepEqual(SymbolIndex.usesOf(index, diff, definitionOf(index, 'Window')), { total: 1, uses: [{ path: 'src/main.rs', line: 6 }], sharedBy: 1 });
});

test('a name shared by several definitions counts for each only the uses that can be it', () => {
  const index = indexOf(
    ['src/alpha.rs', 'src/beta.rs', 'src/main.rs'],
    [[0, 'new', 1, 1, 'function', 'run', ''], [1, 'new', 1, 1, 'function', 'run', '']],
  );
  const diff = {
    'src/alpha.rs': whole(['pub fn run() {}', 'fn again() { run(); }']),
    'src/beta.rs': whole(['pub fn run() {}']),
    'src/main.rs': added(['alpha::run();', 'beta::run();', 'run();']),
  };
  const alpha = SymbolIndex.usesOf(index, diff, SymbolIndex.definitionsOf(index, 'run', { path: 'src/alpha.rs' })[0]);
  const beta = SymbolIndex.usesOf(index, diff, SymbolIndex.definitionsOf(index, 'run', { path: 'src/beta.rs' })[0]);
  assert.deepEqual(alpha, { total: 3, uses: [{ path: 'src/alpha.rs', line: 2 }, { path: 'src/main.rs', line: 1 }, { path: 'src/main.rs', line: 3 }], sharedBy: 2 });
  assert.deepEqual(beta.uses, [{ path: 'src/main.rs', line: 2 }, { path: 'src/main.rs', line: 3 }]);
});

const OUTSIDE = { path: 'cli/research/src/project.rs', line: 40, end: 42, kind: 'function', name: 'start', qualifier: '', text: 'pub fn start() {\n    go()\n}' };

test('a changed definition ranks before an outside one', () => {
  const index = SymbolIndex.of({ languages: { rust: RUST }, files: ['cli/research/src/engine.rs'], declarations: [[0, 'new', 3, 5, 'function', 'start', '']], outside: [OUTSIDE] });
  const ranked = SymbolIndex.definitionsOf(index, 'start', { path: 'cli/research/src/use.rs', side: 'new', qualifier: '' });
  assert.deepEqual(ranked.map(d => [d.path, d.changed]), [['cli/research/src/engine.rs', true], ['cli/research/src/project.rs', false]]);
});

test('an outside definition carries its excerpt, and links where the change uses it', () => {
  const index = SymbolIndex.of({ languages: { rust: RUST }, files: ['src/go.rs'], declarations: [], outside: [OUTSIDE] });
  const [definition] = SymbolIndex.definitionsOf(index, 'start', { path: 'src/go.rs', side: 'new', qualifier: '' });
  assert.deepEqual(definition, { ...OUTSIDE, side: 'new', changed: false });
  assert.deepEqual(linked(SymbolIndex.linkIdentifiers(index, ['start();'], 'src/go.rs', 'new')[0]), ['start']);
  assert.equal(SymbolIndex.usesOf(index, { 'src/go.rs': added(['start();']) }, definition).total, 1);
});

const SERVING = indexOf(
  ['src/serving.rs', 'src/gone.rs'],
  [
    [0, 'new', 3, 40, 'impl', 'Service', ''],
    [0, 'new', 5, 20, 'function', 'serve', 'Service'],
    [0, 'new', 22, 38, 'function', 'stop', 'Service'],
    [0, 'new', 42, 42, 'constant', 'LIMIT', ''],
    [0, 'old', 5, 12, 'function', 'serve', 'Service'],
    [1, 'old', 1, 9, 'function', 'retired', ''],
  ],
);

test('the enclosing block of a passage is the smallest declaration that contains it', () => {
  const block = SymbolIndex.enclosing(SERVING, 'src/serving.rs', 'new', 9, 12);
  assert.deepEqual([block.kind, block.name, block.line, block.end], ['function', 'serve', 5, 20]);
});

test('a passage spanning two functions is enclosed by the impl that holds both', () => {
  const block = SymbolIndex.enclosing(SERVING, 'src/serving.rs', 'new', 18, 25);
  assert.deepEqual([block.name, block.line, block.end], ['Service', 3, 40]);
});

test('a passage at the top level has no enclosing block', () => {
  assert.equal(SymbolIndex.enclosing(SERVING, 'src/serving.rs', 'new', 1, 2), null);
  assert.equal(SymbolIndex.enclosing(SERVING, 'src/unindexed.rs', 'new', 1, 2), null);
});

test('a passage on the base side looks in base declarations', () => {
  const block = SymbolIndex.enclosing(SERVING, 'src/serving.rs', 'old', 6, 8);
  assert.deepEqual([block.side, block.line, block.end], ['old', 5, 12]);
  assert.equal(SymbolIndex.enclosing(SERVING, 'src/gone.rs', 'old', 2, 4).name, 'retired');
});

test('an impl block encloses what it holds but is never a definition', () => {
  assert.equal(SymbolIndex.definitionsOf(SERVING, 'Service', { path: 'src/serving.rs', side: 'new' }).length, 0);
  assert.deepEqual(linked(SymbolIndex.linkIdentifiers(SERVING, ['let s = Service::default();'], 'src/main.rs', 'new')[0]), []);
});
