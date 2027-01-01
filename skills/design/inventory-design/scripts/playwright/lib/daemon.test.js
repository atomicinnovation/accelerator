// Unit tests for daemon timer/state-machine logic that don't require launching Chromium.
// The daemon is started with mock Playwright and a fast-parameterised wall-clock.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync, existsSync, readFileSync, writeFileSync, openSync, closeSync } from 'node:fs';
import { fork as forkChild } from 'node:child_process';
import { resolve } from 'node:path';
import { tmpdir } from 'node:os';
import { realpathSync } from 'node:fs';
import { request } from 'node:http';
import { resolve as pathResolve } from 'node:path';
import { readServerInfo, SERVER_STOPPED_FILE } from './state.js';
import { budgetFrom, daemonGracesFrom, originOf } from './daemon.js';
import {
  CONTENTION_ALLOWANCE_MS,
  DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS,
  eventually,
  IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS,
} from './__fixtures__/test-timing.js';

const CLEAN_UP_PAUSE_MS = 300;
const CASE_TIMEOUT_MS =
  DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + CONTENTION_ALLOWANCE_MS + CLEAN_UP_PAUSE_MS;

function withTmpDir(fn) {
  const dir = realpathSync(mkdtempSync(resolve(tmpdir(), 'daemon-test-')));
  return Promise.resolve(fn(dir)).finally(async () => {
    // Brief pause so any still-running daemon subprocess can flush and exit
    await new Promise(r => setTimeout(r, CLEAN_UP_PAUSE_MS));
    try { rmSync(dir, { recursive: true, force: true }); } catch {}
  });
}

async function sendRaw(url, body, headers) {
  return new Promise((resolve, reject) => {
    const data = JSON.stringify(body);
    const u = new URL(url);
    const req = request({ hostname: u.hostname, port: u.port, path: u.pathname + u.search, method: 'POST',
      headers: { 'content-type': 'application/json', 'content-length': Buffer.byteLength(data), ...headers },
    }, res => {
      const chunks = [];
      res.on('data', c => chunks.push(c));
      res.on('end', () => {
        try { resolve(JSON.parse(Buffer.concat(chunks).toString('utf8'))); }
        catch (e) { reject(e); }
      });
    });
    req.on('error', reject);
    req.write(data);
    req.end();
  });
}

async function send(url, body, headers = {}) {
  return new Promise((resolve, reject) => {
    const data = JSON.stringify(body);
    const u = new URL(url);
    const req = request({ hostname: u.hostname, port: u.port, path: '/', method: 'POST',
      headers: { 'content-type': 'application/json', 'content-length': Buffer.byteLength(data), ...authed(headers) },
    }, res => {
      const chunks = [];
      res.on('data', c => chunks.push(c));
      res.on('end', () => {
        try { resolve(JSON.parse(Buffer.concat(chunks).toString('utf8'))); }
        catch (e) { reject(e); }
      });
    });
    req.on('error', reject);
    req.write(data);
    req.end();
  });
}

async function waitForInfo(stateDir, ms = DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS) {
  const deadline = Date.now() + ms;
  while (Date.now() < deadline) {
    const info = readServerInfo(stateDir);
    if (info?.url) return info;
    await new Promise(r => setTimeout(r, 50));
  }
  throw new Error(`server-info.json did not appear within ${ms}ms in ${stateDir}`);
}


// The daemon reads its identity off an inherited descriptor before it publishes
// anything, so a test that forks it must supply one — the launcher's job in
// production.
//
// A real pipe, written after the fork, because that is the only faithful shape:
// the pid is not knowable until the child exists, which is exactly why the
// launcher cannot pass it through the environment. `fork` puts its IPC channel
// at stdio index 3, so the handoff pipe lands at 4.
const HANDOFF_FD = 4;
const TEST_TOKEN = 'testtokentesttokentesttokentest0';

function forkDaemon(dir, extraEnv = {}) {
  const child = forkChild(
    pathResolve(import.meta.dirname, '../run.js'),
    ['daemon', '--state-dir', dir],
    {
      env: {
        ...process.env,
        ACCELERATOR_PLAYWRIGHT_IDENTITY_FD: String(HANDOFF_FD),
        ...extraEnv,
      },
      detached: false,
      stdio: ['pipe', 'pipe', 'pipe', 'ipc', 'pipe'],
    }
  );
  // Closing the write end is what gives the daemon a deterministic EOF.
  child.stdio[HANDOFF_FD].end(
    `${child.pid}\n1700000000\np\n${TEST_TOKEN}\n`
  );
  return child;
}

// Every request the daemon accepts must carry the token.
function authed(extra = {}) {
  return { 'x-accelerator-token': TEST_TOKEN, ...extra };
}

test('protocol mismatch returns protocol-mismatch error', { timeout: CASE_TIMEOUT_MS }, async () => {
  await withTmpDir(async dir => {
    const daemonEnv = { ...process.env, ACCELERATOR_PLAYWRIGHT_IDLE_MS: '5000' };
    const child = forkDaemon(dir, daemonEnv);
    try {
      const info = await waitForInfo(dir);
      const res = await send(info.url, { protocol: 999, command: 'ping' });
      assert.equal(res.error, 'protocol-mismatch');
      assert.equal(res.category, 'protocol');
    } finally {
      child.kill('SIGTERM');
    }
  });
});

test('daemon-status returns state: running', { timeout: CASE_TIMEOUT_MS }, async () => {
  await withTmpDir(async dir => {
    const daemonEnv = { ...process.env, ACCELERATOR_PLAYWRIGHT_IDLE_MS: '5000' };
    const child = forkDaemon(dir, daemonEnv);
    try {
      const info = await waitForInfo(dir);
      const res = await send(info.url, { protocol: 1, command: 'daemon-status' });
      assert.equal(res.state, 'running');
      assert.equal(res.pid, info.pid);
    } finally {
      child.kill('SIGTERM');
    }
  });
});

test('daemon-stop writes server-stopped.json and removes state files', { timeout: CASE_TIMEOUT_MS }, async () => {
  await withTmpDir(async dir => {
    const daemonEnv = { ...process.env, ACCELERATOR_PLAYWRIGHT_IDLE_MS: '30000' };
    const child = forkDaemon(dir, daemonEnv);
    try {
      const info = await waitForInfo(dir);
      const res = await send(info.url, { protocol: 1, command: 'daemon-stop' });
      assert.equal(res.ok, true);
      await eventually(
        () => existsSync(resolve(dir, SERVER_STOPPED_FILE)),
        CONTENTION_ALLOWANCE_MS,
        'server-stopped.json did not appear for a daemon told to stop'
      );
    } finally {
      try { child.kill('SIGTERM'); } catch {}
    }
  });
});

test('daemon module declares IDLE_MS default of 10 minutes', async () => {
  const src = readFileSync(
    new URL('./daemon.js', import.meta.url).pathname, 'utf8');
  // Pin the default value at the source level (avoid runtime probe
  // requiring a 10-minute wait).
  assert.match(src, /IDLE_MS\s*=\s*parseInt\(process\.env\.ACCELERATOR_PLAYWRIGHT_IDLE_MS\s*\|\|\s*'600000'/);
});

test('idle timer shuts down daemon and writes server-stopped.json', { timeout: 30000 }, async () => {
  await withTmpDir(async dir => {
    const daemonEnv = {
      ...process.env,
      ACCELERATOR_PLAYWRIGHT_IDLE_MS: String(IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS),
    };
    const child = forkDaemon(dir, daemonEnv);
    try {
      await waitForInfo(dir);
      await eventually(
        () => existsSync(resolve(dir, SERVER_STOPPED_FILE)),
        IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS + CONTENTION_ALLOWANCE_MS,
        'server-stopped.json did not appear for a daemon sent no traffic'
      );
    } finally {
      try { child.kill('SIGTERM'); } catch {}
    }
  });
});

// The token defends two things the 0600 file cannot: a different local user on
// a shared host (a loopback socket is not a uid boundary), and the pages the
// crawl itself visits reaching this port by CSRF or DNS rebinding.

test('a request without the token is refused from the first connection', { timeout: CASE_TIMEOUT_MS }, async () => {
  await withTmpDir(async dir => {
    const child = forkDaemon(dir, { ACCELERATOR_PLAYWRIGHT_IDLE_MS: '5000' });
    try {
      const info = await waitForInfo(dir);
      const res = await sendRaw(info.url, { protocol: 1, command: 'ping' }, {});
      assert.equal(res.error, 'unauthenticated');
    } finally {
      child.kill('SIGTERM');
    }
  });
});

test('a request with the wrong token is refused', { timeout: CASE_TIMEOUT_MS }, async () => {
  await withTmpDir(async dir => {
    const child = forkDaemon(dir, { ACCELERATOR_PLAYWRIGHT_IDLE_MS: '5000' });
    try {
      const info = await waitForInfo(dir);
      for (const wrong of ['', 'short', `${TEST_TOKEN}x`, TEST_TOKEN.replace('0', '1')]) {
        const res = await sendRaw(info.url, { protocol: 1, command: 'ping' }, { 'x-accelerator-token': wrong });
        assert.equal(res.error, 'unauthenticated', JSON.stringify(wrong));
      }
    } finally {
      child.kill('SIGTERM');
    }
  });
});

test('a request carrying an Origin header is refused whatever its token', { timeout: CASE_TIMEOUT_MS }, async () => {
  // A legitimate client never sends one, and a browser cannot suppress it — so
  // its presence means the request came from a page.
  await withTmpDir(async dir => {
    const child = forkDaemon(dir, { ACCELERATOR_PLAYWRIGHT_IDLE_MS: '5000' });
    try {
      const info = await waitForInfo(dir);
      const res = await sendRaw(info.url, { protocol: 1, command: 'ping' }, {
        'x-accelerator-token': TEST_TOKEN,
        origin: 'https://evil.example.com',
      });
      assert.equal(res.error, 'origin-rejected');
    } finally {
      child.kill('SIGTERM');
    }
  });
});

test('a valid token presented as a query parameter is still refused', { timeout: CASE_TIMEOUT_MS }, async () => {
  // Query strings land in logs, referrers and process listings.
  await withTmpDir(async dir => {
    const child = forkDaemon(dir, { ACCELERATOR_PLAYWRIGHT_IDLE_MS: '5000' });
    try {
      const info = await waitForInfo(dir);
      const res = await sendRaw(
        `${info.url}?x-accelerator-token=${TEST_TOKEN}`,
        { protocol: 1, command: 'ping' },
        {}
      );
      assert.equal(res.error, 'token-rejected');
    } finally {
      child.kill('SIGTERM');
    }
  });
});

test('the published record carries the launcher-supplied identity', { timeout: CASE_TIMEOUT_MS }, async () => {
  await withTmpDir(async dir => {
    const child = forkDaemon(dir, { ACCELERATOR_PLAYWRIGHT_IDLE_MS: '5000' });
    try {
      const info = await waitForInfo(dir);
      assert.equal(info.pid, child.pid);
      assert.equal(info.start_time, 1700000000);
      assert.equal(info.start_time_source, 'probe');
      assert.equal(info.token, TEST_TOKEN);
    } finally {
      child.kill('SIGTERM');
    }
  });
});

test('a daemon whose handoff never arrives exits without publishing', { timeout: CASE_TIMEOUT_MS }, async () => {
  // The launcher-crashed-mid-handoff case: an immediate EOF with no data must
  // stop the daemon before it opens a socket or creates a browser, rather than
  // leaving it running unsupervised and un-recorded.
  await withTmpDir(async dir => {
    const child = forkChild(
      pathResolve(import.meta.dirname, '../run.js'),
      ['daemon', '--state-dir', dir],
      {
        env: { ...process.env, ACCELERATOR_PLAYWRIGHT_IDENTITY_FD: String(HANDOFF_FD) },
        detached: false,
        stdio: ['pipe', 'pipe', 'pipe', 'ipc', 'pipe'],
      }
    );
    child.stdio[HANDOFF_FD].end();
    const code = await new Promise(r => child.on('exit', r));
    assert.notEqual(code, 0);
    assert.equal(readServerInfo(dir), null);
  });
});

// Three of these sweep a tree for a forbidden string, and that tree now
// contains this very file. Every needle is therefore built from concatenated
// fragments, and no title, comment or assertion message below writes the
// phrase whole — otherwise the check would find itself and invert permanently.

import { readdirSync, statSync } from 'node:fs';

const EXECUTOR_SRC = pathResolve(import.meta.dirname, '..');

function sourceFilesUnder(root) {
  const found = [];
  for (const entry of readdirSync(root)) {
    if (entry === 'node_modules' || entry === '__fixtures__') continue;
    const path = pathResolve(root, entry);
    if (statSync(path).isDirectory()) found.push(...sourceFilesUnder(path));
    else if (entry.endsWith('.js')) found.push(path);
  }
  return found;
}

// The deny-list sweeps cover the executor's own implementation, while the
// watcher sweep covers the whole tree, so a reintroduction anywhere is caught.
function executorImplementation() {
  return [
    ...sourceFilesUnder(pathResolve(EXECUTOR_SRC, 'lib')),
    pathResolve(EXECUTOR_SRC, 'run.js'),
  ];
}

function filesContaining(files, needle) {
  return files
    .filter(path => readFileSync(path, 'utf8').includes(needle))
    .map(path => path.replace(EXECUTOR_SRC, ''));
}

test('the payload-rejection deny-list marker is absent from executor source', () => {
  const needle = 'evaluate-payload' + '-rejected';
  assert.deepEqual(filesContaining(executorImplementation(), needle), []);
});

test('no Playwright routing shares the page with the Fetch interceptor', () => {
  const routing = new RegExp('\\.(?:un)?' + 'route(?:FromHAR)?\\(');
  const routed = executorImplementation()
    .filter(path => routing.test(readFileSync(path, 'utf8')))
    .map(path => path.replace(EXECUTOR_SRC, ''));
  assert.deepEqual(routed, []);
});

test('no MCP-prefixed browser-tool reference survives in executor source', () => {
  const needle = 'mcp' + '__' + 'playwright' + '__';
  assert.deepEqual(filesContaining(executorImplementation(), needle), []);
});

test('no owner-PID watcher identifier survives under the playwright tree', () => {
  // A resolved incident: the watcher raced an ephemeral shell and killed live
  // daemons. See meta/notes/2026-05-19-playwright-daemon-owner-pid-ephemeral-shell.md
  const needles = ['owner' + 'Pid', '--owner' + '-pid', 'OWNER' + '_POLL_MS'];
  for (const needle of needles) {
    assert.deepEqual(filesContaining(sourceFilesUnder(EXECUTOR_SRC), needle), [], needle);
  }
});

test('PROTOCOL.md documents every command the daemon dispatches', () => {
  // Reads two named files and asserts content is present, so unlike the sweeps
  // above it carries no self-matching risk wherever it lives.
  const protocol = readFileSync(
    pathResolve(EXECUTOR_SRC, '../../PROTOCOL.md'),
    'utf8'
  );
  const commands = ['ping', 'daemon-status', 'daemon-stop', 'navigate', 'snapshot',
    'links', 'screenshot', 'evaluate', 'click', 'type', 'wait_for'];
  for (const command of commands) {
    assert.ok(protocol.includes(`### \`${command}\``), `${command} undocumented`);
  }

  // Every environment variable the daemon reads must be documented too.
  const daemonSource = readFileSync(pathResolve(EXECUTOR_SRC, 'lib/daemon.js'), 'utf8');
  const declared = new Set(daemonSource.match(/ACCELERATOR_PLAYWRIGHT_[A-Z_]+/g) || []);
  assert.ok(protocol.includes('## Environment Variables'));
  for (const variable of declared) {
    assert.ok(protocol.includes(variable), `${variable} undocumented`);
  }
});

// The set of commands the daemon answers, derived from its own source rather
// than listed here, so a new one cannot be added without this seeing it.
function dispatchedCommands(daemonSource) {
  return new Set(
    [
      ...daemonSource.matchAll(/cmd === '([a-z][a-z_-]*)'/g),
      ...daemonSource.matchAll(/case '([a-z][a-z_-]*)':/g),
    ].map(match => match[1])
  );
}

test('the launcher forwards exactly the commands the daemon dispatches', () => {
  // The launcher rejects anything absent from its allowlist, so a command the
  // daemon serves but the allowlist omits is unreachable — and nothing else
  // fails when the two drift, because they are in different languages. The
  // agents' click and type went dark this way.
  const daemonSource = readFileSync(pathResolve(EXECUTOR_SRC, 'lib/daemon.js'), 'utf8');
  const allowlistSource = readFileSync(
    pathResolve(EXECUTOR_SRC, '../../../../../cli/design/src/executor/forwardable.rs'),
    'utf8'
  );

  const declaration = allowlistSource.match(
    /FORWARDABLE_COMMANDS:\s*\[&str;\s*(\d+)\]\s*=\s*\[([^\]]*)\]/
  );
  assert.ok(declaration, 'FORWARDABLE_COMMANDS is not declared as a sized array');
  const [, declaredLength, body] = declaration;
  const forwardable = [...body.matchAll(/"([a-z][a-z_-]*)"/g)].map(match => match[1]);

  assert.equal(forwardable.length, Number(declaredLength), 'array length disagrees');
  assert.deepEqual(
    forwardable.slice().sort(),
    [...dispatchedCommands(daemonSource)].sort()
  );
});

// originOf is the daemon's side of the auth-header origin comparison: it turns
// the crawl's declared location URL into the origin string the handler compares
// each request against, using the same WHATWG parser so both sides normalise
// identically.

test('originOf returns the origin of a valid URL', () => {
  assert.equal(
    originOf('https://app.example.com/dashboard?q=1#top'),
    'https://app.example.com'
  );
});

test('originOf normalises the default port', () => {
  assert.equal(originOf('https://h:443/p'), 'https://h');
  assert.equal(originOf('http://h:80/p'), 'http://h');
});

test('originOf case-folds the host', () => {
  assert.equal(originOf('https://APP.Example.COM/'), 'https://app.example.com');
});

test('originOf returns null for an absent value without warning', () => {
  const calls = [];
  const original = console.error;
  console.error = (message) => calls.push(message);
  try {
    assert.equal(originOf(undefined), null);
    assert.equal(originOf(''), null);
  } finally {
    console.error = original;
  }
  assert.equal(calls.length, 0);
});

test('originOf returns null and warns for a malformed value', () => {
  const calls = [];
  const original = console.error;
  console.error = (message) => calls.push(message);
  try {
    assert.equal(originOf('not a url'), null);
  } finally {
    console.error = original;
  }
  assert.equal(calls.length, 1);
});

test('links is wall-clock bounded like every other browser operation', () => {
  // page.evaluate() can hang on a hostile page, so `links` belongs in the set
  // that gets a per-op budget.
  const daemonSource = readFileSync(pathResolve(EXECUTOR_SRC, 'lib/daemon.js'), 'utf8');
  const declaration = daemonSource
    .split('\n')
    .find(line => line.startsWith('const BLOCKING_OPS'));
  assert.ok(declaration, 'BLOCKING_OPS is not declared');
  assert.ok(declaration.includes("'links'"), declaration);
});

test('a browser whose request interception fails to start is closed and launched afresh', { timeout: CASE_TIMEOUT_MS }, async () => {
  await withTmpDir(async dir => {
    const log = resolve(dir, 'playwright.log');
    const child = forkDaemon(dir, {
      ACCELERATOR_PLAYWRIGHT_IDLE_MS: '5000',
      ACCELERATOR_PLAYWRIGHT_NS_ROOT: pathResolve(
        import.meta.dirname,
        '__fixtures__/playwright-whose-first-interception-fails'
      ),
      FAKE_PLAYWRIGHT_LOG: log,
    });
    try {
      const info = await waitForInfo(dir);
      const navigate = { protocol: 1, command: 'navigate', url: 'https://app.example.com/' };

      const first = await send(info.url, navigate);
      const second = await send(info.url, navigate);

      assert.equal(first.error, 'internal-error');
      assert.equal(second.ok, true);
      assert.deepEqual(readFileSync(log, 'utf8').trim().split('\n'), [
        'browser 1: Fetch.enable rejected',
        'browser 1: closed',
        'browser 2: Fetch.enable',
        'browser 2: goto https://app.example.com/',
      ]);
    } finally {
      child.kill('SIGTERM');
    }
  });
});

async function recordedLaunchOptions(extraEnv) {
  return withTmpDir(async dir => {
    const log = resolve(dir, 'playwright.log');
    const child = forkDaemon(dir, {
      ACCELERATOR_PLAYWRIGHT_IDLE_MS: '5000',
      ACCELERATOR_PLAYWRIGHT_NS_ROOT: pathResolve(
        import.meta.dirname,
        '__fixtures__/playwright-that-records-its-launch'
      ),
      FAKE_PLAYWRIGHT_LOG: log,
      ...extraEnv,
    });
    try {
      const info = await waitForInfo(dir);
      await send(info.url, { protocol: 1, command: 'navigate', url: 'https://app.example.com/' });
      return readFileSync(log, 'utf8')
        .trim()
        .split('\n')
        .map(line => JSON.parse(line))
        .find(({ event }) => event === 'launch').options;
    } finally {
      child.kill('SIGTERM');
    }
  });
}

const SLOW_LOAD_MS = 1000;

function assertBetween(actual, low, high, what) {
  assert.ok(
    actual >= low && actual <= high,
    `${what} was ${actual}, expected between ${low} and ${high}`
  );
}

test("Playwright's launch timeout is the acquisition budget left at the launch, plus one second", { timeout: 2 * CASE_TIMEOUT_MS + SLOW_LOAD_MS }, async () => {
  const margin = 1000;
  const budget = SLOW_LOAD_MS + CONTENTION_ALLOWANCE_MS;

  assertBetween(
    (await recordedLaunchOptions({})).timeout,
    180000 + margin - CONTENTION_ALLOWANCE_MS,
    180000 + margin,
    'the default launch timeout'
  );
  assertBetween(
    (await recordedLaunchOptions({
      ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS: String(budget),
      FAKE_PLAYWRIGHT_IMPORT_MS: String(SLOW_LOAD_MS),
    })).timeout,
    margin,
    budget - SLOW_LOAD_MS + margin,
    'the launch timeout after a slow load'
  );
});

test('the browser keeps cross-site frames on the intercepted page and blocks service workers', { timeout: CASE_TIMEOUT_MS }, async () => {
  await withTmpDir(async dir => {
    const log = resolve(dir, 'playwright.log');
    const child = forkDaemon(dir, {
      ACCELERATOR_PLAYWRIGHT_IDLE_MS: '5000',
      ACCELERATOR_PLAYWRIGHT_NS_ROOT: pathResolve(
        import.meta.dirname,
        '__fixtures__/playwright-that-records-its-launch'
      ),
      FAKE_PLAYWRIGHT_LOG: log,
    });
    try {
      const info = await waitForInfo(dir);
      await send(info.url, { protocol: 1, command: 'navigate', url: 'https://app.example.com/' });

      const recorded = Object.fromEntries(
        readFileSync(log, 'utf8')
          .trim()
          .split('\n')
          .map(line => JSON.parse(line))
          .map(({ event, options }) => [event, options])
      );
      assert.ok(
        recorded.launch.args?.includes('--disable-site-isolation-trials'),
        JSON.stringify(recorded.launch)
      );
      assert.equal(recorded.newContext?.serviceWorkers, 'block');
    } finally {
      child.kill('SIGTERM');
    }
  });
});

function compiledModulesCachedIn(cacheDir) {
  if (!existsSync(cacheDir)) return [];
  return readdirSync(cacheDir, { recursive: true }).filter(entry =>
    statSync(pathResolve(cacheDir, entry)).isFile()
  );
}

test('a daemon with a compile cache writes it once its browser is up, without waiting to exit', { timeout: CASE_TIMEOUT_MS }, async () => {
  await withTmpDir(async dir => {
    const cacheDir = resolve(dir, 'compile-cache');
    const child = forkDaemon(dir, {
      ACCELERATOR_PLAYWRIGHT_IDLE_MS: '5000',
      ACCELERATOR_PLAYWRIGHT_NS_ROOT: pathResolve(
        import.meta.dirname,
        '__fixtures__/playwright-that-evaluates-in-node'
      ),
      NODE_COMPILE_CACHE: cacheDir,
    });
    try {
      const info = await waitForInfo(dir);
      const answer = await send(info.url, { protocol: 1, command: 'navigate', url: 'about:blank' });

      assert.equal(answer.ok, true, JSON.stringify(answer));
      assert.equal(child.exitCode, null, 'the daemon exited before the cache was read');
      assert.notDeepEqual(compiledModulesCachedIn(cacheDir), []);
    } finally {
      child.kill('SIGKILL');
    }
  });
});

function budgetReading(raw) {
  const warnings = [];
  const budgetMs = budgetFrom(raw, {
    defaultMs: 180000,
    ceilingMs: 1800000,
    name: 'ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS',
    warn: message => warnings.push(message),
  });
  return { budgetMs, warnings };
}

test('an unset or empty budget is the default, without a warning', () => {
  assert.deepEqual(budgetReading(undefined), { budgetMs: 180000, warnings: [] });
  assert.deepEqual(budgetReading(''), { budgetMs: 180000, warnings: [] });
});

test('a positive whole budget is used as given', () => {
  assert.deepEqual(budgetReading('2500'), { budgetMs: 2500, warnings: [] });
});

test('a budget at its ceiling is used as given, without a warning', () => {
  assert.deepEqual(budgetReading('1800000'), { budgetMs: 1800000, warnings: [] });
});

test('a budget over its ceiling is clamped to it, with a warning', () => {
  assert.deepEqual(budgetReading('1800001'), {
    budgetMs: 1800000,
    warnings: [
      'inventory-design: ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS=1800001 exceeds ceiling; clamped to 1800000ms',
    ],
  });
});

test('a budget that is not a positive whole number falls back to the default, with a warning', () => {
  for (const raw of ['0', '-5', 'abc', '100abc', '1.5']) {
    assert.deepEqual(budgetReading(raw), {
      budgetMs: 180000,
      warnings: [
        `inventory-design: ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS=${raw} is not a positive integer; using 180000ms`,
      ],
    }, `for ${JSON.stringify(raw)}`);
  }
});

const DEFAULT_GRACES = { forcedExitGraceMs: 3000, wallClockGraceMs: 2000 };

function gracesReading(env) {
  const warnings = [];
  const graces = daemonGracesFrom(env, message => warnings.push(message));
  return { graces, warnings };
}

test("a daemon's graces are three seconds to exit and two past its wall clock unless shortened", () => {
  assert.deepEqual(gracesReading({}), { graces: DEFAULT_GRACES, warnings: [] });
});

test("a daemon's graces can be shortened", () => {
  assert.deepEqual(
    gracesReading({
      ACCELERATOR_PLAYWRIGHT_FORCED_EXIT_GRACE_MS: '300',
      ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS: '200',
    }),
    { graces: { forcedExitGraceMs: 300, wallClockGraceMs: 200 }, warnings: [] }
  );
});

test("a daemon's graces cannot be lengthened past their defaults", () => {
  assert.deepEqual(
    gracesReading({
      ACCELERATOR_PLAYWRIGHT_FORCED_EXIT_GRACE_MS: '3001',
      ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS: '2001',
    }),
    {
      graces: DEFAULT_GRACES,
      warnings: [
        'inventory-design: ACCELERATOR_PLAYWRIGHT_FORCED_EXIT_GRACE_MS=3001 exceeds ceiling; clamped to 3000ms',
        'inventory-design: ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS=2001 exceeds ceiling; clamped to 2000ms',
      ],
    }
  );
});

test("a daemon's grace that is not a positive whole number falls back to its default, with a warning", () => {
  for (const [name, defaultMs] of [
    ['ACCELERATOR_PLAYWRIGHT_FORCED_EXIT_GRACE_MS', 3000],
    ['ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS', 2000],
  ]) {
    for (const raw of ['0', '-5', 'abc', '1.5']) {
      assert.deepEqual(
        gracesReading({ [name]: raw }),
        {
          graces: DEFAULT_GRACES,
          warnings: [
            `inventory-design: ${name}=${raw} is not a positive integer; using ${defaultMs}ms`,
          ],
        },
        `${name}=${JSON.stringify(raw)}`
      );
    }
  }
});
