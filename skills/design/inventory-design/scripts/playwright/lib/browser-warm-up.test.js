import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';

import { warmUpBrowser, warmUpReport } from '../browser-warm-up.js';
import { PHASES } from '../request-phase-diagnosis.js';
import { DaemonDeadlinePassed, DaemonSupervisionFailure, superviseDaemons } from '../supervised-daemon.js';
import {
  BROWSER_THAT_EVALUATES_IN_NODE,
  CONTENTION_ALLOWANCE_MS,
  DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS,
  eventually,
  TIMER_GRANULARITY_MS,
} from './__fixtures__/test-timing.js';
import { daemonsThatLoadedTheFake, isAlive, killSurvivors } from './__fixtures__/daemon-processes.js';
import { nodeThatRecordsItsLaunches } from './__fixtures__/node-that-records-its-launches.js';
import { START_UP_LIMIT_MS, superviseApartFromStartUp } from './__fixtures__/supervised-daemons.js';
import { manualClock } from './__fixtures__/supervision-clocks.js';
import {
  atLeast,
  CASE_TIMEOUT_MS,
  fakeBrowserRuntime,
  followingTest,
  onARunnerThatPaysOnlyItsLoad,
  onARunnerWhoseFirstLaunchIsSlowerThanAnyContendedFastOne,
  PER_PROCESS_LOAD_MS,
  SLOWER_THAN_ANY_CONTENDED_FAST_LAUNCH_MS,
  WARM_UP_DEADLINE_MS,
} from './__fixtures__/warm-up-runner.js';

const TEST_TOKEN = 'warmuptestwarmuptestwarmuptest00';
const BLANK_PAGE = { protocol: 1, command: 'navigate', url: 'about:blank' };
const ENTRY_POINT_FIRST_LAUNCH_MS = 1000;
const WARM_UP_ENTRY_POINT = resolve(import.meta.dirname, '../run-browser-warm-up.js');
const REPORTED_COLD_START =
  /^design-automation: Chromium warm-up: cold start (\d+)ms \(playwright-core load (\d+)ms, launch (\d+)ms, page setup (\d+)ms\)$/m;

describe('a warm-up that does not complete', { concurrency: true }, () => {
  test('a warm-up whose browser cannot be acquired rejects with the daemon\'s answer', { timeout: CASE_TIMEOUT_MS }, async () => {
    const withoutPlaywright = mkdtempSync(resolve(tmpdir(), 'browser-warm-up-'));
    try {
      await assert.rejects(
        warmUpBrowser({
          resolveNode: () => process.execPath,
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
    const deadlineMs = DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS;
    const scratch = mkdtempSync(resolve(tmpdir(), 'browser-warm-up-'));
    const pidLog = resolve(scratch, 'pids');
    const clock = manualClock();
    try {
      await assert.rejects(
        warmUpBrowser({
          resolveNode: () => process.execPath,
          resolveRuntime: fakeBrowserRuntime({ FAKE_PLAYWRIGHT_LAUNCH_MS: '600000', FAKE_PLAYWRIGHT_PID_LOG: pidLog }),
          deadlineMs,
          supervise: (options, exercise) => superviseApartFromStartUp(options, exercise, clock),
        }),
        failure => {
          assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
          assert.equal(failure.phase, PHASES.COLD_START);
          assert.match(failure.message, /daemon stderr:\n {2}\S+Z pw:browser <launching> /);
          return true;
        }
      );
      const afterMs = clock.monotonicNow();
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

describe('a runner that pays only its playwright-core load', { concurrency: true }, () => {
  test('a warm-up does not spare the following test its own daemon\'s load of playwright-core', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    await onARunnerThatPaysOnlyItsLoad(async resolveRuntime => {
      const warmUp = await warmUpBrowser({
        resolveNode: () => process.execPath,
        resolveRuntime,
        deadlineMs: WARM_UP_DEADLINE_MS,
      });
      const following = await followingTest(resolveRuntime, { supervise: superviseApartFromStartUp });

      assert.ok(atLeast(warmUp.loadMs, PER_PROCESS_LOAD_MS), `the warm-up reported ${JSON.stringify(warmUp)}`);
      assert.ok(
        atLeast(following.coldStart.loadMs, PER_PROCESS_LOAD_MS),
        `the following test reported ${JSON.stringify(following.coldStart)}`
      );
    });
  });
});

describe('a runner whose first launch only just outlasts a contended fast one', { concurrency: true }, () => {
  test('the fake runner pays its slow first launch once, even when two daemons launch together', { timeout: CASE_TIMEOUT_MS }, async () => {
    await onARunnerWhoseFirstLaunchIsSlowerThanAnyContendedFastOne(async resolveRuntime => {
      const coldStarts = [];
      await superviseDaemons(
        {
          deadlineMs: WARM_UP_DEADLINE_MS,
          token: TEST_TOKEN,
          tmpPrefix: 'browser-warm-up-',
          resolveNode: () => process.execPath,
          resolveRuntime,
          onColdStart: coldStart => coldStarts.push(coldStart),
        },
        async daemons => {
          const pair = await Promise.all([daemons.startDaemon(), daemons.startDaemon()]);
          await Promise.all(pair.map(daemon => daemon.send(BLANK_PAGE)));
        }
      );

      const slowLaunches = coldStarts.filter(({ launchMs }) => atLeast(launchMs, SLOWER_THAN_ANY_CONTENDED_FAST_LAUNCH_MS));
      assert.equal(slowLaunches.length, 1, JSON.stringify(coldStarts));
    });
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
    const report = warmUpReport({ failure: new DaemonDeadlinePassed('daemon deadline of 120000ms passed', null) });

    assert.equal(report.exitCode, 1);
    assert.equal(
      report.line,
      'design-automation: Chromium warm-up failed: daemon deadline of 120000ms passed: no daemon wait was pending; the test body itself overran'
    );
  });
});

function driverTreeIn(scratch) {
  const path = resolve(scratch, 'driver');
  mkdirSync(path);
  symlinkSync(resolve(BROWSER_THAT_EVALUATES_IN_NODE, 'node_modules'), resolve(path, 'node_modules'));
  return { path, node: nodeThatRecordsItsLaunches(path) };
}

async function runTheEntryPoint(scratch, { browserTree, env = {} }) {
  const driverTree = driverTreeIn(scratch);
  const pidLog = resolve(scratch, 'pids');
  const entryPoint = spawn(process.execPath, [WARM_UP_ENTRY_POINT], {
    env: {
      ...process.env,
      ACCELERATOR_TREE_DRIVER: driverTree.path,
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
  return {
    exitCode,
    output,
    daemons: daemonsThatLoadedTheFake(pidLog),
    launchesOfTheDriverNode: driverTree.node.firstArguments().length,
  };
}

describe('the lane\'s warm-up entry point', { concurrency: true }, () => {
  test('warms up on the Node and browser of the runtime trees, prints its cold start, exits 0 and leaves no daemon', { timeout: CASE_TIMEOUT_MS }, async () => {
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
          FAKE_PLAYWRIGHT_IMPORT_MS: '0',
        },
      });
      daemons = run.daemons;

      assert.equal(run.exitCode, 0, run.output);
      const [, totalMs, loadMs, launchMs, pageSetupMs] = (run.output.match(REPORTED_COLD_START) ?? []).map(Number);
      assert.ok(atLeast(launchMs, ENTRY_POINT_FIRST_LAUNCH_MS), run.output);
      assert.equal(totalMs, loadMs + launchMs + pageSetupMs, run.output);
      assert.equal(daemons.length, 1, run.output);
      assert.equal(run.launchesOfTheDriverNode, 1, run.output);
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
