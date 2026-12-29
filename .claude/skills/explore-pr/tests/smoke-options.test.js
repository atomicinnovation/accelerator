const test = require('node:test');
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const SMOKE = path.join(__dirname, '..', 'scripts', 'smoke.js');

test('smoke refuses a browser named on the command line', () => {
  const page = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'explore-pr-smoke-options-')), 'page.html');
  fs.writeFileSync(page, '<!doctype html>');
  const result = spawnSync('node', [SMOKE, page, '--chrome', '/bin/false'], { encoding: 'utf8' });

  assert.equal(result.status, 2);
  assert.match(result.stderr, /unknown option --chrome/);
  assert.equal(result.stdout, '');
});
