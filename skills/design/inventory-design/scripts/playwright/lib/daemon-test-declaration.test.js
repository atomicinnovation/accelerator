import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';

import { daemonTestsAgainst } from '../daemon-test-declaration.js';
import { DaemonDeadlinePassed } from '../supervised-daemon.js';
import {
  BROWSER_THAT_EVALUATES_IN_NODE,
  CONTENTION_ALLOWANCE_MS,
  DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS,
  eventually,
  TIMER_GRANULARITY_MS,
} from './__fixtures__/test-timing.js';
import { isAlive, killSurvivors } from './__fixtures__/daemon-processes.js';

const DECLARED_SUITE = resolve(import.meta.dirname, '__fixtures__/daemon-test-declaration/suite.js');

const AGAINST_THE_FAKE_BROWSER = {
  token: 'declarationtokendeclarationtoke0',
  tmpPrefix: 'daemon-test-declaration-',
  resolveRuntime: () => ({ ACCELERATOR_PLAYWRIGHT_NS_ROOT: BROWSER_THAT_EVALUATES_IN_NODE }),
  baseEnv: () => ({ ACCELERATOR_PLAYWRIGHT_IDLE_MS: '20000' }),
};

function runDeclaredSuite(pidLog) {
  const env = { ...process.env, DECLARATION_PID_LOG: pidLog };
  delete env.NODE_TEST_CONTEXT;
  return new Promise(settle => {
    execFile(
      process.execPath,
      ['--test', '--test-reporter=tap', DECLARED_SUITE],
      { env },
      (_error, stdout) => settle(stdout)
    );
  });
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
  test('runs under node --test, failing before its timeout named by phase, reporting cold starts and leaving no daemon', { timeout: 30000 }, async () => {
    const scratch = mkdtempSync(resolve(tmpdir(), 'daemon-test-declaration-'));
    const pidLog = resolve(scratch, 'pids');
    let pids = [];
    try {
      const tap = await runDeclaredSuite(pidLog);
      pids = existsSync(pidLog) ? readFileSync(pidLog, 'utf8').trim().split('\n').map(Number) : [];

      const hung = reportOf(tap, 'a command that never settles');
      assert.match(hung.verdict, /^not ok/, tap);
      assert.match(hung.report, /waiting on command/, tap);
      assert.doesNotMatch(hung.report, /timed out after/, tap);
      assert.ok(hung.durationMs >= DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS - TIMER_GRANULARITY_MS, tap);

      const cold = reportOf(tap, 'a cold command');
      assert.match(cold.verdict, /^ok/, tap);
      assert.match(cold.report, /^# cold start \d+ms \(playwright-core load \d+ms, launch \d+ms, page setup \d+ms\)$/m, tap);

      const wedged = reportOf(tap, 'a daemon whose browser never finishes closing');
      assert.match(wedged.verdict, /^ok/, tap);

      assert.equal(pids.length, 3, tap);
      assert.deepEqual(pids.filter(isAlive), []);
    } finally {
      killSurvivors(pids);
      rmSync(scratch, { recursive: true, force: true });
    }
  });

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
      assert.equal(registered.options.timeout, 20000);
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
