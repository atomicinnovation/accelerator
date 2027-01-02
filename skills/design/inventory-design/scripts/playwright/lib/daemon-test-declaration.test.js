import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';

import { COLD_START_BOUND_MS, daemonTestsAgainst } from '../daemon-test-declaration.js';
import { DaemonDeadlinePassed } from '../supervised-daemon.js';
import { isAlive, killSurvivors } from './__fixtures__/daemon-processes.js';
import { AGAINST_THE_FAKE_BROWSER } from './__fixtures__/daemon-test-declaration/against-the-fake-browser.js';
import {
  CONTENTION_ALLOWANCE_MS,
  DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS,
  eventually,
  TIMER_GRANULARITY_MS,
} from './__fixtures__/test-timing.js';

const DECLARED_SUITES = resolve(import.meta.dirname, '__fixtures__/daemon-test-declaration');
const SUITE_CASE_TIMEOUT_MS = 30000;
const SLOW_COLD_STARTS_CASE_TIMEOUT_MS = 90000;

function runDeclaredSuite(suite, { pidLog, endsWithinMs }) {
  const env = { ...process.env, DECLARATION_PID_LOG: pidLog };
  delete env.NODE_TEST_CONTEXT;
  return new Promise((settle, fail) => {
    execFile(
      process.execPath,
      ['--test', '--test-reporter=tap', resolve(DECLARED_SUITES, suite)],
      { env, timeout: endsWithinMs },
      (error, stdout) => {
        if (error?.killed) fail(new Error(`${suite} was still running after ${endsWithinMs}ms:\n${stdout}`));
        else settle(stdout);
      }
    );
  });
}

function pidsIn(pidLog) {
  return existsSync(pidLog) ? readFileSync(pidLog, 'utf8').trim().split('\n').map(Number) : [];
}

async function withDeclaredSuite(suite, { caseTimeoutMs }, examine) {
  const scratch = mkdtempSync(resolve(tmpdir(), 'daemon-test-declaration-'));
  const pidLog = resolve(scratch, 'pids');
  try {
    const tap = await runDeclaredSuite(suite, {
      pidLog,
      endsWithinMs: caseTimeoutMs - CONTENTION_ALLOWANCE_MS,
    });
    examine({ tap, pids: pidsIn(pidLog) });
  } finally {
    killSurvivors(pidsIn(pidLog));
    rmSync(scratch, { recursive: true, force: true });
  }
}

function reportOf(tap, name) {
  const start = tap.indexOf(`# Subtest: ${name}\n`);
  assert.notEqual(start, -1, tap);
  const next = tap.slice(start + 1).search(/^(# Subtest: |1\.\.)/m);
  const report = tap.slice(start, start + 1 + next);
  return {
    report,
    verdict: report.split('\n')[1],
    durationMs: Number(/duration_ms: ([\d.]+)/.exec(report)[1]),
  };
}

describe('a declared daemon test', { concurrency: true }, () => {
  test('runs under node --test, failing before its timeout named by phase, reporting cold starts and leaving no daemon', { timeout: SUITE_CASE_TIMEOUT_MS }, () =>
    withDeclaredSuite('suite.js', { caseTimeoutMs: SUITE_CASE_TIMEOUT_MS }, ({ tap, pids }) => {
      const hung = reportOf(tap, 'a command that never settles');
      assert.match(hung.verdict, /^not ok/, tap);
      assert.match(hung.report, /waiting on command/, tap);
      assert.doesNotMatch(hung.report, /timed out after/, tap);
      assert.ok(hung.durationMs >= DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS - TIMER_GRANULARITY_MS, tap);

      const cold = reportOf(tap, 'a cold command');
      assert.match(cold.verdict, /^ok/, tap);
      assert.match(cold.report, /^# cold start \d+ms \(playwright-core load \d+ms, launch \d+ms, page setup \d+ms\)$/m, tap);
      assert.doesNotMatch(cold.report, /pw:browser|browser processes/, tap);

      const wedged = reportOf(tap, 'a daemon whose browser never finishes closing');
      assert.match(wedged.verdict, /^ok/, tap);

      assert.equal(pids.length, 3, tap);
      assert.deepEqual(pids.filter(isAlive), []);
    }));

  test('passes despite a cold start slower than its deadline, and fails at the bound when one never finishes', { timeout: SLOW_COLD_STARTS_CASE_TIMEOUT_MS }, () =>
    withDeclaredSuite('slow-cold-starts.js', { caseTimeoutMs: SLOW_COLD_STARTS_CASE_TIMEOUT_MS }, ({ tap, pids }) => {
      const slow = reportOf(tap, 'a cold start slower than its deadline');
      assert.match(slow.verdict, /^ok/, tap);
      const launchMs = Number(/^# cold start .*, launch (\d+)ms,/m.exec(slow.report)?.[1]);
      assert.ok(launchMs >= DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + 1000 - TIMER_GRANULARITY_MS, tap);

      const endless = reportOf(tap, 'a cold start that never finishes');
      assert.match(endless.verdict, /^not ok/, tap);
      assert.match(endless.report, /waiting on cold-start/, tap);
      assert.match(endless.report, /server-stopped\.json: none/, tap);
      assert.doesNotMatch(endless.report, /timed out after/, tap);
      assert.ok(endless.durationMs >= 3000 - TIMER_GRANULARITY_MS, tap);
      assert.ok(endless.durationMs < 9000 - TIMER_GRANULARITY_MS, tap);

      const diagnosedLate = reportOf(tap, 'a cold start diagnosed past the timeout');
      assert.match(diagnosedLate.report, /waiting on cold-start/, tap);
      assert.doesNotMatch(diagnosedLate.report, /timed out after/, tap);
      assert.ok(diagnosedLate.durationMs > 10000, tap);

      assert.equal(pids.length, 3, tap);
      assert.deepEqual(pids.filter(isAlive), []);
    }));

  test("stops its daemon when the test's signal aborts", { timeout: 30000 }, async () => {
    const scratch = mkdtempSync(resolve(tmpdir(), 'daemon-test-declaration-'));
    const log = resolve(scratch, 'playwright.log');
    const pids = [];
    const aborting = new AbortController();
    let registered;
    const daemonTest = daemonTestsAgainst(AGAINST_THE_FAKE_BROWSER, {
      test: (name, options, callback) => {
        registered = { name, options, callback };
      },
    });
    try {
      daemonTest('aborted mid-command', { timeout: 20000 }, async daemons => {
        const daemon = await daemons.startDaemon({ FAKE_PLAYWRIGHT_LOG: log });
        pids.push(daemon.pid);
        await daemon.send({ protocol: 1, command: 'evaluate', expression: '0' });
        const waiting = daemon.send({ protocol: 1, command: 'evaluate', expression: 'new Promise(() => {})' });
        await eventually(
          () => existsSync(log) && readFileSync(log, 'utf8').split('\n').filter(line => line === 'evaluate').length >= 2,
          CONTENTION_ALLOWANCE_MS,
          'the command did not start'
        );
        aborting.abort();
        await waiting;
      });

      assert.equal(registered.name, 'aborted mid-command');
      assert.equal(registered.options.timeout, 20000 + COLD_START_BOUND_MS);
      const failure = await registered
        .callback({ signal: aborting.signal, diagnostic: () => {} })
        .then(() => assert.fail('the aborted test passed'), error => error);

      assert.ok(!(failure instanceof DaemonDeadlinePassed), failure.stack);
      await eventually(() => !isAlive(pids[0]), CONTENTION_ALLOWANCE_MS, 'the daemon was still running');
    } finally {
      killSurvivors(pids);
      rmSync(scratch, { recursive: true, force: true });
    }
  });

  test('is given time for its cold starts, up to their bound, on top of its own timeout', () => {
    let registered;
    const daemonTest = daemonTestsAgainst(
      { ...AGAINST_THE_FAKE_BROWSER, coldStartBoundMs: 3000 },
      { test: (_name, options) => { registered = options; } }
    );

    daemonTest('bounded', { timeout: 20000 }, async () => {});

    assert.equal(registered.timeout, 23000);
  });

  test('refuses, naming the test, to be declared without a timeout that leaves room to diagnose', () => {
    const daemonTest = daemonTestsAgainst(AGAINST_THE_FAKE_BROWSER, { test: () => {} });

    assert.throws(() => daemonTest('with no timeout', {}, async () => {}), /with no timeout/);
    assert.throws(() => daemonTest('with too short a timeout', { timeout: 1000 }, async () => {}), /with too short a timeout/);
  });
});
