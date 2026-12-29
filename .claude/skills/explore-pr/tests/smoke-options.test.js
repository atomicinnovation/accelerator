const test = require('node:test');
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const SMOKE = path.join(__dirname, '..', 'scripts', 'smoke.js');
const { shotPath } = require(SMOKE);

test('smoke refuses a browser named on the command line', () => {
  const page = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'explore-pr-smoke-options-')), 'page.html');
  fs.writeFileSync(page, '<!doctype html>');
  const result = spawnSync('node', [SMOKE, page, '--chrome', '/bin/false'], { encoding: 'utf8' });

  assert.equal(result.status, 2);
  assert.match(result.stderr, /unknown option --chrome/);
  assert.equal(result.stdout, '');
});

test('a route\'s picture is named by the route inside the shots directory', () => {
  assert.equal(shotPath('/shots', 'tour-c1'), path.join('/shots', 'tour-c1'));
  assert.equal(shotPath('/shots', 'overview-phone'), path.join('/shots', 'overview-phone'));
});

test('a route built from a hostile chapter id names no picture', () => {
  for (const chapter of ['../../.claude/skills/s/scripts/planted', 'a/b', 'a b']) {
    assert.equal(shotPath('/shots', 'tour-' + chapter), null, chapter);
  }
});

test('a route that is not a plain file name names no picture', () => {
  for (const route of ['..', '.', '', '/abs', null, 7]) {
    assert.equal(shotPath('/shots', route), null, String(route));
  }
});
