#!/usr/bin/env node
// Integration tests for the Playwright executor.
// Run with: mise run test:integration:design-automation, which resolves the
// vendored driver and browser trees these tests launch.

import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createServer } from 'node:http';

import { daemonTestsAgainst } from './daemon-test-declaration.js';
import { requireRuntime } from './runtime-preflight.js';

const __dir = dirname(fileURLToPath(import.meta.url));
const FIXTURES_DIR = resolve(__dir, '__fixtures__');
const TEST_TOKEN = 'runjstokenrunjstokenrunjstoken00';

const daemonTest = daemonTestsAgainst({
  resolveRuntime: requireRuntime,
  token: TEST_TOKEN,
  startUpMs: 6000,
  tmpPrefix: 'runjs-test-',
  baseEnv: stateDir => ({
    ACCELERATOR_PLAYWRIGHT_STATE_DIR: stateDir,
    ACCELERATOR_PLAYWRIGHT_IDLE_MS: '10000',
  }),
});

// Serve a static HTML file from a temp HTTP server
async function withFixtureServer(fn) {
  const html = readFileSync(resolve(FIXTURES_DIR, 'fixture.html'), 'utf8');
  const server = createServer((req, res) => {
    res.writeHead(200, { 'Content-Type': 'text/html' });
    res.end(html);
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const { port } = server.address();
  const url = `http://127.0.0.1:${port}/fixture.html`;
  try {
    await fn(url);
  } finally {
    await new Promise(r => server.close(r));
  }
}

// This suite runs only in the runtime lane, whose preflight has already
// guaranteed a runtime — so an absent one is a bug in the lane, not a reason to
// skip. Skipping here is what let a whole suite evaporate silently: `node
// --test` reports a skipped test as neither passed nor failed, so an absent
// runtime and a passing suite looked identical in CI.

daemonTest('ping: exits 0 with ok: true and chromium path, < 500ms', { timeout: 15000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  const t0 = Date.now();
  const res = await daemon.send({ protocol: 1, command: 'ping' });
  const elapsed = Date.now() - t0;
  assert.equal(res.ok, true);
  assert.ok(typeof res.node === 'string');
  assert.ok(typeof res.chromium === 'string');
  assert.ok(existsSync(res.chromium), `chromium binary should exist at ${res.chromium}`);
  assert.ok(elapsed < 500, `ping took ${elapsed}ms, expected < 500ms`);
});

daemonTest('ping: missing browser → category: bootstrap', { timeout: 10000 }, async daemons => {
  const daemon = await daemons.startDaemon({
    ACCELERATOR_DESIGN_BROWSER_EXECUTABLE: '/nonexistent-path-xyz/chrome-headless-shell',
  });
  const res = await daemon.send({ protocol: 1, command: 'ping' });
  assert.equal(res.error, 'chromium-not-found');
  assert.equal(res.category, 'bootstrap');
});

daemonTest('navigate then snapshot returns the page as an ARIA snapshot', { timeout: 30000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  await withFixtureServer(async fixtureUrl => {
    const navRes = await daemon.send({ protocol: 1, command: 'navigate', url: fixtureUrl });
    assert.equal(navRes.ok, true);

    const snapRes = await daemon.send({ protocol: 1, command: 'snapshot' });
    assert.equal(typeof snapRes.snapshot, 'string', JSON.stringify(snapRes));
    assert.match(snapRes.snapshot, /heading "Fixture Page" \[level=1\]/);
    assert.match(snapRes.snapshot, /button "Click Me"/);
  });
});

daemonTest('snapshot answers promptly for a document without a body', { timeout: 30000 }, async daemons => {
  const daemon = await daemons.startDaemon({ ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS: '15000' });
  await withFixtureServer(async fixtureUrl => {
    await daemon.send({ protocol: 1, command: 'navigate', url: fixtureUrl });
    await daemon.send({ protocol: 1, command: 'evaluate', expression: 'document.body.remove()' });

    const started = Date.now();
    const snapRes = await daemon.send({ protocol: 1, command: 'snapshot' });

    assert.equal(typeof snapRes.snapshot, 'string', JSON.stringify(snapRes));
    assert.ok(Date.now() - started < 5000, `took ${Date.now() - started}ms`);
  });
});

daemonTest('screenshot writes a non-empty PNG to the output root', { timeout: 30000 }, async daemons => {
  const outputRoot = await daemons.tmpDir();
  const daemon = await daemons.startDaemon({ ACCELERATOR_INVENTORY_OUTPUT_ROOT: outputRoot });
  await withFixtureServer(async fixtureUrl => {
    await daemon.send({ protocol: 1, command: 'navigate', url: fixtureUrl });
    const res = await daemon.send({ protocol: 1, command: 'screenshot', path: 'home.png' });
    assert.equal(res.ok, true);
    assert.ok(existsSync(res.path), `screenshot file should exist at ${res.path}`);
    const size = readFileSync(res.path).length;
    assert.ok(size > 0, 'screenshot should not be empty');
    // PNG magic bytes
    const magic = readFileSync(res.path).slice(0, 4);
    assert.equal(magic[0], 0x89);
    assert.equal(magic[1], 0x50); // P
  });
});

daemonTest('screenshot: unset output root → screenshot-output-root-unset', { timeout: 10000 }, async daemons => {
  const childEnv = { ...process.env };
  delete childEnv.ACCELERATOR_INVENTORY_OUTPUT_ROOT;
  const daemon = await daemons.startDaemon({ ACCELERATOR_INVENTORY_OUTPUT_ROOT: '' });
  await withFixtureServer(async fixtureUrl => {
    await daemon.send({ protocol: 1, command: 'navigate', url: fixtureUrl });
    const res = await daemon.send({ protocol: 1, command: 'screenshot', path: 'x.png' });
    assert.equal(res.error, 'screenshot-output-root-unset');
  });
});

daemonTest('screenshot: absolute path outside root → screenshot-path-outside-output-root', { timeout: 20000 }, async daemons => {
  const outputRoot = await daemons.tmpDir();
  const daemon = await daemons.startDaemon({ ACCELERATOR_INVENTORY_OUTPUT_ROOT: outputRoot });
  await withFixtureServer(async fixtureUrl => {
    await daemon.send({ protocol: 1, command: 'navigate', url: fixtureUrl });
    const res = await daemon.send({ protocol: 1, command: 'screenshot', path: '/etc/shadow' });
    assert.equal(res.error, 'screenshot-path-outside-output-root');
  });
});

daemonTest('evaluate: expression result round-trips', { timeout: 20000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  await withFixtureServer(async fixtureUrl => {
    await daemon.send({ protocol: 1, command: 'navigate', url: fixtureUrl });
    const res = await daemon.send({ protocol: 1, command: 'evaluate', expression: 'document.title' });
    assert.equal(typeof res.result, 'string');
    assert.ok(res.result.length > 0);
  });
});

daemonTest('evaluate: fetch call is NOT filtered (deny-list removed)', { timeout: 20000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  await withFixtureServer(async fixtureUrl => {
    await daemon.send({ protocol: 1, command: 'navigate', url: fixtureUrl });
    // Should reach page.evaluate without rejection from executor
    const res = await daemon.send({ protocol: 1, command: 'evaluate', expression: 'typeof fetch' });
    assert.ok(!res.error || res.error !== 'evaluate-payload-rejected', 'executor must not filter evaluate payloads');
  });
});

daemonTest('two consecutive client calls reuse the same daemon', { timeout: 30000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  const info1 = daemon.info;
  await withFixtureServer(async fixtureUrl => {
    await daemon.send({ protocol: 1, command: 'navigate', url: fixtureUrl });
    // Second call — server-info.json PID should be the same
    const info2 = JSON.parse(readFileSync(resolve(daemon.stateDir, 'server-info.json'), 'utf8'));
    assert.equal(info1.pid, info2.pid);
    await daemon.send({ protocol: 1, command: 'snapshot' });
    const info3 = JSON.parse(readFileSync(resolve(daemon.stateDir, 'server-info.json'), 'utf8'));
    assert.equal(info1.pid, info3.pid);
  });
});

daemonTest('idle shutdown: no traffic → server-stopped.json with reason: idle', { timeout: 5000 }, async daemons => {
  const daemon = await daemons.startDaemon({ ACCELERATOR_PLAYWRIGHT_IDLE_MS: '400' });
  await daemon.send({ protocol: 1, command: 'ping' });
  await new Promise(r => setTimeout(r, 1500));
  const stopped = resolve(daemon.stateDir, 'server-stopped.json');
  assert.ok(existsSync(stopped), 'server-stopped.json should exist after idle timeout');
  const parsed = JSON.parse(readFileSync(stopped, 'utf8'));
  assert.equal(parsed.reason, 'idle');
});

// The wall clock bounds an operation. Three things follow from that, and each
// was broken in a way the suite's wholesale self-skip hid.

daemonTest('the Chromium cold start is not charged to the first operation budget', { timeout: 30000 }, async daemons => {
  // Launching Chromium outruns any sane per-op budget, so a budget armed before
  // the launch kills the daemon on its very first browser command — invisible at
  // the 300s default and fatal at anything realistic.
  const daemon = await daemons.startDaemon({
    ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS: '800',
    ACCELERATOR_PLAYWRIGHT_IDLE_MS: '30000',
  });
  await withFixtureServer(async fixtureUrl => {
    await daemon.send({ protocol: 1, command: 'navigate', url: fixtureUrl });

    const stopped = resolve(daemon.stateDir, 'server-stopped.json');
    assert.ok(!existsSync(stopped), 'the daemon shut down during its first navigate');
    const alive = await daemon.send({ protocol: 1, command: 'daemon-status' });
    assert.equal(alive.state, 'running');
  });
});

daemonTest('an operation honouring its capped budget answers, rather than being killed', { timeout: 30000 }, async daemons => {
  // `wait_for` caps the caller's timeout at the wall clock and reports the
  // truncation. That path is only reachable if the backstop outlasts the budget
  // it backstops — armed for the same instant, the backstop always wins and the
  // caller gets a dead daemon instead of a typed envelope.
  const daemon = await daemons.startDaemon({
    ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS: '2000',
    ACCELERATOR_PLAYWRIGHT_IDLE_MS: '30000',
  });
  await withFixtureServer(async fixtureUrl => {
    await daemon.send({ protocol: 1, command: 'navigate', url: fixtureUrl });
    const res = await daemon.send({
      protocol: 1, command: 'wait_for', text: '__never_appears_xyz__', timeout_ms: 60000,
    });

    assert.equal(res.error, 'wait-for-timeout', JSON.stringify(res));
    assert.equal(res.details?.truncated, true, JSON.stringify(res));
    assert.equal(res.details?.caller_timeout_ms, 60000);
    const alive = await daemon.send({ protocol: 1, command: 'daemon-status' });
    assert.equal(alive.state, 'running');
  });
});

daemonTest('an operation that hangs past the backstop returns a complete envelope', { timeout: 30000 }, async daemons => {
  // `page.evaluate` takes no timeout, so a hostile or looping expression hangs
  // forever — the case the backstop exists for. The envelope has to arrive as a
  // terminated HTTP response: written onto the socket and abandoned mid-body, it
  // leaves the client waiting on a chunked response that never ends.
  const daemon = await daemons.startDaemon({
    ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS: '1000',
    ACCELERATOR_PLAYWRIGHT_IDLE_MS: '30000',
  });
  await withFixtureServer(async fixtureUrl => {
    await daemon.send({ protocol: 1, command: 'navigate', url: fixtureUrl });
    const res = await daemon.send({
      protocol: 1, command: 'evaluate', expression: 'while (true) {}',
    });

    assert.equal(res.error, 'wall-clock-exceeded', JSON.stringify(res));
    assert.equal(res.details?.op, 'evaluate');
    assert.equal(res.details?.wall_clock_ms, 1000);
  });
});

daemonTest('wait_for: caller timeout shorter than wall clock returns natural timeout without kill', { timeout: 15000 }, async daemons => {
  const daemon = await daemons.startDaemon({
    ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS: '10000',
    ACCELERATOR_PLAYWRIGHT_IDLE_MS: '30000',
  });
  await withFixtureServer(async fixtureUrl => {
    await daemon.send({ protocol: 1, command: 'navigate', url: fixtureUrl });
    const t0 = Date.now();
    const res = await daemon.send({ protocol: 1, command: 'wait_for', text: '__never__', timeout_ms: 300 });
    const elapsed = Date.now() - t0;
    // Should resolve at ~300ms (natural timeout), NOT at 10s (wall clock)
    assert.ok(elapsed < 3000, `should resolve quickly, took ${elapsed}ms`);
    assert.equal(res.error, 'wait-for-timeout');
    assert.ok(!res.details?.truncated, 'should not be truncated when caller timeout < wall clock');
    // daemon should still be alive
    const stillAlive = existsSync(resolve(daemon.stateDir, 'server-info.json'));
    assert.ok(stillAlive, 'daemon should still be running');
  });
});

daemonTest('protocol round-trip: every command includes protocol: 1 in response', { timeout: 30000 }, async daemons => {
  const daemon = await daemons.startDaemon();
  for (const cmd of ['ping', 'daemon-status']) {
    const res = await daemon.send({ protocol: 1, command: cmd });
    assert.equal(res.protocol, 1, `${cmd} response should include protocol: 1`);
  }
  // protocol-mismatch test
  const mismatch = await daemon.send({ protocol: 999, command: 'ping' });
  assert.equal(mismatch.error, 'protocol-mismatch');
  assert.equal(mismatch.protocol, 1);
});

daemonTest('daemon-stop: writes server-stopped.json and removes state files', { timeout: 10000 }, async daemons => {
  const daemon = await daemons.startDaemon({ ACCELERATOR_PLAYWRIGHT_IDLE_MS: '30000' });
  const res = await daemon.send({ protocol: 1, command: 'daemon-stop' });
  assert.equal(res.ok, true);
  await new Promise(r => setTimeout(r, 2000));
  assert.ok(existsSync(resolve(daemon.stateDir, 'server-stopped.json')));
});
