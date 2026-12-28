import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';

import { warmUpBrowser, warmUpReport } from '../browser-warm-up.js';
import { PHASES } from '../request-phase-diagnosis.js';
import { DaemonDeadlinePassed, DaemonSupervisionFailure, superviseDaemons } from '../supervised-daemon.js';
import {
  BROWSER_THAT_EVALUATES_IN_NODE,
  CONTENTION_ALLOWANCE_MS,
  eventually,
  TIMER_GRANULARITY_MS,
} from './__fixtures__/test-timing.js';
import { daemonsThatLoadedTheFake, isAlive, killSurvivors } from './__fixtures__/daemon-processes.js';

const PER_PROCESS_LOAD_MS = 1000;
const DAEMON_START_UP_MS = 1000;
const FOLLOWING_TEST_DEADLINE_MS = PER_PROCESS_LOAD_MS + DAEMON_START_UP_MS + CONTENTION_ALLOWANCE_MS;
const SLOW_FIRST_LAUNCH_MS = FOLLOWING_TEST_DEADLINE_MS + CONTENTION_ALLOWANCE_MS;
const WARM_UP_DEADLINE_MS = PER_PROCESS_LOAD_MS + SLOW_FIRST_LAUNCH_MS + CONTENTION_ALLOWANCE_MS;
const CASE_TIMEOUT_MS = WARM_UP_DEADLINE_MS + FOLLOWING_TEST_DEADLINE_MS + 2 * CONTENTION_ALLOWANCE_MS;
const ENTRY_POINT_FIRST_LAUNCH_MS = 2000;
const WARM_UP_ENTRY_POINT = resolve(import.meta.dirname, '../run-browser-warm-up.js');
const TEST_TOKEN = 'warmuptestwarmuptestwarmuptest00';
const BLANK_PAGE = { protocol: 1, command: 'navigate', url: 'about:blank' };
const REPORTED_COLD_START =
  /^design-automation: Chromium warm-up: cold start (\d+)ms \(playwright-core load (\d+)ms, launch (\d+)ms, page setup (\d+)ms\)$/m;

function againstTheFakeBrowser(env) {
  return () => ({ ACCELERATOR_PLAYWRIGHT_NS_ROOT: BROWSER_THAT_EVALUATES_IN_NODE, ...env });
}

async function onARunnerWhoseFirstLaunchIsSlow(exercise) {
  const markerDir = mkdtempSync(resolve(tmpdir(), 'browser-warm-up-'));
  try {
    return await exercise(
      againstTheFakeBrowser({
        FAKE_PLAYWRIGHT_MARKER_DIR: markerDir,
        FAKE_PLAYWRIGHT_FIRST_LAUNCH_MS: String(SLOW_FIRST_LAUNCH_MS),
        FAKE_PLAYWRIGHT_IMPORT_MS: String(PER_PROCESS_LOAD_MS),
      })
    );
  } finally {
    rmSync(markerDir, { recursive: true, force: true });
  }
}

async function followingTest(resolveRuntime) {
  let coldStart = null;
  const answer = await superviseDaemons(
    {
      deadlineMs: FOLLOWING_TEST_DEADLINE_MS,
      token: TEST_TOKEN,
      tmpPrefix: 'browser-warm-up-',
      resolveRuntime,
      onColdStart: paid => {
        coldStart = paid;
      },
    },
    async daemons => {
      const daemon = await daemons.startDaemon();
      return daemon.send({ protocol: 1, command: 'evaluate', expression: '1 + 1' });
    }
  );
  return { answer, coldStart };
}

function atLeast(actualMs, expectedMs) {
  return actualMs >= expectedMs - TIMER_GRANULARITY_MS;
}

describe('a runner whose first Chromium launch is slow', { concurrency: true }, () => {
  test('without a warm-up, the slow first launch fails the following test in its cold start', { timeout: CASE_TIMEOUT_MS }, async () => {
    await onARunnerWhoseFirstLaunchIsSlow(async resolveRuntime => {
      await assert.rejects(followingTest(resolveRuntime), failure => {
        assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
        assert.equal(failure.phase, PHASES.COLD_START);
        return true;
      });
    });
  });

  test('a warm-up pays the slow first launch itself and reports it, so the following test is answered in time', { timeout: CASE_TIMEOUT_MS }, async () => {
    await onARunnerWhoseFirstLaunchIsSlow(async resolveRuntime => {
      const warmUp = await warmUpBrowser({ resolveRuntime, deadlineMs: WARM_UP_DEADLINE_MS });
      const following = await followingTest(resolveRuntime);

      assert.equal(following.answer.result, 2, JSON.stringify(following.answer));
      assert.ok(atLeast(warmUp.launchMs, SLOW_FIRST_LAUNCH_MS), `the warm-up reported ${JSON.stringify(warmUp)}`);
      assert.ok(
        following.coldStart.launchMs < SLOW_FIRST_LAUNCH_MS - CONTENTION_ALLOWANCE_MS,
        `the following test reported ${JSON.stringify(following.coldStart)}`
      );
    });
  });

  test('a warm-up does not spare the following test its own daemon\'s load of playwright-core', { timeout: CASE_TIMEOUT_MS }, async () => {
    await onARunnerWhoseFirstLaunchIsSlow(async resolveRuntime => {
      const warmUp = await warmUpBrowser({ resolveRuntime, deadlineMs: WARM_UP_DEADLINE_MS });
      const following = await followingTest(resolveRuntime);

      assert.ok(atLeast(warmUp.loadMs, PER_PROCESS_LOAD_MS), `the warm-up reported ${JSON.stringify(warmUp)}`);
      assert.ok(
        atLeast(following.coldStart.loadMs, PER_PROCESS_LOAD_MS),
        `the following test reported ${JSON.stringify(following.coldStart)}`
      );
    });
  });

  test('the fake runner pays its slow first launch once, even when two daemons launch together', { timeout: CASE_TIMEOUT_MS }, async () => {
    await onARunnerWhoseFirstLaunchIsSlow(async resolveRuntime => {
      const coldStarts = [];
      await superviseDaemons(
        {
          deadlineMs: WARM_UP_DEADLINE_MS,
          token: TEST_TOKEN,
          tmpPrefix: 'browser-warm-up-',
          resolveRuntime,
          onColdStart: coldStart => coldStarts.push(coldStart),
        },
        async daemons => {
          const pair = await Promise.all([daemons.startDaemon(), daemons.startDaemon()]);
          await Promise.all(pair.map(daemon => daemon.send(BLANK_PAGE)));
        }
      );

      const slowLaunches = coldStarts.filter(({ launchMs }) => atLeast(launchMs, SLOW_FIRST_LAUNCH_MS));
      assert.equal(slowLaunches.length, 1, JSON.stringify(coldStarts));
    });
  });
});

describe('a warm-up that does not complete', { concurrency: true }, () => {
  test('a warm-up whose browser cannot be acquired rejects with the daemon\'s answer', { timeout: CASE_TIMEOUT_MS }, async () => {
    const withoutPlaywright = mkdtempSync(resolve(tmpdir(), 'browser-warm-up-'));
    try {
      await assert.rejects(
        warmUpBrowser({
          resolveRuntime: () => ({ ACCELERATOR_PLAYWRIGHT_NS_ROOT: withoutPlaywright }),
          deadlineMs: WARM_UP_DEADLINE_MS,
        }),
        failure => {
          assert.ok(failure instanceof DaemonSupervisionFailure, failure.stack);
          assert.match(failure.message, /reported no cold start: \{.*"error"/);
          return true;
        }
      );
    } finally {
      rmSync(withoutPlaywright, { recursive: true, force: true });
    }
  });

  test('a warm-up whose launch never returns rejects in its cold start at its deadline, leaving no daemon', { timeout: CASE_TIMEOUT_MS }, async () => {
    const deadlineMs = 3000;
    const scratch = mkdtempSync(resolve(tmpdir(), 'browser-warm-up-'));
    const pidLog = resolve(scratch, 'pids');
    const startedAt = Date.now();
    try {
      await assert.rejects(
        warmUpBrowser({
          resolveRuntime: againstTheFakeBrowser({ FAKE_PLAYWRIGHT_LAUNCH_MS: '600000', FAKE_PLAYWRIGHT_PID_LOG: pidLog }),
          deadlineMs,
        }),
        failure => {
          assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
          assert.equal(failure.phase, PHASES.COLD_START);
          return true;
        }
      );
      const afterMs = Date.now() - startedAt;
      assert.ok(
        afterMs >= deadlineMs - TIMER_GRANULARITY_MS && afterMs <= deadlineMs + CONTENTION_ALLOWANCE_MS,
        `the warm-up rejected after ${afterMs}ms`
      );
      const ownDaemons = daemonsThatLoadedTheFake(pidLog);
      assert.equal(ownDaemons.length, 1, `the warm-up's daemons: ${ownDaemons}`);
      await eventually(
        () => !ownDaemons.some(isAlive),
        CONTENTION_ALLOWANCE_MS,
        'the warm-up left its daemon running'
      );
    } finally {
      killSurvivors(daemonsThatLoadedTheFake(pidLog));
      rmSync(scratch, { recursive: true, force: true });
    }
  });
});

describe('the warm-up report', () => {
  test('a completed warm-up reports its cold start and exits 0', () => {
    const report = warmUpReport({ coldStart: { totalMs: 900, loadMs: 400, launchMs: 300, pageSetupMs: 200 } });

    assert.deepEqual(report, {
      line: 'design-automation: Chromium warm-up: cold start 900ms (playwright-core load 400ms, launch 300ms, page setup 200ms)',
      exitCode: 0,
    });
  });

  test('a failed warm-up reports its failure and exits 1', () => {
    const report = warmUpReport({ failure: new DaemonDeadlinePassed(120000, null) });

    assert.equal(report.exitCode, 1);
    assert.equal(
      report.line,
      'design-automation: Chromium warm-up failed: daemon deadline of 120000ms passed: no daemon wait was pending; the test body itself overran'
    );
  });
});

async function runTheEntryPoint(scratch, { browserTree, env = {} }) {
  const pidLog = resolve(scratch, 'pids');
  const entryPoint = spawn(process.execPath, [WARM_UP_ENTRY_POINT], {
    env: {
      ...process.env,
      ACCELERATOR_TREE_DRIVER: BROWSER_THAT_EVALUATES_IN_NODE,
      ACCELERATOR_TREE_BROWSER: browserTree,
      FAKE_PLAYWRIGHT_PID_LOG: pidLog,
      ...env,
    },
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  let output = '';
  entryPoint.stdout.on('data', chunk => {
    output += chunk;
  });
  entryPoint.stderr.on('data', chunk => {
    output += chunk;
  });
  const exitCode = await new Promise(settle => entryPoint.once('close', code => settle(code)));
  return { exitCode, output, daemons: daemonsThatLoadedTheFake(pidLog) };
}

describe('the lane\'s warm-up entry point', { concurrency: true }, () => {
  test('warms up against the runtime trees, prints its cold start, exits 0 and leaves no daemon', { timeout: CASE_TIMEOUT_MS }, async () => {
    const scratch = mkdtempSync(resolve(tmpdir(), 'browser-warm-up-'));
    const browserTree = resolve(scratch, 'browser');
    const markerDir = resolve(scratch, 'markers');
    let daemons = [];
    try {
      mkdirSync(browserTree);
      mkdirSync(markerDir);
      writeFileSync(resolve(browserTree, 'chrome-headless-shell'), '');

      const run = await runTheEntryPoint(scratch, {
        browserTree,
        env: {
          FAKE_PLAYWRIGHT_MARKER_DIR: markerDir,
          FAKE_PLAYWRIGHT_FIRST_LAUNCH_MS: String(ENTRY_POINT_FIRST_LAUNCH_MS),
        },
      });
      daemons = run.daemons;

      assert.equal(run.exitCode, 0, run.output);
      const [, totalMs, loadMs, launchMs, pageSetupMs] = (run.output.match(REPORTED_COLD_START) ?? []).map(Number);
      assert.ok(atLeast(launchMs, ENTRY_POINT_FIRST_LAUNCH_MS), run.output);
      assert.equal(totalMs, loadMs + launchMs + pageSetupMs, run.output);
      assert.equal(daemons.length, 1, run.output);
      assert.deepEqual(daemons.filter(isAlive), []);
    } finally {
      killSurvivors(daemons);
      rmSync(scratch, { recursive: true, force: true });
    }
  });

  test('without a browser in the runtime trees, prints why the warm-up failed, exits 1 and loads no playwright-core', { timeout: CASE_TIMEOUT_MS }, async () => {
    const scratch = mkdtempSync(resolve(tmpdir(), 'browser-warm-up-'));
    const emptyBrowserTree = resolve(scratch, 'browser');
    let daemons = [];
    try {
      mkdirSync(emptyBrowserTree);

      const run = await runTheEntryPoint(scratch, { browserTree: emptyBrowserTree });
      daemons = run.daemons;

      assert.equal(run.exitCode, 1, run.output);
      assert.match(run.output, /^design-automation: Chromium warm-up failed: .*ACCELERATOR_TREE_BROWSER/m);
      assert.deepEqual(daemons, []);
    } finally {
      killSurvivors(daemons);
      rmSync(scratch, { recursive: true, force: true });
    }
  });
});
