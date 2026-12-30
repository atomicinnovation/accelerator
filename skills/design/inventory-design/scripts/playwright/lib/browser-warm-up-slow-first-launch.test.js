import { describe, test } from 'node:test';
import assert from 'node:assert/strict';

import { warmUpBrowser } from '../browser-warm-up.js';
import { PHASES } from '../request-phase-diagnosis.js';
import { DaemonDeadlinePassed } from '../supervised-daemon.js';
import { CONTENTION_ALLOWANCE_MS } from './__fixtures__/test-timing.js';
import {
  atLeast,
  CASE_TIMEOUT_MS,
  followingTest,
  onARunnerWhoseFirstLaunchIsSlow,
  SLOW_FIRST_LAUNCH_MS,
  WARM_UP_DEADLINE_MS,
} from './__fixtures__/warm-up-runner.js';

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
      const warmUp = await warmUpBrowser({
        resolveNode: () => process.execPath,
        resolveRuntime,
        deadlineMs: WARM_UP_DEADLINE_MS,
      });
      const following = await followingTest(resolveRuntime);

      assert.equal(following.answer.result, 2, JSON.stringify(following.answer));
      assert.ok(atLeast(warmUp.launchMs, SLOW_FIRST_LAUNCH_MS), `the warm-up reported ${JSON.stringify(warmUp)}`);
      assert.ok(
        following.coldStart.launchMs < SLOW_FIRST_LAUNCH_MS - CONTENTION_ALLOWANCE_MS,
        `the following test reported ${JSON.stringify(following.coldStart)}`
      );
    });
  });
});
