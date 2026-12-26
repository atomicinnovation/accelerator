// The real daemon is forked against a fake browser that evaluates expressions
// in Node, so a command takes exactly as long as the test asks and Chromium's
// speed never enters the timings.

import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { fork } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, realpathSync, rmSync } from 'node:fs';
import { request } from 'node:http';
import { connect } from 'node:net';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { readServerInfo, SERVER_STOPPED_FILE } from './state.js';

const TIMER_GRANULARITY_MS = 50;
const CONTENTION_ALLOWANCE_MS = 5000;
const BUDGET_THAT_NEVER_RUNS_OUT = 120000;
const WALL_CLOCK_GRACE_MS = 2000;

const HANDOFF_FD = 4;
const TEST_TOKEN = 'lifetimetokenlifetimetokenlifet0';
const BROWSER_THAT_EVALUATES_IN_NODE = resolve(
  import.meta.dirname,
  '__fixtures__/playwright-that-evaluates-in-node'
);

function evaluation(ms) {
  return {
    protocol: 1,
    command: 'evaluate',
    expression: `new Promise(resolve => setTimeout(() => resolve('done'), ${Number(ms)}))`,
  };
}

const WARM_UP = { protocol: 1, command: 'evaluate', expression: '0' };

const EVALUATION_THAT_NEVER_SETTLES = {
  protocol: 1,
  command: 'evaluate',
  expression: 'new Promise(() => {})',
};

function post(url, body, { onRequest, token = TEST_TOKEN } = {}) {
  return new Promise((settle, fail) => {
    const { hostname, port } = new URL(url);
    const req = request(
      {
        hostname,
        port,
        path: '/',
        method: 'POST',
        headers: {
          'content-type': 'application/json',
          'content-length': Buffer.byteLength(body),
          'x-accelerator-token': token,
        },
      },
      res => {
        const chunks = [];
        res.on('data', chunk => chunks.push(chunk));
        res.on('end', () => {
          try {
            settle({
              status: res.statusCode,
              body: JSON.parse(Buffer.concat(chunks).toString('utf8')),
            });
          } catch (error) {
            fail(error);
          }
        });
      }
    );
    req.on('error', fail);
    req.end(body);
    onRequest?.(req);
  });
}

function rawRequest(command) {
  const body = JSON.stringify(command);
  return [
    'POST / HTTP/1.1',
    'host: 127.0.0.1',
    'content-type: application/json',
    `content-length: ${Buffer.byteLength(body)}`,
    `x-accelerator-token: ${TEST_TOKEN}`,
    '',
    body,
  ].join('\r\n');
}

function pipelined(url, commands) {
  const { hostname, port } = new URL(url);
  return new Promise((settle, fail) => {
    const socket = connect({ host: hostname, port: Number(port) }, () => {
      socket.write(commands.map(rawRequest).join(''));
      settle(socket);
    });
    socket.on('error', fail);
  });
}

async function eventually(observe, ms, description) {
  const deadline = Date.now() + ms;
  while (Date.now() < deadline) {
    const observed = observe();
    if (observed) return observed;
    await sleep(25);
  }
  throw new Error(`${description} within ${ms}ms`);
}

function forkedDaemon(stateDir, idleMs, extraEnv) {
  const child = fork(
    resolve(import.meta.dirname, '../run.js'),
    ['daemon', '--state-dir', stateDir],
    {
      env: {
        ...process.env,
        ACCELERATOR_PLAYWRIGHT_IDENTITY_FD: String(HANDOFF_FD),
        ACCELERATOR_PLAYWRIGHT_NS_ROOT: BROWSER_THAT_EVALUATES_IN_NODE,
        ACCELERATOR_PLAYWRIGHT_IDLE_MS: String(idleMs),
        FAKE_PLAYWRIGHT_LOG: resolve(stateDir, 'playwright.log'),
        ...extraEnv,
      },
      stdio: ['ignore', 'ignore', 'pipe', 'ipc', 'pipe'],
    }
  );
  child.stdio[HANDOFF_FD].end(`${child.pid}\n1700000000\np\n${TEST_TOKEN}\n`);
  return child;
}

async function withDaemon({ idleMs, env = {} }, exercise) {
  const stateDir = realpathSync(mkdtempSync(resolve(tmpdir(), 'daemon-lifetime-')));
  const forkedAt = Date.now();
  const child = forkedDaemon(stateDir, idleMs, env);
  const exited = new Promise(settle => child.once('exit', settle));
  let stderr = '';
  child.stderr.on('data', chunk => {
    stderr += chunk;
  });
  try {
    const info = await eventually(
      () => readServerInfo(stateDir),
      CONTENTION_ALLOWANCE_MS,
      'server-info.json did not appear'
    );
    const readyAt = Date.now();
    const log = resolve(stateDir, 'playwright.log');
    await exercise({
      forkedAt,
      readyAt,
      signal: name => child.kill(name),
      stderr: () => stderr,
      send: async command => (await post(info.url, JSON.stringify(command))).body,
      sendText: text => post(info.url, text),
      sendUnauthenticated: command =>
        post(info.url, JSON.stringify(command), { token: 'not-the-token' }),
      pipeline: commands => pipelined(info.url, commands),
      abandon: command =>
        new Promise(settle => {
          post(info.url, JSON.stringify(command), { onRequest: settle }).catch(() => {});
        }),
      evaluationsStarted: count =>
        eventually(
          () =>
            existsSync(log) &&
            readFileSync(log, 'utf8').split('\n').filter(line => line === 'evaluate')
              .length >= count,
          CONTENTION_ALLOWANCE_MS,
          `${count} evaluation(s) did not start`
        ),
      stopRecord: ms =>
        eventually(
          () => {
            const path = resolve(stateDir, SERVER_STOPPED_FILE);
            return existsSync(path) && JSON.parse(readFileSync(path, 'utf8'));
          },
          ms,
          'server-stopped.json did not appear'
        ),
    });
  } finally {
    child.kill('SIGTERM');
    await exited;
    rmSync(stateDir, { recursive: true, force: true });
  }
}

function assertBetween(actual, low, high, what) {
  assert.ok(
    actual >= low && actual <= high,
    `${what} was ${actual}, expected between ${low} and ${high}`
  );
}

describe("the daemon's lifetime", { concurrency: true }, () => {
  test('a signal stop records the request it interrupted', { timeout: 30000 }, async () => {
    await withDaemon({ idleMs: BUDGET_THAT_NEVER_RUNS_OUT }, async daemon => {
      const sentAt = Date.now();
      const interrupted = daemon.send(evaluation(4000)).catch(error => error);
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

  test('a daemon that stops with no traffic records start-up as its last activity', { timeout: 30000 }, async () => {
    const budget = 2000;
    await withDaemon({ idleMs: budget }, async daemon => {
      const record = await daemon.stopRecord(budget + 2 * CONTENTION_ALLOWANCE_MS);

      assert.equal(record.reason, 'idle');
      assert.equal(record.requests_in_flight, 0);
      assert.equal(record.idle_ms, budget);
      assertBetween(record.last_activity_at_ms, daemon.forkedAt, daemon.readyAt, 'last activity');
      assertBetween(
        record.shutdown_began_at_ms - record.last_activity_at_ms,
        budget,
        budget + CONTENTION_ALLOWANCE_MS,
        'idle period'
      );
    });
  });

  test("an answered command is the daemon's last activity", { timeout: 30000 }, async () => {
    const duration = 3000;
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
    const budget = 2000;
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
    const budget = 2000;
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
    const budget = 2000;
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
    const budget = 2000;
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
    await withDaemon({ idleMs: 4000, env: { FAKE_PLAYWRIGHT_LAUNCH_MS: '8000' } }, async daemon => {
      const answer = await daemon.send(evaluation(0));

      assert.equal(answer.result, 'done', JSON.stringify(answer));
    });
  });

  test('a command that outlasts the idle budget is answered', { timeout: 30000 }, async () => {
    await withDaemon({ idleMs: 4000 }, async daemon => {
      await daemon.send(WARM_UP);
      const answer = await daemon.send(evaluation(8000));

      assert.equal(answer.result, 'done', JSON.stringify(answer));
    });
  });

  test('idle time counts from the last response', { timeout: 30000 }, async () => {
    const budget = 2000;
    const duration = 4000;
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
        record.shutdown_began_at_ms - record.last_activity_at_ms,
        budget,
        budget + CONTENTION_ALLOWANCE_MS,
        'idle period'
      );
    });
  });

  test('a late request is served and restarts the idle period', { timeout: 40000 }, async () => {
    const budget = 3000;
    const duration = 6000;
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
        record.shutdown_began_at_ms - record.last_activity_at_ms,
        budget,
        budget + CONTENTION_ALLOWANCE_MS,
        'idle period'
      );
    });
  });

  test('an overlapping request does not end the idle period early, and both ending lets the daemon go idle', { timeout: 30000 }, async () => {
    const budget = 2000;
    const duration = 5000;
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
        longAnsweredAt,
        'last activity'
      );
      assert.ok(
        record.shutdown_began_at_ms - record.last_activity_at_ms >= budget,
        'the daemon stopped before its idle budget ran out'
      );
    });
  });

  test('a command that ignores its timeout still stops the daemon at its own backstop when another overlaps it', { timeout: 30000 }, async () => {
    const wallClock = 1000;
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
  test("a browser that wedges after launch is stopped by the command's backstop", { timeout: 30000 }, async () => {
    const wallClock = 1000;
    await withDaemon(
      {
        idleMs: BUDGET_THAT_NEVER_RUNS_OUT,
        env: {
          ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS: String(wallClock),
          FAKE_PLAYWRIGHT_NEW_CONTEXT_NEVER_SETTLES: '1',
        },
      },
      async daemon => {
        const answered = daemon.send(WARM_UP);
        const record = await daemon.stopRecord(
          wallClock + WALL_CLOCK_GRACE_MS + CONTENTION_ALLOWANCE_MS
        );
        const answer = await answered;

        assert.equal(answer.error, 'wall-clock-exceeded', JSON.stringify(answer));
        assert.equal(record.reason, 'wall-clock');
        assert.equal(record.op, 'evaluate');
      }
    );
  });
});
