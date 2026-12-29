import { describe, test } from 'node:test';
import assert from 'node:assert/strict';

import { warmUpBrowser } from '../browser-warm-up.js';
import { PHASES } from '../request-phase-diagnosis.js';
import { DaemonDeadlinePassed, superviseDaemons } from '../supervised-daemon.js';
import { CONTENTION_ALLOWANCE_MS } from './__fixtures__/test-timing.js';
import {
  atLeast,
  CASE_TIMEOUT_MS,
  followingTest,
  onARunnerWhoseFirstLaunchIsSlow,
  PER_PROCESS_LOAD_MS,
  SLOW_FIRST_LAUNCH_MS,
  WARM_UP_DEADLINE_MS,
} from './__fixtures__/warm-up-runner.js';

const TEST_TOKEN = 'warmuptestwarmuptestwarmuptest00';
const BLANK_PAGE = { protocol: 1, command: 'navigate', url: 'about:blank' };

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
