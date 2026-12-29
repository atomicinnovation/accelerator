const test = require('node:test');
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const CLI = path.join(__dirname, '..', 'bin', 'diagram.js');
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
