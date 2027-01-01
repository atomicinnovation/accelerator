const test = require('node:test');
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const { chromePath, headlessPage } = require('../../diagram-kit/lib/browser.js');
const { hostedLayout, hostedLayoutHolds, serveHosted } = require('../scripts/smoke.js');

const BUILD = path.join(__dirname, '..', 'scripts', 'build.py');
const PLAN_DECK = path.join(__dirname, 'fixtures', 'plan-deck');
const needsChrome = { skip: chromePath() ? false : 'needs Chrome or Chromium' };

const temporary = () => fs.mkdtempSync(path.join(os.tmpdir(), 'explore-pr-smoke-hosted-'));

function builtDeck(change = html => html) {
  const folder = temporary();
  const deck = path.join(folder, 'deck');
  const hosted = path.join(folder, 'hosted');
  fs.cpSync(PLAN_DECK, deck, { recursive: true });
  const built = spawnSync('python3', [BUILD, deck, '--hosted', hosted], { encoding: 'utf8' });
  assert.equal(built.status, 0, built.stderr);
  const index = path.join(hosted, 'index.html');
  fs.writeFileSync(index, change(fs.readFileSync(index, 'utf8')));
  return hosted;
}

async function checked(folder) {
  const page = await headlessPage(chromePath());
  try { return await hostedLayout(page, folder); } finally { await page.close(); }
}

test('a hosted deck shows no closed box, at either width', needsChrome, async () => {
  const layout = await checked(builtDeck());

  assert.deepEqual(layout.shownThoughHidden, []);
  assert.deepEqual(layout.misframed, []);
  assert.ok(layout.routes > 1);
  assert.equal(hostedLayoutHolds(layout), true);
});

test('a hosted deck that displays its closed boxes fails, naming each', needsChrome, async () => {
  const layout = await checked(builtDeck(html => html.replace('[hidden]{display:none!important}', '')));

  for (const width of [1280, 390]) {
    for (const box of ['div#tip.tip', 'div#undo-toast.toast', 'div#keys-help.keys-help']) {
      assert.ok(layout.shownThoughHidden.some(each => each.width === width && each.element === box), `${box} at ${width}`);
    }
  }
  assert.equal(hostedLayoutHolds(layout), false);
});

test('a hosted deck that loses its document head fails, naming what is wrong', needsChrome, async () => {
  const layout = await checked(builtDeck(html => html.slice(html.indexOf('<title>'))));

  assert.deepEqual(layout.misframed, [
    { width: 1280, faults: ['a gap round the page', 'quirks mode', 'not read as UTF-8'] },
    { width: 390, faults: ['a gap round the page', 'quirks mode', 'not read as UTF-8', 'laid out 980px wide'] },
  ]);
  assert.equal(hostedLayoutHolds(layout), false);
});

test('a hosted folder whose page never starts fails', () => {
  assert.equal(hostedLayoutHolds({ routes: 0, shownThoughHidden: [], misframed: [] }), false);
});

test('smoke refuses --hosted with no folder', () => {
  const result = spawnSync('node', [path.join(__dirname, '..', 'scripts', 'smoke.js'), 'page.html', '--hosted'], { encoding: 'utf8' });

  assert.equal(result.status, 2);
  assert.match(result.stderr, /--hosted needs the folder/);
});

test('the hosted layout is served on the loopback address, and only its own files', async () => {
  const folder = temporary();
  fs.writeFileSync(path.join(folder, 'index.html'), 'the page');
  fs.writeFileSync(path.join(folder, 'content.json'), '{}');
  fs.writeFileSync(path.join(folder, 'notes.txt'), 'not the deck');

  const server = await serveHosted(folder);
  const answer = async name => { const reply = await fetch(new URL(name, server.url)); return [reply.status, reply.headers.get('content-type')]; };
  try {
    assert.equal(new URL(server.url).hostname, '127.0.0.1');
    assert.deepEqual(await answer(''), [200, 'text/html']);
    assert.deepEqual(await answer('content.json'), [200, 'application/json']);
    assert.equal((await answer('commits.json'))[0], 404);
    assert.equal((await answer('notes.txt'))[0], 404);
    assert.equal((await answer('..%2Fsecret'))[0], 404);
  } finally {
    server.close();
  }
});
