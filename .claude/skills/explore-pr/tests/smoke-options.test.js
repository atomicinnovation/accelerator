const test = require('node:test');
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const SMOKE = path.join(__dirname, '..', 'scripts', 'smoke.js');
const { shotPath } = require('../../diagram-kit/lib/browser.js');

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

function recordingDevtools() {
  const sent = [];
  const png = Buffer.from('png').toString('base64');
  const replies = {
    'Page.getLayoutMetrics': { result: { cssContentSize: { width: 100, height: 100 } } },
    'Page.captureScreenshot': { result: { data: png } },
  };
  return { sent, send: async method => { sent.push(method); return replies[method]; } };
}

for (const capture of ['captureViewport', 'captureWholePage']) {
  test(`${capture} takes no picture for a hostile route and writes nothing`, async () => {
    const shots = fs.mkdtempSync(path.join(os.tmpdir(), 'explore-pr-smoke-shots-'));
    const cdp = recordingDevtools();

    assert.equal(await require(SMOKE)[capture](cdp, shots, '../escaped'), false);
    assert.deepEqual(cdp.sent, []);
    assert.deepEqual(fs.readdirSync(shots), []);
    assert.deepEqual(fs.readdirSync(path.dirname(shots)).filter(name => name.startsWith('escaped')), []);
  });

  test(`${capture} writes a plain route's picture inside the shots directory`, async () => {
    const shots = fs.mkdtempSync(path.join(os.tmpdir(), 'explore-pr-smoke-shots-'));

    assert.equal(await require(SMOKE)[capture](recordingDevtools(), shots, 'overview'), true);
    assert.ok(fs.readdirSync(shots).every(name => name.startsWith('overview') && name.endsWith('.png')));
    assert.ok(fs.readdirSync(shots).length > 0);
  });
}

test('the version-swap host opens the page from a file, served by no server', () => {
  const page = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'explore-pr-smoke-swap-')), 'page.html');
  fs.writeFileSync(page, '<!doctype html><html><head><title>Deck</title></head><body>deck body</body></html>');

  const host = require(SMOKE).swapHost(page);
  const opened = new URL(host.url);
  const hostPage = fs.readFileSync(opened, 'utf8');
  host.close();

  assert.equal(opened.protocol, 'file:');
  assert.match(hostPage, /__swapHost/);
  assert.match(hostPage, /deck body/);
  assert.equal(fs.existsSync(opened), false);
});

test('the version-swap host holds the whole page, script ends and replacement patterns intact, under the frame shim', () => {
  const deck = '<!doctype html><html><head><title>Deck</title></head><body><script>var end = "</script>"; var kept = "$& $\' $1";</script></body></html>';
  const page = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'explore-pr-smoke-swap-')), 'page.html');
  fs.writeFileSync(page, deck);

  const host = require(SMOKE).swapHost(page);
  const hostPage = fs.readFileSync(new URL(host.url), 'utf8');
  host.close();
  const held = JSON.parse(/window\.__swapDeck = (".*?");<\/script>/s.exec(hostPage)[1]);

  assert.ok(held.startsWith('<!doctype html><html><head><base href="about:srcdoc"><script>'), held.slice(0, 120));
  assert.match(held, /window\.frameElement/);
  assert.ok(held.endsWith('</head><body><script>var end = "</script>"; var kept = "$& $\' $1";</script></body></html>'));
  assert.equal(held.replace(/<base href="about:srcdoc"><script>[\s\S]*?<\/script>/, ''), deck);
});
