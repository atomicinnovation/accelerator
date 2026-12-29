const test = require('node:test');
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const { requiredChrome, shotPath, drawingShotPath } = require('../lib/browser.js');

const CLI = path.join(__dirname, '..', 'bin', 'diagram.js');
const CHECK = path.join(__dirname, '..', 'tools', 'check-page.js');
const MEASURE = path.join(__dirname, '..', 'tools', 'measure-fonts.js');
const METRICS = path.join(__dirname, '..', 'lib', 'font-metrics.js');
const FIXTURES = path.join(__dirname, 'fixtures');
const BOXES = { id: 'd1', kind: 'boxes', title: 'Two boxes', boxes: [{ id: 'a', label: 'alpha' }, { id: 'b', label: 'beta' }] };

function workdir() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'diagram-kit-options-'));
  fs.writeFileSync(path.join(dir, 'spec.json'), JSON.stringify(BOXES));
  return dir;
}
const withoutFixtureNotations = () => {
  const environment = { ...process.env };
  delete environment.DIAGRAM_KIT_NOTATIONS;
  return environment;
};
const diagram = (dir, args, environment = withoutFixtureNotations()) =>
  spawnSync('node', [CLI, ...args], { cwd: dir, encoding: 'utf8', env: environment });

test('render refuses a notations directory named on the command line', () => {
  const dir = workdir();
  const result = diagram(dir, ['render', 'spec.json', '--out', 'out.html', '--notations', FIXTURES]);

  assert.equal(result.status, 2);
  assert.match(result.stderr, /unknown option --notations/);
  assert.equal(fs.existsSync(path.join(dir, 'out.html')), false);
});

test('bundle refuses a notations directory named on the command line', () => {
  const result = diagram(workdir(), ['bundle', '--notations', FIXTURES]);

  assert.equal(result.status, 2);
  assert.match(result.stderr, /unknown option --notations/);
  assert.equal(result.stdout, '');
});

test('the fixture notations are chosen through DIAGRAM_KIT_NOTATIONS', () => {
  const dir = workdir();
  const chosen = diagram(dir, ['prepare', 'spec.json'], { ...withoutFixtureNotations(), DIAGRAM_KIT_NOTATIONS: FIXTURES });
  const beside = diagram(dir, ['prepare', 'spec.json']);

  assert.equal(chosen.status, 0, chosen.stderr);
  assert.deepEqual(JSON.parse(chosen.stdout).kinds.sort(), ['boxes', 'words']);
  assert.ok(!JSON.parse(beside.stdout).kinds.includes('boxes'));
});

test('check-page refuses a browser named on the command line', () => {
  const result = spawnSync('node', [CHECK, path.join(workdir(), 'spec.json'), '--chrome', '/bin/false'], { encoding: 'utf8' });

  assert.equal(result.status, 2);
  assert.match(result.stderr, /unknown option --chrome/);
  assert.equal(result.stdout, '');
});

test('measure-fonts refuses a browser named on the command line', () => {
  const before = fs.statSync(METRICS).mtimeMs;
  const result = spawnSync('node', [MEASURE, '--chrome', '/bin/false'], { encoding: 'utf8' });

  assert.equal(result.status, 2);
  assert.match(result.stderr, /unknown option --chrome/);
  assert.equal(fs.statSync(METRICS).mtimeMs, before);
});

test('with no browser among the candidates and no CHROME, the error says to set CHROME', () => {
  assert.throws(() => requiredChrome('check a page', { environment: {}, candidates: [] }), /Chrome or Chromium is needed to check a page; set CHROME/);
});

test('CHROME chooses the browser before any candidate', () => {
  assert.equal(requiredChrome('check a page', { environment: { CHROME: process.execPath }, candidates: ['/bin/sh'] }), process.execPath);
});

test('a drawing\'s picture is named by its id inside the shots directory', () => {
  assert.equal(shotPath('/shots', 'd1'), path.join('/shots', 'd1'));
  assert.equal(shotPath('/shots', 'class-diagram_2.v1'), path.join('/shots', 'class-diagram_2.v1'));
});

test('a drawing id that is not a plain file name names no picture', () => {
  for (const hostile of ['../../.claude/skills/s/scripts/planted', 'a/b', '..', '.', '', 'a b', '/abs', null, 7]) {
    assert.equal(shotPath('/shots', hostile), null, hostile);
  }
});

test('a drawing whose id is a plain file name keeps it as its picture\'s name', () => {
  assert.equal(drawingShotPath('/shots', 'd1'), path.join('/shots', 'd1'));
  assert.equal(drawingShotPath('/shots', 'class-diagram_2.v1'), path.join('/shots', 'class-diagram_2.v1'));
});

test('a drawing whose id is not a plain file name gets a safe name inside the shots directory', () => {
  for (const id of ['../../.claude/skills/s/scripts/planted', 'a/b', '..', '.', 'a b', '/abs', '.hidden', 'x'.repeat(400)]) {
    const shot = drawingShotPath('/shots', id);
    assert.equal(path.dirname(shot), '/shots', id);
    assert.match(path.basename(shot), /^[A-Za-z0-9_-][A-Za-z0-9_.-]{0,99}$/, id);
  }
});

test('a drawing id made safe keeps its characters that were safe, with a short hash of the id', () => {
  assert.match(path.basename(drawingShotPath('/shots', 'a/b')), /^a-b-[0-9a-f]{8}$/);
});

test('drawing ids that are made safe alike still get pictures of their own', () => {
  const names = ['a/b', 'a b', 'a:b', 'a-b'].map(id => drawingShotPath('/shots', id));
  assert.equal(new Set(names).size, names.length);
});

test('a drawing id that cannot be made safe names no picture', () => {
  for (const id of ['', null, 7, undefined]) {
    assert.equal(drawingShotPath('/shots', id), null, String(id));
  }
});

test('a plain drawing id of up to 100 characters keeps its name, and a longer one is made safe', () => {
  assert.equal(drawingShotPath('/shots', 'x'.repeat(100)), path.join('/shots', 'x'.repeat(100)));
  assert.match(path.basename(drawingShotPath('/shots', 'x'.repeat(101))), /^x{91}-[0-9a-f]{8}$/);
});
