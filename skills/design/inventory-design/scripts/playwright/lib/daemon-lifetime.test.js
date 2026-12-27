// The real daemon is forked against a fake browser that evaluates expressions
// in Node, so a command takes exactly as long as the test asks and Chromium's
// speed never enters the timings.

import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { fork, spawn } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, realpathSync, rmSync } from 'node:fs';
import { request } from 'node:http';
import { connect } from 'node:net';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import {
  readRequestPhases,
  readServerInfo,
  writeRequestPhases,
  REQUEST_PHASES_FILE,
  SERVER_STOPPED_FILE,
} from './state.js';
import {
  BROWSER_THAT_EVALUATES_IN_NODE,
  CONTENTION_ALLOWANCE_MS,
  eventually,
  TIMER_GRANULARITY_MS,
} from './__fixtures__/test-timing.js';
import { isAlive, killSurvivors } from './__fixtures__/daemon-processes.js';
import { occupyRecordWithDirectory } from './__fixtures__/unwritable-record.js';

const BUDGET_THAT_NEVER_RUNS_OUT = 120000;
const WALL_CLOCK_GRACE_MS = 2000;

const HANDOFF_FD = 4;
const TEST_TOKEN = 'lifetimetokenlifetimetokenlifet0';

function evaluation(ms) {
  return {
    protocol: 1,
    command: 'evaluate',
    expression: `new Promise(resolve => setTimeout(() => resolve('done'), ${Number(ms)}))`,
  };
}

const WARM_UP = { protocol: 1, command: 'evaluate', expression: '0' };

const STATUS = { protocol: 1, command: 'daemon-status' };

const EVALUATION_THAT_NEVER_SETTLES = {
  protocol: 1,
  command: 'evaluate',
  expression: 'new Promise(() => {})',
};

function post(url, body, { onRequest, token = TEST_TOKEN, requestId } = {}) {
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
          ...(requestId === undefined ? {} : { 'x-accelerator-request-id': requestId }),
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

function recordWarnings(stderr) {
  return stderr.split('\n').filter(line => line.includes(REQUEST_PHASES_FILE));
}

function browserEvents(log, event) {
  if (!existsSync(log)) return 0;
  return readFileSync(log, 'utf8').split('\n').filter(line => line === event).length;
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

async function withDaemon({ idleMs, env = {}, prepareSlot = () => {} }, exercise) {
  const stateDir = realpathSync(mkdtempSync(resolve(tmpdir(), 'daemon-lifetime-')));
  prepareSlot(stateDir);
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
      stateDir,
      requestPhases: () => readRequestPhases(stateDir),
      signal: name => child.kill(name),
      exited: ms =>
        Promise.race([
          exited,
          sleep(ms, undefined, { ref: false }).then(() => {
            throw new Error(`the daemon did not exit within ${ms}ms`);
          }),
        ]),
      stderr: () => stderr,
      send: async command => (await post(info.url, JSON.stringify(command))).body,
      sendWithRequestId: async (command, requestId) =>
        (await post(info.url, JSON.stringify(command), { requestId })).body,
      sendText: text => post(info.url, text),
      sendUnauthenticated: command =>
        post(info.url, JSON.stringify(command), { token: 'not-the-token' }),
      pipeline: commands => pipelined(info.url, commands),
      abandon: command =>
        new Promise(settle => {
          post(info.url, JSON.stringify(command), { onRequest: settle }).catch(() => {});
        }),
      browserEvents: event => browserEvents(log, event),
      browserEventsSeen: (event, count) =>
        eventually(
          () => browserEvents(log, event) >= count,
          CONTENTION_ALLOWANCE_MS,
          `${count} ${event} event(s) were not seen`
        ),
      evaluationsStarted: count =>
        eventually(
          () => browserEvents(log, 'evaluate') >= count,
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
        longAnsweredAt + CONTENTION_ALLOWANCE_MS,
        'last activity, which the daemon stamps on seeing the request end after its answer has gone,'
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
  test('a page setup that wedges is answered by the acquisition budget, and the wall clock, started once the page is ready, never fires', { timeout: 30000 }, async () => {
    const wallClock = 500;
    const budgetPastTheBackstop = 4000;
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
      await eventually(() => readServerInfo(stateDir), CONTENTION_ALLOWANCE_MS, 'server-info.json did not appear');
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
    const wallClock = 1000;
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

describe('a bounded browser acquisition', { concurrency: true }, () => {
  const budget = 1000;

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
        await sleep(budget + 500);
        const warm = await daemon.sendWithRequestId(WARM_UP, 'warm');
        const record = daemon.requestPhases();

        assert.equal(cold.result, 0, JSON.stringify(cold));
        assert.equal(warm.result, 0, JSON.stringify(warm));
        assert.equal(record.request_id, 'warm');
        assert.ok(!('browser_launch_began_at_ms' in record), JSON.stringify(record));
        assert.ok(!('page_ready_at_ms' in record), JSON.stringify(record));
        assert.equal(daemon.browserEvents('launch'), 1);
      }
    );
  });

  test('a daemon stopped during a slow launch closes the browser when it arrives, and exits', { timeout: 30000 }, async () => {
    await withDaemon(
      { idleMs: BUDGET_THAT_NEVER_RUNS_OUT, env: { FAKE_PLAYWRIGHT_LAUNCH_MS: '2000' } },
      async daemon => {
        const unanswered = daemon.send(WARM_UP).catch(error => error);
        await daemon.browserEventsSeen('launch', 1);
        daemon.signal('SIGTERM');
        const record = await daemon.stopRecord(CONTENTION_ALLOWANCE_MS);
        await daemon.browserEventsSeen('close', 1);
        await daemon.exited(CONTENTION_ALLOWANCE_MS);

        assert.equal(record.reason, 'sigterm');
        assert.ok((await unanswered) instanceof Error, 'the request waiting on the browser was answered');
      }
    );
  });

  test("an abandoned launch that arrives late neither replaces nor closes the next command's browser, nor touches its record", { timeout: 30000 }, async () => {
    await withDaemon(
      {
        idleMs: BUDGET_THAT_NEVER_RUNS_OUT,
        env: {
          ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS: String(budget),
          FAKE_PLAYWRIGHT_LAUNCH_MS: '3000',
          FAKE_PLAYWRIGHT_SLOW_LAUNCHES: '1',
        },
      },
      async daemon => {
        const timedOut = await daemon.send(WARM_UP);
        const next = await daemon.sendWithRequestId(WARM_UP, 'next');
        const recordOfTheNext = daemon.requestPhases();
        await daemon.browserEventsSeen('close', 1);
        const recordOnceTheLateBrowserClosed = daemon.requestPhases();
        const warm = await daemon.send(WARM_UP);

        assert.equal(timedOut.error, 'browser-acquisition-timeout', JSON.stringify(timedOut));
        assert.equal(next.result, 0, JSON.stringify(next));
        assert.equal(recordOfTheNext.request_id, 'next');
        assert.ok('page_ready_at_ms' in recordOfTheNext, JSON.stringify(recordOfTheNext));
        assert.deepEqual(recordOnceTheLateBrowserClosed, recordOfTheNext);
        assert.equal(warm.result, 0, JSON.stringify(warm));
        assert.equal(daemon.browserEvents('launch'), 2);
      }
    );
  });

  test('a launch that outlasts its budget is answered as timed out, its late browser closed, and the next command launches afresh', { timeout: 30000 }, async () => {
    const wallClock = 1000;
    await withDaemon(
      {
        idleMs: BUDGET_THAT_NEVER_RUNS_OUT,
        env: {
          ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS: String(budget),
          ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS: String(wallClock),
          FAKE_PLAYWRIGHT_LAUNCH_MS: '3000',
          FAKE_PLAYWRIGHT_SLOW_LAUNCHES: '1',
        },
      },
      async daemon => {
        const sentAt = Date.now();
        const answer = await daemon.send(WARM_UP);
        const answeredAt = Date.now();
        const record = daemon.requestPhases();
        await daemon.browserEventsSeen('close', 1);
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
    const loadMs = 2500;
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
        await daemon.browserEventsSeen('imported', 1);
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
        await daemon.exited(CONTENTION_ALLOWANCE_MS);
        await unanswered;

        assert.equal(daemon.browserEvents('imported'), 1);
        assert.equal(daemon.browserEvents('launch'), 0);
      }
    );
  });

  test('a cold command that ignores its timeout is stopped by a backstop started once its page is ready', { timeout: 30000 }, async () => {
    const wallClock = 1000;
    const backstop = wallClock + WALL_CLOCK_GRACE_MS;
    const launchMs = 1500;
    await withDaemon(
      {
        idleMs: BUDGET_THAT_NEVER_RUNS_OUT,
        env: {
          ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS: String(wallClock),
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
