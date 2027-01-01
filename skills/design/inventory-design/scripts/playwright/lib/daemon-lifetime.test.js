import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, realpathSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { setTimeout as sleep } from 'node:timers/promises';
import { readServerInfo, SERVER_STOPPED_FILE } from './state.js';
import {
  BROWSER_THAT_EVALUATES_IN_NODE,
  CONTENTION_ALLOWANCE_MS,
  DAEMON_FORCED_EXIT_MS,
  eventually,
  IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS,
  TIMER_GRANULARITY_MS,
} from './__fixtures__/test-timing.js';
import { isAlive, killSurvivors } from './__fixtures__/daemon-processes.js';
import { START_UP_LIMIT_MS } from './__fixtures__/supervised-daemons.js';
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

const HALF_SPEED_SYSTEM_CLOCK = pathToFileURL(
  resolve(import.meta.dirname, '__fixtures__/half-speed-system-clock.js')
);
const TEST_TOKEN = 'lifetimetokenlifetimetokenlifet0';

function assertBetween(actual, low, high, what) {
  assert.ok(
    actual >= low && actual <= high,
    `${what} was ${actual}, expected between ${low} and ${high}`
  );
}

describe("a forked daemon's start-up", { concurrency: true }, () => {
  const neverReached = () => assert.fail('the exercise ran without a started daemon');

  test('a daemon that exits before it has started fails its case at once, with its stderr', { timeout: 30000 }, async () => {
    await assert.rejects(
      withDaemon(
        { idleMs: BUDGET_THAT_NEVER_RUNS_OUT, handOffIdentity: pipe => pipe.end('not an identity\n') },
        neverReached
      ),
      /the daemon exited with code \d+ before it had started:\n.*identity handoff carried 1 of 4 fields/s
    );
  });

  test('a daemon that never starts fails its case at the start-up limit, and is stopped', { timeout: 30000 }, async t => {
    const pids = [];
    t.after(() => killSurvivors(pids));

    await assert.rejects(
      withDaemon(
        {
          idleMs: BUDGET_THAT_NEVER_RUNS_OUT,
          startUpLimitMs: 200,
          handOffIdentity: (_pipe, pid) => {
            pids.push(pid);
            process.kill(pid, 'SIGSTOP');
          },
        },
        neverReached
      ),
      /server-info\.json did not appear within 200ms/
    );
    assert.deepEqual(pids.map(isAlive), [false]);
  });
});

describe("the daemon's lifetime", { concurrency: true }, () => {
  test('a signal stop records the request it interrupted', { timeout: 30000 }, async () => {
    const env = { ACCELERATOR_PLAYWRIGHT_FORCED_EXIT_GRACE_MS: '300' };
    await withDaemon({ idleMs: BUDGET_THAT_NEVER_RUNS_OUT, env }, async daemon => {
      const sentAt = Date.now();
      const interrupted = daemon.send(evaluation(CONTENTION_ALLOWANCE_MS)).catch(error => error);
      await daemon.evaluationsStarted(1);
      const signalledAt = Date.now();
      daemon.signal('SIGTERM');
      const record = await daemon.stopRecord(CONTENTION_ALLOWANCE_MS);
      await interrupted;

      assert.equal(record.reason, 'sigterm');
      assert.equal(record.requests_in_flight, 1);
      assert.equal(record.idle_ms, BUDGET_THAT_NEVER_RUNS_OUT);
      assert.ok(
        record.last_activity_at_ms <= sentAt,
        `last activity ${record.last_activity_at_ms} is after the evaluate was sent at ${sentAt}`
      );
      assertBetween(
        record.shutdown_began_at_ms,
        signalledAt,
        signalledAt + CONTENTION_ALLOWANCE_MS,
        'shutdown began'
      );
    });
  });

  test('a daemon stopped mid-launch exits at its forced-exit grace, before the launch arrives', { timeout: 30000 }, async () => {
    await withDaemon(
      {
        idleMs: BUDGET_THAT_NEVER_RUNS_OUT,
        env: {
          ACCELERATOR_PLAYWRIGHT_FORCED_EXIT_GRACE_MS: '300',
          FAKE_PLAYWRIGHT_LAUNCH_MS: String(DAEMON_FORCED_EXIT_MS),
          FAKE_PLAYWRIGHT_SIGTERM_AT_LAUNCH: '1',
        },
      },
      async daemon => {
        const interrupted = daemon.send(WARM_UP).catch(error => error);
        await daemon.exited(DAEMON_FORCED_EXIT_MS + CONTENTION_ALLOWANCE_MS);
        await interrupted;
        const record = await daemon.stopRecord(CONTENTION_ALLOWANCE_MS);

        assert.equal(record.reason, 'sigterm');
        assert.equal(daemon.browserEvents('launch'), 1);
        assert.equal(daemon.browserEvents('close'), 0, 'the launch arrived before the exit');
      }
    );
  });

  test('a daemon that stops with no traffic records start-up as its last activity', { timeout: 30000 }, async () => {
    const budget = IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS;
    await withDaemon({ idleMs: budget }, async daemon => {
      const record = await daemon.stopRecord(budget + 2 * CONTENTION_ALLOWANCE_MS);

      assert.equal(record.reason, 'idle');
      assert.equal(record.requests_in_flight, 0);
      assert.equal(record.idle_ms, budget);
      assertBetween(record.last_activity_at_ms, daemon.forkedAt, daemon.readyAt, 'last activity');
      assertBetween(
        record.since_last_activity_ms,
        budget,
        budget + CONTENTION_ALLOWANCE_MS,
        'idle period'
      );
    });
  });

  test('a system clock that runs slow does not shorten the recorded time since the last activity', { timeout: 30000 }, async () => {
    const budget = IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS;
    await withDaemon({ idleMs: budget, env: { NODE_OPTIONS: `--import ${HALF_SPEED_SYSTEM_CLOCK}` } }, async daemon => {
      const record = await daemon.stopRecord(budget + 2 * CONTENTION_ALLOWANCE_MS);

      assert.equal(record.reason, 'idle');
      assertBetween(
        record.since_last_activity_ms,
        budget,
        budget + CONTENTION_ALLOWANCE_MS,
        'time since the last activity'
      );
      assert.ok(
        record.shutdown_began_at_ms - record.last_activity_at_ms < record.since_last_activity_ms,
        "the daemon's system clock did not run slow"
      );
    });
  });

  test("an answered command is the daemon's last activity", { timeout: 30000 }, async () => {
    const duration = 500;
    await withDaemon({ idleMs: BUDGET_THAT_NEVER_RUNS_OUT }, async daemon => {
      const sentAt = Date.now();
      const answer = await daemon.send(evaluation(duration));
      const receivedAt = Date.now();
      daemon.signal('SIGTERM');
      const record = await daemon.stopRecord(CONTENTION_ALLOWANCE_MS);

      assert.equal(answer.result, 'done', JSON.stringify(answer));
      assertBetween(
        record.last_activity_at_ms,
        sentAt + duration - TIMER_GRANULARITY_MS,
        receivedAt + CONTENTION_ALLOWANCE_MS,
        'last activity'
      );
    });
  });

  test('an invalid request still lets the daemon go idle', { timeout: 30000 }, async () => {
    const budget = IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS;
    await withDaemon({ idleMs: budget }, async daemon => {
      const answer = await daemon.sendText('not json');
      const answeredAt = Date.now();
      const record = await daemon.stopRecord(budget + 2 * CONTENTION_ALLOWANCE_MS);

      assert.equal(answer.status, 400);
      assert.equal(record.reason, 'idle');
      assert.equal(record.requests_in_flight, 0);
      assert.ok(
        record.shutdown_began_at_ms <= answeredAt + budget + CONTENTION_ALLOWANCE_MS,
        `shutdown began at ${record.shutdown_began_at_ms}, long after the answer at ${answeredAt}`
      );
    });
  });

  test('a refused request neither counts as in flight nor restarts the idle period', { timeout: 30000 }, async () => {
    const budget = IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS;
    await withDaemon({ idleMs: budget }, async daemon => {
      let stopped = false;
      const refusals = (async () => {
        while (!stopped) {
          const refusal = await daemon.sendUnauthenticated(WARM_UP).catch(() => null);
          if (refusal) assert.equal(refusal.status, 403);
          await sleep(500);
        }
      })();
      const record = await daemon
        .stopRecord(budget + 2 * CONTENTION_ALLOWANCE_MS)
        .finally(() => {
          stopped = true;
        });
      await refusals;

      assert.equal(record.reason, 'idle');
      assert.equal(record.requests_in_flight, 0);
      assertBetween(record.last_activity_at_ms, daemon.forkedAt, daemon.readyAt, 'last activity');
    });
  });

  test('a client that abandons a running command still lets the daemon go idle', { timeout: 30000 }, async () => {
    const budget = IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS;
    await withDaemon({ idleMs: budget }, async daemon => {
      const running = await daemon.abandon(EVALUATION_THAT_NEVER_SETTLES);
      await daemon.evaluationsStarted(1);
      running.destroy();
      const abandonedAt = Date.now();
      const record = await daemon.stopRecord(budget + 2 * CONTENTION_ALLOWANCE_MS);

      assert.equal(record.reason, 'idle');
      assert.equal(record.requests_in_flight, 0);
      assert.ok(
        record.shutdown_began_at_ms <= abandonedAt + budget + CONTENTION_ALLOWANCE_MS,
        `shutdown began at ${record.shutdown_began_at_ms}, long after the client left at ${abandonedAt}`
      );
    });
  });

  test('pipelined requests on a dropped connection still let the daemon go idle', { timeout: 30000 }, async () => {
    const budget = IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS;
    await withDaemon({ idleMs: budget }, async daemon => {
      await daemon.send(WARM_UP);
      const connection = await daemon.pipeline([EVALUATION_THAT_NEVER_SETTLES, WARM_UP]);
      await daemon.evaluationsStarted(3);
      connection.destroy();
      const droppedAt = Date.now();
      const record = await daemon.stopRecord(budget + 2 * CONTENTION_ALLOWANCE_MS);

      assert.equal(record.reason, 'idle');
      assert.equal(record.requests_in_flight, 0);
      assert.ok(
        record.shutdown_began_at_ms <= droppedAt + budget + CONTENTION_ALLOWANCE_MS,
        `shutdown began at ${record.shutdown_began_at_ms}, long after the connection dropped at ${droppedAt}`
      );
    });
  });

  test('an idle budget beyond the longest timer delay is kept without overflowing it', { timeout: 30000 }, async () => {
    const beyondTheLongestTimerDelay = 2 ** 32;
    await withDaemon({ idleMs: beyondTheLongestTimerDelay }, async daemon => {
      await sleep(500);
      const answer = await daemon.send(WARM_UP);

      assert.equal(answer.result, 0, JSON.stringify(answer));
      assert.doesNotMatch(daemon.stderr(), /TimeoutOverflowWarning/);
    });
  });

  test('a cold start that outlasts the idle budget is answered', { timeout: 30000 }, async () => {
    const budget = IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS;
    const launchMs = budget + 500;
    await withDaemon({ idleMs: budget, env: { FAKE_PLAYWRIGHT_LAUNCH_MS: String(launchMs) } }, async daemon => {
      const answer = await daemon.send(evaluation(0));

      assert.equal(answer.result, 'done', JSON.stringify(answer));
    });
  });

  test('a command that outlasts the idle budget is answered', { timeout: 30000 }, async () => {
    const budget = IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS;
    const duration = budget + 500;
    await withDaemon({ idleMs: budget }, async daemon => {
      await daemon.send(WARM_UP);
      const answer = await daemon.send(evaluation(duration));

      assert.equal(answer.result, 'done', JSON.stringify(answer));
    });
  });

  test('idle time counts from the last response', { timeout: 40000 }, async () => {
    const budget = IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS;
    const duration = budget + 500;
    await withDaemon({ idleMs: budget }, async daemon => {
      await daemon.send(WARM_UP);
      const sentAt = Date.now();
      const answer = await daemon.send(evaluation(duration));
      const record = await daemon.stopRecord(budget + 2 * CONTENTION_ALLOWANCE_MS);

      assert.equal(answer.result, 'done', JSON.stringify(answer));
      assert.equal(record.reason, 'idle');
      assert.equal(record.requests_in_flight, 0);
      assert.equal(record.idle_ms, budget);
      assert.ok(
        record.last_activity_at_ms >= sentAt + duration - TIMER_GRANULARITY_MS,
        `last activity ${record.last_activity_at_ms} came before the command sent at ${sentAt} could finish`
      );
      assertBetween(
        record.since_last_activity_ms,
        budget,
        budget + CONTENTION_ALLOWANCE_MS,
        'idle period'
      );
    });
  });

  test('a late request is served and restarts the idle period', { timeout: 40000 }, async () => {
    const budget = IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS;
    const duration = budget + 500;
    await withDaemon({ idleMs: budget }, async daemon => {
      await daemon.send(WARM_UP);
      await sleep(500);
      const sentAt = Date.now();
      const answer = await daemon.send(evaluation(duration));
      const record = await daemon.stopRecord(budget + 2 * CONTENTION_ALLOWANCE_MS);

      assert.equal(answer.result, 'done', JSON.stringify(answer));
      assert.equal(record.reason, 'idle');
      assert.ok(
        record.last_activity_at_ms >= sentAt + duration - TIMER_GRANULARITY_MS,
        `last activity ${record.last_activity_at_ms} came before the late command sent at ${sentAt} could finish`
      );
      assertBetween(
        record.since_last_activity_ms,
        budget,
        budget + CONTENTION_ALLOWANCE_MS,
        'idle period'
      );
    });
  });

  test('an overlapping request does not end the idle period early, and both ending lets the daemon go idle', { timeout: 40000 }, async () => {
    const budget = IDLE_BUDGET_OUTLASTING_A_CONTENDED_START_UP_MS;
    const duration = budget + 1000;
    await withDaemon({ idleMs: budget }, async daemon => {
      await daemon.send(WARM_UP);
      const longSentAt = Date.now();
      const long = daemon.send(evaluation(duration));
      await daemon.evaluationsStarted(2);
      await daemon.send(WARM_UP);
      const answer = await long;
      const longAnsweredAt = Date.now();
      const record = await daemon.stopRecord(budget + 2 * CONTENTION_ALLOWANCE_MS);

      assert.equal(answer.result, 'done', JSON.stringify(answer));
      assert.equal(record.reason, 'idle');
      assert.equal(record.requests_in_flight, 0);
      assertBetween(
        record.last_activity_at_ms,
        longSentAt + duration - TIMER_GRANULARITY_MS,
        longAnsweredAt + CONTENTION_ALLOWANCE_MS,
        'last activity, which the daemon stamps on seeing the request end after its answer has gone,'
      );
      assert.ok(
        record.since_last_activity_ms >= budget,
        'the daemon stopped before its idle budget ran out'
      );
    });
  });

  test('a command that ignores its timeout still stops the daemon at its own backstop when another overlaps it', { timeout: 30000 }, async () => {
    const wallClock = WALL_CLOCK_SPARING_A_CONTENDED_COMMAND_MS;
    const backstop = wallClock + WALL_CLOCK_GRACE_MS;
    await withDaemon(
      {
        idleMs: BUDGET_THAT_NEVER_RUNS_OUT,
        env: { ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS: String(wallClock) },
      },
      async daemon => {
        await daemon.send(WARM_UP);
        const sentAt = Date.now();
        const stuck = daemon.send(EVALUATION_THAT_NEVER_SETTLES);
        await daemon.evaluationsStarted(2);
        const overlapping = await daemon.send(evaluation(0));
        const record = await daemon.stopRecord(backstop + CONTENTION_ALLOWANCE_MS);
        const answer = await stuck;

        assert.equal(overlapping.result, 'done', JSON.stringify(overlapping));
        assert.equal(answer.error, 'wall-clock-exceeded', JSON.stringify(answer));
        assert.equal(answer.details.op, 'evaluate');
        assert.equal(record.reason, 'wall-clock');
        assert.equal(record.op, 'evaluate');
        assert.equal(record.wall_clock_ms, wallClock);
        assert.equal(record.requests_in_flight, 1);
        assert.ok(
          record.shutdown_began_at_ms >= sentAt + backstop - TIMER_GRANULARITY_MS,
          `shutdown began at ${record.shutdown_began_at_ms}, before the backstop of the command sent at ${sentAt}`
        );
      }
    );
  });

  test('a backstop fires at its wall-clock grace', { timeout: 30000 }, async () => {
    await withDaemon(
      {
        idleMs: BUDGET_THAT_NEVER_RUNS_OUT,
        env: {
          ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS: '100',
          ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_GRACE_MS: '200',
        },
      },
      async daemon => {
        const answer = await daemon.send(evaluation(1500));

        assert.equal(answer.error, 'wall-clock-exceeded', JSON.stringify(answer));
      }
    );
  });

  test('a page setup that wedges is answered by the acquisition budget, and the wall clock, started once the page is ready, never fires', { timeout: 30000 }, async () => {
    const wallClock = 500;
    const budgetPastTheBackstop = CONTENTION_ALLOWANCE_MS;
    await withDaemon(
      {
        idleMs: BUDGET_THAT_NEVER_RUNS_OUT,
        env: {
          ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS: String(wallClock),
          ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS: String(budgetPastTheBackstop),
          FAKE_PLAYWRIGHT_WEDGED_CONTEXTS: '1',
        },
      },
      async daemon => {
        const answer = await daemon.send(WARM_UP);
        const status = await daemon.send(STATUS);

        assert.equal(answer.error, 'browser-acquisition-timeout', JSON.stringify(answer));
        assert.equal(answer.details.stage, 'page-setup');
        assert.equal(status.state, 'running', JSON.stringify(status));
        assert.ok(!existsSync(resolve(daemon.stateDir, SERVER_STOPPED_FILE)), 'the daemon stopped');
      }
    );
  });
});

const PARENT_THAT_FORKS_A_DAEMON = `
  const { fork } = require('node:child_process');
  const [runJs, stateDir, nsRoot, token] = process.argv.slice(1);
  const daemon = fork(runJs, ['daemon', '--state-dir', stateDir], {
    env: {
      ...process.env,
      ACCELERATOR_PLAYWRIGHT_IDENTITY_FD: '4',
      ACCELERATOR_PLAYWRIGHT_NS_ROOT: nsRoot,
      ACCELERATOR_PLAYWRIGHT_IDLE_MS: '120000',
    },
    stdio: ['ignore', 'ignore', 'ignore', 'ipc', 'pipe'],
  });
  daemon.stdio[4].end(daemon.pid + '\\n1700000000\\np\\n' + token + '\\n');
  process.stdout.write(daemon.pid + '\\n');
`;

describe('a daemon whose parent is gone', () => {
  test('a daemon forked over IPC stops when its parent dies', { timeout: 30000 }, async () => {
    const stateDir = realpathSync(mkdtempSync(resolve(tmpdir(), 'daemon-lifetime-')));
    const parent = spawn(
      process.execPath,
      ['-e', PARENT_THAT_FORKS_A_DAEMON, resolve(import.meta.dirname, '../run.js'), stateDir, BROWSER_THAT_EVALUATES_IN_NODE, TEST_TOKEN],
      { stdio: ['ignore', 'pipe', 'inherit'] }
    );
    let printed = '';
    parent.stdout.on('data', chunk => {
      printed += chunk;
    });
    const daemonPid = () => Number(printed.trim()) || null;
    try {
      await eventually(() => readServerInfo(stateDir), START_UP_LIMIT_MS, 'server-info.json did not appear');
      await eventually(daemonPid, CONTENTION_ALLOWANCE_MS, 'the parent did not print its daemon');

      parent.kill('SIGKILL');

      await eventually(() => !isAlive(daemonPid()), CONTENTION_ALLOWANCE_MS, 'the orphaned daemon was still running');
      const stopped = JSON.parse(readFileSync(resolve(stateDir, SERVER_STOPPED_FILE), 'utf8'));
      assert.equal(stopped.reason, 'parent-gone');
    } finally {
      parent.kill('SIGKILL');
      if (daemonPid()) killSurvivors([daemonPid()]);
      rmSync(stateDir, { recursive: true, force: true });
    }
  });
});
