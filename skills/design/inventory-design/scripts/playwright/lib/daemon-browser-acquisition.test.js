import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { setTimeout as sleep } from 'node:timers/promises';
import {
  CONTENTION_ALLOWANCE_MS,
  DAEMON_FORCED_EXIT_MS,
  eventually,
  TIMER_GRANULARITY_MS,
} from './__fixtures__/test-timing.js';
import {
  BUDGET_THAT_NEVER_RUNS_OUT,
  evaluation,
  EVALUATION_THAT_NEVER_SETTLES,
  STATUS,
  WALL_CLOCK_GRACE_MS,
  WALL_CLOCK_SPARING_A_CONTENDED_COMMAND_MS,
  WARM_UP,
  withDaemon,
} from './__fixtures__/forked-daemon.js';

describe('a bounded browser acquisition', { concurrency: true }, () => {
  const budget = CONTENTION_ALLOWANCE_MS;

  test("a wedged page setup is answered as timed out in page setup, its browser closed, and the next command launches afresh", { timeout: 30000 }, async () => {
    await withDaemon(
      {
        idleMs: BUDGET_THAT_NEVER_RUNS_OUT,
        env: {
          ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS: String(budget),
          FAKE_PLAYWRIGHT_WEDGED_CONTEXTS: '1',
        },
      },
      async daemon => {
        const timedOut = await daemon.send(WARM_UP);
        await daemon.browserEventsSeen('close', 1);
        const next = await daemon.send(WARM_UP);

        assert.equal(timedOut.error, 'browser-acquisition-timeout', JSON.stringify(timedOut));
        assert.equal(timedOut.details.stage, 'page-setup');
        assert.equal(next.result, 0, JSON.stringify(next));
        assert.equal(daemon.browserEvents('launch'), 2);
      }
    );
  });

  test("a fast cold start's budget, once its time has passed, neither closes the browser nor touches a later warm command", { timeout: 30000 }, async () => {
    await withDaemon(
      {
        idleMs: BUDGET_THAT_NEVER_RUNS_OUT,
        env: { ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS: String(budget) },
      },
      async daemon => {
        const cold = await daemon.send(WARM_UP);
        const budgetSpentAt = daemon.requestPhases().received_at_ms + budget;
        await sleep(budgetSpentAt + 200 - Date.now());
        const warm = await daemon.sendWithRequestId(evaluation(0), 'warm');
        const record = daemon.requestPhases();

        assert.equal(cold.result, 0, JSON.stringify(cold));
        assert.equal(warm.result, 'done', JSON.stringify(warm));
        assert.equal(record.request_id, 'warm');
        assert.ok(!('browser_launch_began_at_ms' in record), JSON.stringify(record));
        assert.ok(!('page_ready_at_ms' in record), JSON.stringify(record));
        assert.equal(daemon.browserEvents('launch'), 1);
        assert.equal(daemon.browserEvents('close'), 0);
      }
    );
  });

  test('a daemon stopped during a slow launch closes the browser when it arrives, and exits', { timeout: 30000 }, async () => {
    const launchMs = 2000;
    await withDaemon(
      { idleMs: BUDGET_THAT_NEVER_RUNS_OUT, env: { FAKE_PLAYWRIGHT_LAUNCH_MS: String(launchMs) } },
      async daemon => {
        const unanswered = daemon.send(WARM_UP).catch(error => error);
        await daemon.browserEventsSeen('launch', 1);
        daemon.signal('SIGTERM');
        const record = await daemon.stopRecord(CONTENTION_ALLOWANCE_MS);
        await daemon.browserEventsSeen('close', 1, { dueWithinMs: launchMs });
        await daemon.exited(DAEMON_FORCED_EXIT_MS + CONTENTION_ALLOWANCE_MS);

        assert.equal(record.reason, 'sigterm');
        assert.ok((await unanswered) instanceof Error, 'the request waiting on the browser was answered');
      }
    );
  });

  test("an abandoned launch that arrives late neither replaces nor closes the next command's browser, nor touches its record", { timeout: 30000 }, async () => {
    const launchMs = budget + 1500;
    await withDaemon(
      {
        idleMs: BUDGET_THAT_NEVER_RUNS_OUT,
        env: {
          ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS: String(budget),
          FAKE_PLAYWRIGHT_LAUNCH_MS: String(launchMs),
          FAKE_PLAYWRIGHT_SLOW_LAUNCHES: '1',
        },
      },
      async daemon => {
        const timedOut = await daemon.send(WARM_UP);
        const next = await daemon.sendWithRequestId(WARM_UP, 'next');
        const recordOfTheNext = daemon.requestPhases();
        await daemon.browserEventsSeen('close', 1, { dueWithinMs: launchMs });
        const recordOnceTheLateBrowserClosed = daemon.requestPhases();
        const warm = await daemon.send(evaluation(0));

        assert.equal(timedOut.error, 'browser-acquisition-timeout', JSON.stringify(timedOut));
        assert.equal(next.result, 0, JSON.stringify(next));
        assert.equal(recordOfTheNext.request_id, 'next');
        assert.ok('page_ready_at_ms' in recordOfTheNext, JSON.stringify(recordOfTheNext));
        assert.deepEqual(recordOnceTheLateBrowserClosed, recordOfTheNext);
        assert.equal(warm.result, 'done', JSON.stringify(warm));
        assert.equal(daemon.browserEvents('launch'), 2);
      }
    );
  });

  test('a launch that outlasts its budget is answered as timed out, its late browser closed, and the next command launches afresh', { timeout: 30000 }, async () => {
    const launchMs = budget + 2000;
    const wallClock = WALL_CLOCK_SPARING_A_CONTENDED_COMMAND_MS;
    await withDaemon(
      {
        idleMs: BUDGET_THAT_NEVER_RUNS_OUT,
        env: {
          ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS: String(budget),
          ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS: String(wallClock),
          FAKE_PLAYWRIGHT_LAUNCH_MS: String(launchMs),
          FAKE_PLAYWRIGHT_SLOW_LAUNCHES: '1',
        },
      },
      async daemon => {
        const sentAt = Date.now();
        const answer = await daemon.send(WARM_UP);
        const answeredAt = Date.now();
        const record = daemon.requestPhases();
        await daemon.browserEventsSeen('close', 1, { dueWithinMs: launchMs });
        const recordOnceTheLateBrowserClosed = daemon.requestPhases();
        const next = await daemon.send(WARM_UP);
        await sleep(Math.max(0, sentAt + wallClock + WALL_CLOCK_GRACE_MS + TIMER_GRANULARITY_MS - Date.now()));
        const status = await daemon.send(STATUS);

        assert.equal(answer.error, 'browser-acquisition-timeout', JSON.stringify(answer));
        assert.equal(answer.category, 'browser');
        assert.equal(answer.retryable, true);
        assert.deepEqual(answer.details, { browser_acquisition_ms: budget, stage: 'launch' });
        assert.ok(
          record.response_sent_at_ms - record.received_at_ms >= budget - TIMER_GRANULARITY_MS,
          JSON.stringify(record)
        );
        assert.ok(answeredAt - sentAt <= budget + CONTENTION_ALLOWANCE_MS, `answered after ${answeredAt - sentAt}ms`);
        assert.deepEqual(recordOnceTheLateBrowserClosed, record);
        assert.equal(next.result, 0, JSON.stringify(next));
        assert.equal(daemon.browserEvents('launch'), 2);
        assert.equal(status.state, 'running', JSON.stringify(status));
      }
    );
  });

  test('a load of playwright-core that outlasts its budget is answered as timed out in launch, and its attempt never launches Chromium', { timeout: 30000 }, async () => {
    const loadMs = budget + 500;
    await withDaemon(
      {
        idleMs: BUDGET_THAT_NEVER_RUNS_OUT,
        env: {
          ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS: String(budget),
          FAKE_PLAYWRIGHT_IMPORT_MS: String(loadMs),
        },
      },
      async daemon => {
        const sentAt = Date.now();
        const answer = await daemon.send(WARM_UP);
        const answeredAt = Date.now();
        await daemon.browserEventsSeen('imported', 1, { dueWithinMs: loadMs });
        const next = await daemon.send(WARM_UP);
        const status = await daemon.send(STATUS);

        assert.equal(answer.error, 'browser-acquisition-timeout', JSON.stringify(answer));
        assert.deepEqual(answer.details, { browser_acquisition_ms: budget, stage: 'launch' });
        assert.ok(answeredAt - sentAt <= budget + CONTENTION_ALLOWANCE_MS, `answered after ${answeredAt - sentAt}ms`);
        assert.equal(next.result, 0, JSON.stringify(next));
        assert.equal(daemon.browserEvents('launch'), 1);
        assert.equal(status.state, 'running', JSON.stringify(status));
      }
    );
  });

  test('a daemon stopped while playwright-core loads launches no Chromium once the load ends', { timeout: 30000 }, async () => {
    await withDaemon(
      { idleMs: BUDGET_THAT_NEVER_RUNS_OUT, env: { FAKE_PLAYWRIGHT_IMPORT_MS: '1500' } },
      async daemon => {
        const unanswered = daemon.send(WARM_UP).catch(error => error);
        await eventually(
          () => daemon.requestPhases()?.playwright_load_began_at_ms,
          CONTENTION_ALLOWANCE_MS,
          'the load of playwright-core did not begin'
        );
        daemon.signal('SIGTERM');
        await daemon.exited(DAEMON_FORCED_EXIT_MS + CONTENTION_ALLOWANCE_MS);
        await unanswered;

        assert.equal(daemon.browserEvents('imported'), 1);
        assert.equal(daemon.browserEvents('launch'), 0);
      }
    );
  });

  test('a cold command that ignores its timeout is stopped by a backstop started once its page is ready', { timeout: 30000 }, async () => {
    const wallClock = 100;
    const wallClockGraceMs = 200;
    const backstop = wallClock + wallClockGraceMs;
    const launchMs = 500;
    await withDaemon(
      {
        idleMs: BUDGET_THAT_NEVER_RUNS_OUT,
        env: {
          ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS: String(wallClock),
          ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS: String(wallClockGraceMs),
          FAKE_PLAYWRIGHT_LAUNCH_MS: String(launchMs),
        },
      },
      async daemon => {
        const stuck = daemon.send(EVALUATION_THAT_NEVER_SETTLES);
        const stopped = await daemon.stopRecord(launchMs + backstop + CONTENTION_ALLOWANCE_MS);
        const answer = await stuck;
        const record = daemon.requestPhases();

        assert.equal(answer.error, 'wall-clock-exceeded', JSON.stringify(answer));
        assert.equal(stopped.reason, 'wall-clock');
        assert.ok(
          record.response_sent_at_ms >= record.page_ready_at_ms + backstop - TIMER_GRANULARITY_MS,
          JSON.stringify(record)
        );
      }
    );
  });
});
