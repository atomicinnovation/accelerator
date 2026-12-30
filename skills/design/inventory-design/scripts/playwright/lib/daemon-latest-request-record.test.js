import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { setTimeout as sleep } from 'node:timers/promises';
import { writeRequestPhases, REQUEST_PHASES_FILE } from './state.js';
import { TIMER_GRANULARITY_MS } from './__fixtures__/test-timing.js';
import {
  BUDGET_THAT_NEVER_RUNS_OUT,
  evaluation,
  EVALUATION_THAT_NEVER_SETTLES,
  WALL_CLOCK_GRACE_MS,
  WALL_CLOCK_SPARING_A_CONTENDED_COMMAND_MS,
  WARM_UP,
  withDaemon,
} from './__fixtures__/forked-daemon.js';
import { occupyRecordWithDirectory } from './__fixtures__/unwritable-record.js';

function recordWarnings(stderr) {
  return stderr.split('\n').filter(line => line.includes(REQUEST_PHASES_FILE));
}

describe('the record of the latest request', { concurrency: true }, () => {
  test("a cold command's phases are recorded in order before its answer arrives", { timeout: 30000 }, async () => {
    const launchMs = 500;
    await withDaemon(
      { idleMs: BUDGET_THAT_NEVER_RUNS_OUT, env: { FAKE_PLAYWRIGHT_LAUNCH_MS: String(launchMs) } },
      async daemon => {
        const sentAt = Date.now();
        const answer = await daemon.send(WARM_UP);
        const record = daemon.requestPhases();
        const answeredAt = Date.now();

        assert.equal(answer.result, 0, JSON.stringify(answer));
        assert.equal(record.command, 'evaluate');
        assert.ok(record.received_at_ms >= sentAt, JSON.stringify(record));
        assert.ok(record.playwright_load_began_at_ms >= record.received_at_ms, JSON.stringify(record));
        assert.ok(record.browser_launch_began_at_ms >= record.playwright_load_began_at_ms, JSON.stringify(record));
        assert.ok(record.browser_launched_at_ms >= record.browser_launch_began_at_ms, JSON.stringify(record));
        assert.ok(record.page_ready_at_ms >= record.browser_launched_at_ms, JSON.stringify(record));
        assert.ok(record.response_sent_at_ms >= record.page_ready_at_ms, JSON.stringify(record));
        assert.ok(record.response_sent_at_ms <= answeredAt, JSON.stringify(record));
        assert.ok(
          record.browser_launched_at_ms - record.browser_launch_began_at_ms >= launchMs - TIMER_GRANULARITY_MS,
          JSON.stringify(record)
        );
      }
    );
  });

  test("a slow load of playwright-core is recorded inside the cold start, before the launch began", { timeout: 30000 }, async () => {
    const loadMs = 500;
    await withDaemon(
      { idleMs: BUDGET_THAT_NEVER_RUNS_OUT, env: { FAKE_PLAYWRIGHT_IMPORT_MS: String(loadMs) } },
      async daemon => {
        const answer = await daemon.send(WARM_UP);
        const record = daemon.requestPhases();

        assert.equal(answer.result, 0, JSON.stringify(answer));
        assert.ok(
          record.browser_launch_began_at_ms - record.playwright_load_began_at_ms >= loadMs - TIMER_GRANULARITY_MS,
          JSON.stringify(record)
        );
      }
    );
  });

  test("a request's id is recorded only when it is 1 to 64 of the permitted characters", { timeout: 30000 }, async () => {
    const longest = 'a'.repeat(64);
    const status = { protocol: 1, command: 'daemon-status' };
    await withDaemon({ idleMs: BUDGET_THAT_NEVER_RUNS_OUT }, async daemon => {
      const recordedIdFor = async requestId => {
        await daemon.sendWithRequestId(status, requestId);
        return daemon.requestPhases().request_id;
      };

      assert.equal(await recordedIdFor('Req-7f3a_1.b'), 'Req-7f3a_1.b');
      assert.equal(await recordedIdFor(longest), longest);
      assert.equal(await recordedIdFor(undefined), null);
      assert.equal(await recordedIdFor(''), null);
      assert.equal(await recordedIdFor(`${longest}a`), null);
      assert.equal(await recordedIdFor('a/b'), null);
    });
  });

  test("a warm command's record has no browser phases", { timeout: 30000 }, async () => {
    await withDaemon({ idleMs: BUDGET_THAT_NEVER_RUNS_OUT }, async daemon => {
      await daemon.send(WARM_UP);
      await daemon.sendWithRequestId(WARM_UP, 'warm');
      const record = daemon.requestPhases();

      assert.equal(record.request_id, 'warm');
      assert.ok(!('playwright_load_began_at_ms' in record), JSON.stringify(record));
      assert.ok(!('browser_launch_began_at_ms' in record), JSON.stringify(record));
      assert.ok(!('browser_launched_at_ms' in record), JSON.stringify(record));
      assert.ok(!('page_ready_at_ms' in record), JSON.stringify(record));
      assert.ok(record.response_sent_at_ms >= record.received_at_ms, JSON.stringify(record));
    });
  });

  test('a command that never settles is recorded as received and not answered', { timeout: 30000 }, async () => {
    await withDaemon({ idleMs: BUDGET_THAT_NEVER_RUNS_OUT }, async daemon => {
      await daemon.send(WARM_UP);
      const waiting = daemon.sendWithRequestId(EVALUATION_THAT_NEVER_SETTLES, 'hung').catch(() => {});
      await daemon.evaluationsStarted(2);
      const record = daemon.requestPhases();

      assert.equal(record.request_id, 'hung');
      assert.equal(record.command, 'evaluate');
      assert.ok(!('response_sent_at_ms' in record), JSON.stringify(record));
      daemon.signal('SIGKILL');
      await waiting;
    });
  });

  test("the backstop's answer is the one recorded, and an operation that settles after it changes nothing", { timeout: 30000 }, async () => {
    const wallClock = WALL_CLOCK_SPARING_A_CONTENDED_COMMAND_MS;
    const backstop = wallClock + WALL_CLOCK_GRACE_MS;
    const lateBy = 1500;
    await withDaemon(
      {
        idleMs: BUDGET_THAT_NEVER_RUNS_OUT,
        env: {
          ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS: String(wallClock),
          FAKE_PLAYWRIGHT_CLOSE_NEVER_SETTLES: '1',
        },
      },
      async daemon => {
        await daemon.send(WARM_UP);
        const sentAt = Date.now();
        const answer = await daemon.send(evaluation(backstop + lateBy));
        const recordAtTheAnswer = daemon.requestPhases();
        await sleep(lateBy + 1000);
        const recordOnceSettled = daemon.requestPhases();
        daemon.signal('SIGKILL');

        assert.equal(answer.error, 'wall-clock-exceeded', JSON.stringify(answer));
        assert.ok(
          recordAtTheAnswer.response_sent_at_ms >= sentAt + backstop - TIMER_GRANULARITY_MS,
          JSON.stringify(recordAtTheAnswer)
        );
        assert.deepEqual(recordOnceSettled, recordAtTheAnswer);
      }
    );
  });

  test('an invalid-JSON body is answered and its answer recorded', { timeout: 30000 }, async () => {
    await withDaemon({ idleMs: BUDGET_THAT_NEVER_RUNS_OUT }, async daemon => {
      const answer = await daemon.sendText('not json');
      const record = daemon.requestPhases();

      assert.equal(answer.status, 400);
      assert.equal(record.command, null);
      assert.ok(record.response_sent_at_ms >= record.received_at_ms, JSON.stringify(record));
    });
  });

  test('a record that cannot be written fails no command and warns once', { timeout: 30000 }, async () => {
    await withDaemon({ idleMs: BUDGET_THAT_NEVER_RUNS_OUT }, async daemon => {
      occupyRecordWithDirectory(daemon.stateDir);

      const cold = await daemon.send(WARM_UP);
      const warm = await daemon.send(WARM_UP);

      assert.equal(cold.result, 0, JSON.stringify(cold));
      assert.equal(warm.result, 0, JSON.stringify(warm));
      assert.equal(recordWarnings(daemon.stderr()).length, 1, daemon.stderr());
    });
  });

  test("a predecessor's record is gone before the daemon listens", { timeout: 30000 }, async () => {
    await withDaemon(
      {
        idleMs: BUDGET_THAT_NEVER_RUNS_OUT,
        prepareSlot: stateDir =>
          writeRequestPhases(stateDir, { request_id: 'stale', command: 'navigate', received_at_ms: 1 }),
      },
      async daemon => {
        assert.equal(daemon.requestPhases(), null);
      }
    );
  });

  test("a predecessor's record that cannot be removed still lets the daemon start and answer", { timeout: 30000 }, async () => {
    await withDaemon(
      { idleMs: BUDGET_THAT_NEVER_RUNS_OUT, prepareSlot: occupyRecordWithDirectory },
      async daemon => {
        const answer = await daemon.send(WARM_UP);

        assert.equal(answer.result, 0, JSON.stringify(answer));
        assert.equal(recordWarnings(daemon.stderr()).length, 1, daemon.stderr());
      }
    );
  });
});
