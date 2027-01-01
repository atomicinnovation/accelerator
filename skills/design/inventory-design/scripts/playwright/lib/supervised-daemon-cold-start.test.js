import { describe, test } from 'node:test';
import assert from 'node:assert/strict';

import { ColdStartOutlastedItsBound, DaemonDeadlinePassed, superviseDaemons } from '../supervised-daemon.js';
import { PHASES } from '../request-phase-diagnosis.js';
import {
  CONTENTION_ALLOWANCE_MS,
  DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS,
  TIMER_GRANULARITY_MS,
} from './__fixtures__/test-timing.js';
import { killSurvivors } from './__fixtures__/daemon-processes.js';
import {
  assertArrivedAtItsBound,
  DEADLINE_MS,
  EVALUATION_THAT_NEVER_SETTLES,
  LAUNCH_THAT_NEVER_RETURNS,
  rejectionApartFromStartUp,
  START_UP_LIMIT_MS,
  superviseApartFromStartUp,
  supervisionAgainstTheFakeBrowser,
  WARM_UP,
} from './__fixtures__/supervised-daemons.js';

const BOUND_MS = 12000;
const COLD_START_CASE_TIMEOUT_MS = DEADLINE_MS + BOUND_MS + 2 * CONTENTION_ALLOWANCE_MS + START_UP_LIMIT_MS;
const SLOWER_THAN_THE_DEADLINE_MS = 7000;

function evaluationLasting(ms) {
  return { protocol: 1, command: 'evaluate', expression: `new Promise(settle => setTimeout(settle, ${ms}, 'settled'))` };
}

function recordingColdStarts(options) {
  const coldStarts = [];
  const supervision = supervisionAgainstTheFakeBrowser({
    onColdStart: coldStart => coldStarts.push(coldStart),
    ...options,
  });
  return { coldStarts, supervision };
}

describe('a supervised cold start extends the deadline by the time it spent, up to its bound', { concurrency: true }, () => {
  test('a launch slower than the deadline, within the bound, passes', { timeout: COLD_START_CASE_TIMEOUT_MS }, async () => {
    const { coldStarts, supervision } = recordingColdStarts({ coldStartBoundMs: BOUND_MS });

    const answer = await superviseApartFromStartUp(supervision, async daemons => {
      const daemon = await daemons.startDaemon({ FAKE_PLAYWRIGHT_LAUNCH_MS: String(SLOWER_THAN_THE_DEADLINE_MS) });
      return daemon.send(WARM_UP);
    });

    assert.deepEqual(answer, { protocol: 1, result: 0 });
    assert.equal(coldStarts.length, 1);
    assert.ok(coldStarts[0].launchMs >= SLOWER_THAN_THE_DEADLINE_MS - TIMER_GRANULARITY_MS, JSON.stringify(coldStarts));
  });

  test('a playwright-core load slower than the deadline, within the bound, passes', { timeout: COLD_START_CASE_TIMEOUT_MS }, async () => {
    const { coldStarts, supervision } = recordingColdStarts({ coldStartBoundMs: BOUND_MS });

    const answer = await superviseApartFromStartUp(supervision, async daemons => {
      const daemon = await daemons.startDaemon({ FAKE_PLAYWRIGHT_IMPORT_MS: String(SLOWER_THAN_THE_DEADLINE_MS) });
      return daemon.send(WARM_UP);
    });

    assert.deepEqual(answer, { protocol: 1, result: 0 });
    assert.equal(coldStarts.length, 1);
    assert.ok(coldStarts[0].loadMs >= SLOWER_THAN_THE_DEADLINE_MS - TIMER_GRANULARITY_MS, JSON.stringify(coldStarts));
  });

  test('a finished cold start keeps extending the deadline through its own command', { timeout: COLD_START_CASE_TIMEOUT_MS }, async () => {
    const commandMs = 2000;
    const deadlineMs = DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + commandMs;

    const answer = await superviseApartFromStartUp(
      supervisionAgainstTheFakeBrowser({ deadlineMs, coldStartBoundMs: deadlineMs + CONTENTION_ALLOWANCE_MS }),
      async daemons => {
        const daemon = await daemons.startDaemon({ FAKE_PLAYWRIGHT_LAUNCH_MS: String(deadlineMs) });
        return daemon.send(evaluationLasting(commandMs));
      }
    );

    assert.deepEqual(answer, { protocol: 1, result: 'settled' });
  });

  test('a finished cold start keeps extending the deadline through the next command', { timeout: COLD_START_CASE_TIMEOUT_MS }, async () => {
    const launchMs = 7500;
    const longestWaitForACheckMs = CONTENTION_ALLOWANCE_MS;
    const nextCommandMs = longestWaitForACheckMs + 500;

    const answer = await superviseApartFromStartUp(
      supervisionAgainstTheFakeBrowser({
        deadlineMs: DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + nextCommandMs,
        coldStartBoundMs: launchMs + longestWaitForACheckMs,
      }),
      async daemons => {
        const daemon = await daemons.startDaemon({ FAKE_PLAYWRIGHT_LAUNCH_MS: String(launchMs) });
        await daemon.send(WARM_UP);
        return daemon.send(evaluationLasting(nextCommandMs));
      }
    );

    assert.deepEqual(answer, { protocol: 1, result: 'settled' });
  });

  test('a cold start that fails keeps extending the deadline once it is answered', { timeout: COLD_START_CASE_TIMEOUT_MS }, async () => {
    const nextCommandMs = 1000;
    const deadlineMs = DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + nextCommandMs;
    const acquisitionMs = deadlineMs + 1000;

    const answers = await superviseApartFromStartUp(
      supervisionAgainstTheFakeBrowser({ deadlineMs, coldStartBoundMs: acquisitionMs + CONTENTION_ALLOWANCE_MS }),
      async daemons => {
        const daemon = await daemons.startDaemon({
          FAKE_PLAYWRIGHT_WEDGED_CONTEXTS: '1',
          ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS: String(acquisitionMs),
        });
        const failed = await daemon.send(WARM_UP);
        return { failed, next: await daemon.send(evaluationLasting(nextCommandMs)) };
      }
    );

    assert.equal(answers.failed.error, 'browser-acquisition-timeout', JSON.stringify(answers));
    assert.deepEqual(answers.next, { protocol: 1, result: 'settled' });
  });

  test('two daemons starting cold at once spend the bound only as fast as time passes', { timeout: COLD_START_CASE_TIMEOUT_MS }, async () => {
    const answers = await superviseApartFromStartUp(
      supervisionAgainstTheFakeBrowser({ coldStartBoundMs: BOUND_MS }),
      async daemons => {
        const slowToLaunch = { FAKE_PLAYWRIGHT_LAUNCH_MS: String(SLOWER_THAN_THE_DEADLINE_MS) };
        const started = await Promise.all([daemons.startDaemon(slowToLaunch), daemons.startDaemon(slowToLaunch)]);
        return Promise.all(started.map(daemon => daemon.send(WARM_UP)));
      }
    );

    assert.deepEqual(answers, [{ protocol: 1, result: 0 }, { protocol: 1, result: 0 }]);
  });

  test('a command after a cold start gets the deadline and exactly the cold start spent', { timeout: COLD_START_CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    const { coldStarts, supervision } = recordingColdStarts({ coldStartBoundMs: BOUND_MS });
    try {
      const { failure, afterMs } = await rejectionApartFromStartUp(supervision, async daemons => {
        const daemon = await daemons.startDaemon({ FAKE_PLAYWRIGHT_LAUNCH_MS: String(SLOWER_THAN_THE_DEADLINE_MS) });
        pids.push(daemon.pid);
        await daemon.send(WARM_UP);
        await daemon.send(EVALUATION_THAT_NEVER_SETTLES);
      });

      assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
      assert.equal(failure.phase, PHASES.COMMAND, failure.message);
      const [{ totalMs }] = coldStarts;
      assert.ok(
        failure.message.startsWith(
          `daemon deadline of ${DEADLINE_MS}ms, extended by ${totalMs}ms of cold start (bound 12000ms) passed while waiting on command:`
        ),
        failure.message
      );
      assertArrivedAtItsBound(afterMs, DEADLINE_MS + totalMs);
    } finally {
      killSurvivors(pids);
    }
  });

  test('a cold start that never finishes fails once it has spent a bound shorter than the deadline', { timeout: COLD_START_CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    const coldStartBoundMs = 3000;
    const deadlineMs = coldStartBoundMs + 2 * CONTENTION_ALLOWANCE_MS;
    try {
      const { failure, afterMs } = await rejectionApartFromStartUp(
        supervisionAgainstTheFakeBrowser({ deadlineMs, coldStartBoundMs }),
        async daemons => {
          const daemon = await daemons.startDaemon(LAUNCH_THAT_NEVER_RETURNS);
          pids.push(daemon.pid);
          await daemon.send(WARM_UP);
        }
      );

      assert.ok(failure instanceof ColdStartOutlastedItsBound, failure.stack);
      assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
      assert.equal(failure.phase, PHASES.COLD_START);
      assert.match(failure.message, /cold start outlasted its bound of 3000ms while waiting on cold-start/);
      assert.match(failure.message, /began (launching Chromium|loading playwright-core) \d+ms ago/);
      assert.match(failure.message, /server-stopped\.json: none/);
      assert.ok(
        afterMs >= coldStartBoundMs - TIMER_GRANULARITY_MS && afterMs < deadlineMs - TIMER_GRANULARITY_MS,
        `the cold start failed after ${afterMs}ms`
      );
    } finally {
      killSurvivors(pids);
    }
  });

  test('a cold start that never finishes fails at a bound longer than the deadline, not at the deadline', { timeout: COLD_START_CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    try {
      const { failure, afterMs } = await rejectionApartFromStartUp(
        supervisionAgainstTheFakeBrowser({ coldStartBoundMs: BOUND_MS }),
        async daemons => {
          const daemon = await daemons.startDaemon(LAUNCH_THAT_NEVER_RETURNS);
          pids.push(daemon.pid);
          await daemon.send(WARM_UP);
        }
      );

      assert.ok(failure instanceof ColdStartOutlastedItsBound, failure.stack);
      assert.equal(failure.phase, PHASES.COLD_START);
      assert.ok(
        afterMs >= BOUND_MS - TIMER_GRANULARITY_MS && afterMs < DEADLINE_MS + BOUND_MS - TIMER_GRANULARITY_MS,
        `the cold start failed after ${afterMs}ms`
      );
      assert.match(failure.message, /daemon stderr:\n {2}\S+Z pw:browser <launching> /);
    } finally {
      killSurvivors(pids);
    }
  });

  test('a cold start that never finishes carries the launch log of its own daemon alone', { timeout: COLD_START_CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const pids = [];
    try {
      const { failure } = await rejectionApartFromStartUp(
        supervisionAgainstTheFakeBrowser({ coldStartBoundMs: BOUND_MS }),
        async daemons => {
          const healthy = await daemons.startDaemon({ ACCELERATOR_DESIGN_BROWSER_EXECUTABLE: '/healthy/chromium' });
          const hung = await daemons.startDaemon({
            ...LAUNCH_THAT_NEVER_RETURNS,
            ACCELERATOR_DESIGN_BROWSER_EXECUTABLE: '/hung/chromium',
          });
          pids.push(healthy.pid, hung.pid);
          await Promise.all([hung.send(WARM_UP), healthy.send(WARM_UP)]);
        }
      );

      assert.equal(failure.phase, PHASES.COLD_START, failure.message);
      assert.deepEqual(failure.message.match(/(?<=<launching> ).*/g), ['/hung/chromium'], failure.message);
    } finally {
      killSurvivors(pids);
    }
  });

  test("a cold start that never finishes is found behind another daemon's later command", { timeout: COLD_START_CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const pids = [];
    const coldStartBoundMs = 3000;
    const deadlineMs = coldStartBoundMs + 2 * DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS;
    try {
      const { failure, afterMs } = await rejectionApartFromStartUp(
        supervisionAgainstTheFakeBrowser({ deadlineMs, coldStartBoundMs }),
        async daemons => {
          const warm = await daemons.startDaemon();
          const cold = await daemons.startDaemon(LAUNCH_THAT_NEVER_RETURNS);
          pids.push(warm.pid, cold.pid);
          await warm.send(WARM_UP);
          await Promise.all([cold.send(WARM_UP), warm.send(EVALUATION_THAT_NEVER_SETTLES)]);
        }
      );

      assert.ok(failure instanceof ColdStartOutlastedItsBound, failure.stack);
      assert.equal(failure.phase, PHASES.COLD_START);
      assert.match(failure.message, /began (launching Chromium|loading playwright-core) \d+ms ago/);
      assert.ok(afterMs < deadlineMs - TIMER_GRANULARITY_MS, `the cold start failed after ${afterMs}ms`);
    } finally {
      killSurvivors(pids);
    }
  });

  test('a cold start with no bound is charged to the deadline', { timeout: COLD_START_CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    try {
      const { failure, afterMs } = await rejectionApartFromStartUp(supervisionAgainstTheFakeBrowser(), async daemons => {
        const daemon = await daemons.startDaemon(LAUNCH_THAT_NEVER_RETURNS);
        pids.push(daemon.pid);
        await daemon.send(WARM_UP);
      });

      assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
      assert.equal(failure.phase, PHASES.COLD_START);
      assert.match(failure.message, /^daemon deadline of 6000ms passed while waiting on cold-start:/);
      assert.doesNotMatch(failure.message, /extended by|bound/);
      assertArrivedAtItsBound(afterMs, DEADLINE_MS);
    } finally {
      killSurvivors(pids);
    }
  });
});

describe('a daemon deadline runs on elapsed time', () => {
  test('a wall clock set back during a supervision does not postpone its deadline', { timeout: 500 + 2 * CONTENTION_ALLOWANCE_MS }, async t => {
    const setBackMs = 3 * CONTENTION_ALLOWANCE_MS;
    const wallClock = Date.now;
    const supervising = superviseDaemons(
      supervisionAgainstTheFakeBrowser({ deadlineMs: 500 }),
      () => new Promise(() => {})
    );
    t.mock.method(Date, 'now', () => wallClock() - setBackMs);

    await assert.rejects(supervising, DaemonDeadlinePassed);
  });
});
