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
import { daemonsStartedBy, isAlive, killSurvivors } from './__fixtures__/daemon-processes.js';

const SLOW_FIRST_COST_MS = 11000;
const FOLLOWING_TEST_DEADLINE_MS = 6000;
const WARM_UP_DEADLINE_MS = SLOW_FIRST_COST_MS + CONTENTION_ALLOWANCE_MS;
const CASE_TIMEOUT_MS = WARM_UP_DEADLINE_MS + FOLLOWING_TEST_DEADLINE_MS + 2 * CONTENTION_ALLOWANCE_MS;
const WARM_UP_ENTRY_POINT = resolve(import.meta.dirname, '../run-browser-warm-up.js');
const TEST_TOKEN = 'warmuptestwarmuptestwarmuptest00';

const SLOW_FIRSTS = [
  {
    name: 'a slow first load of playwright-core',
    env: { FAKE_PLAYWRIGHT_FIRST_IMPORT_MS: String(SLOW_FIRST_COST_MS) },
    paidIn: coldStart => coldStart.loadMs,
  },
  {
    name: 'a slow first Chromium launch',
    env: { FAKE_PLAYWRIGHT_FIRST_LAUNCH_MS: String(SLOW_FIRST_COST_MS) },
    paidIn: coldStart => coldStart.launchMs,
  },
];

function againstTheFakeBrowser(env) {
  return () => ({ ACCELERATOR_PLAYWRIGHT_NS_ROOT: BROWSER_THAT_EVALUATES_IN_NODE, ...env });
}

async function withRunnerWhoseFirstsAreSlow(slowFirst, exercise) {
  const markerDir = mkdtempSync(resolve(tmpdir(), 'browser-warm-up-'));
  try {
    return await exercise(againstTheFakeBrowser({ FAKE_PLAYWRIGHT_MARKER_DIR: markerDir, ...slowFirst.env }));
  } finally {
    rmSync(markerDir, { recursive: true, force: true });
  }
}

function followingTest(resolveRuntime) {
  return superviseDaemons(
    {
      deadlineMs: FOLLOWING_TEST_DEADLINE_MS,
      token: TEST_TOKEN,
      tmpPrefix: 'browser-warm-up-',
      resolveRuntime,
      baseEnv: () => ({ ACCELERATOR_PLAYWRIGHT_IDLE_MS: '20000' }),
    },
    async daemons => {
      const daemon = await daemons.startDaemon();
      return daemon.send({ protocol: 1, command: 'evaluate', expression: '1 + 1' });
    }
  );
}

describe('a runner whose first browser start is slow', { concurrency: true }, () => {
  for (const slowFirst of SLOW_FIRSTS) {
    test(`without a warm-up, ${slowFirst.name} fails the following test in its cold start`, { timeout: CASE_TIMEOUT_MS }, async () => {
      await withRunnerWhoseFirstsAreSlow(slowFirst, async resolveRuntime => {
        await assert.rejects(followingTest(resolveRuntime), failure => {
          assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
          assert.equal(failure.phase, PHASES.COLD_START);
          return true;
        });
      });
    });

    test(`a warm-up pays ${slowFirst.name} itself and reports it, so the following test is answered in time`, { timeout: CASE_TIMEOUT_MS }, async () => {
      await withRunnerWhoseFirstsAreSlow(slowFirst, async resolveRuntime => {
        const coldStart = await warmUpBrowser({ resolveRuntime, deadlineMs: WARM_UP_DEADLINE_MS });
        const answer = await followingTest(resolveRuntime);

        assert.equal(answer.result, 2, JSON.stringify(answer));
        assert.ok(
          slowFirst.paidIn(coldStart) >= SLOW_FIRST_COST_MS - TIMER_GRANULARITY_MS,
          `the warm-up reported ${JSON.stringify(coldStart)}`
        );
      });
    });
  }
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
    const startedAt = Date.now();
    try {
      await assert.rejects(
        warmUpBrowser({
          resolveRuntime: againstTheFakeBrowser({ FAKE_PLAYWRIGHT_LAUNCH_MS: '600000' }),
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
      await eventually(
        () => daemonsStartedBy(process.pid).length === 0,
        CONTENTION_ALLOWANCE_MS,
        'the warm-up left its daemon running'
      );
    } finally {
      killSurvivors(daemonsStartedBy(process.pid));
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

describe('the lane\'s warm-up entry point', () => {
  test('warms up against the runtime trees, prints its cold start, exits 0 and leaves no daemon', { timeout: CASE_TIMEOUT_MS }, async () => {
    const scratch = mkdtempSync(resolve(tmpdir(), 'browser-warm-up-'));
    const browserTree = resolve(scratch, 'browser');
    const markerDir = resolve(scratch, 'markers');
    let daemons = [];
    try {
      mkdirSync(browserTree);
      mkdirSync(markerDir);
      writeFileSync(resolve(browserTree, 'chrome-headless-shell'), '');
      const entryPoint = spawn(process.execPath, [WARM_UP_ENTRY_POINT], {
        env: {
          ...process.env,
          ACCELERATOR_TREE_DRIVER: BROWSER_THAT_EVALUATES_IN_NODE,
          ACCELERATOR_TREE_BROWSER: browserTree,
          FAKE_PLAYWRIGHT_MARKER_DIR: markerDir,
          FAKE_PLAYWRIGHT_FIRST_LAUNCH_MS: '2000',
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
      const exited = new Promise(settle => entryPoint.once('close', code => settle(code)));

      daemons = await eventually(
        () => {
          const found = daemonsStartedBy(entryPoint.pid);
          return found.length > 0 && found;
        },
        CONTENTION_ALLOWANCE_MS,
        'the entry point started no daemon'
      );
      const exitCode = await exited;

      assert.equal(exitCode, 0, output);
      assert.match(output, /^design-automation: Chromium warm-up: cold start \d+ms \(playwright-core load \d+ms, launch \d+ms, page setup \d+ms\)$/m);
      assert.deepEqual(daemons.filter(isAlive), []);
    } finally {
      killSurvivors(daemons);
      rmSync(scratch, { recursive: true, force: true });
    }
  });
});
