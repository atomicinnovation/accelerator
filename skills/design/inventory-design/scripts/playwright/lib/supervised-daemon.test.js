import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { connect, createServer } from 'node:net';
import { setTimeout as sleep } from 'node:timers/promises';

import {
  DaemonConnectionLost,
  DaemonDeadlinePassed,
  DaemonStartUpFailed,
  superviseDaemons,
} from '../supervised-daemon.js';
import { PHASES } from '../request-phase-diagnosis.js';
import { readRequestPhases } from './state.js';
import {
  BROWSER_THAT_EVALUATES_IN_NODE,
  CONTENTION_ALLOWANCE_MS,
  TIMER_GRANULARITY_MS,
} from './__fixtures__/test-timing.js';

const DEADLINE_MS = 6000;
const CASE_TIMEOUT_MS = DEADLINE_MS + 2 * CONTENTION_ALLOWANCE_MS;
const TEST_TOKEN = 'supervisortokensupervisortoken00';

const WARM_UP = { protocol: 1, command: 'evaluate', expression: '0' };
const EVALUATION_THAT_NEVER_SETTLES = {
  protocol: 1,
  command: 'evaluate',
  expression: 'new Promise(() => {})',
};
const STATUS = { protocol: 1, command: 'daemon-status' };
const LAUNCH_THAT_NEVER_RETURNS = { FAKE_PLAYWRIGHT_LAUNCH_MS: '600000' };

function againstTheFakeBrowser(options = {}) {
  return {
    deadlineMs: DEADLINE_MS,
    token: TEST_TOKEN,
    tmpPrefix: 'supervised-daemon-',
    resolveRuntime: () => ({ ACCELERATOR_PLAYWRIGHT_NS_ROOT: BROWSER_THAT_EVALUATES_IN_NODE }),
    baseEnv: () => ({ ACCELERATOR_PLAYWRIGHT_IDLE_MS: '20000' }),
    ...options,
  };
}

function isAlive(pid) {
  try {
    process.kill(pid, 0);
    return true;
  } catch {
    return false;
  }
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

function killSurvivors(pids) {
  for (const pid of pids) {
    if (isAlive(pid)) process.kill(pid, 'SIGKILL');
  }
}

async function supervisedRejection(options, exercise) {
  const startedAt = Date.now();
  try {
    await superviseDaemons(options, exercise);
  } catch (failure) {
    return { failure, afterMs: Date.now() - startedAt };
  }
  assert.fail('the supervision settled without rejecting');
}

function assertArrivedAtItsBound(afterMs, boundMs) {
  assert.ok(
    afterMs >= boundMs - TIMER_GRANULARITY_MS && afterMs <= boundMs + CONTENTION_ALLOWANCE_MS,
    `the rejection arrived after ${afterMs}ms, expected about ${boundMs}ms`
  );
}

const IDENTITY_NEVER_HANDED_OVER = () => {};

async function withReplyWithholdingRelay(exercise) {
  const sockets = new Set();
  const relay = createServer(client => {
    sockets.add(client);
    client.on('error', () => {});
    client.once('data', chunk => {
      const daemonPort = Number(relay.daemonPort);
      const upstream = connect({ host: '127.0.0.1', port: daemonPort }, () => {
        upstream.write(chunk);
        client.on('data', more => upstream.write(more));
      });
      sockets.add(upstream);
      upstream.on('error', () => {});
      upstream.resume();
    });
  });
  await new Promise(listening => relay.listen(0, '127.0.0.1', listening));
  const routeTo = info => {
    relay.daemonPort = info.port;
    return `http://127.0.0.1:${relay.address().port}/`;
  };
  try {
    return await exercise(routeTo);
  } finally {
    for (const socket of sockets) socket.destroy();
    await new Promise(closed => relay.close(closed));
  }
}

function untilAnswered(stateDir, command) {
  return eventually(
    () => {
      const record = readRequestPhases(stateDir);
      return record?.command === command && record.response_sent_at_ms !== undefined;
    },
    CONTENTION_ALLOWANCE_MS,
    `the daemon did not answer ${command}`
  );
}

describe('a supervised daemon wait that does not complete names its phase', { concurrency: true }, () => {
  test('a daemon that never starts up is named in start-up at the deadline', { timeout: CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    try {
      const { failure, afterMs } = await supervisedRejection(
        againstTheFakeBrowser({ handOffIdentity: (_pipe, pid) => pids.push(pid) }),
        daemons => daemons.startDaemon()
      );

      assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
      assert.equal(failure.phase, PHASES.START_UP);
      assert.match(failure.message, /waiting on start-up/);
      assertArrivedAtItsBound(afterMs, DEADLINE_MS);
    } finally {
      killSurvivors(pids);
    }
  });

  test('a daemon that does not start within its start-up budget fails start-up at once', { timeout: CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    try {
      const { failure, afterMs } = await supervisedRejection(
        againstTheFakeBrowser({
          startUpMs: 1000,
          handOffIdentity: (_pipe, pid) => pids.push(pid),
        }),
        daemons => daemons.startDaemon()
      );

      assert.ok(failure instanceof DaemonStartUpFailed, failure.stack);
      assert.equal(failure.phase, PHASES.START_UP);
      assertArrivedAtItsBound(afterMs, 1000);
    } finally {
      killSurvivors(pids);
    }
  });

  test('a launch that never returns is named in cold start, with its request and command', { timeout: CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    try {
      const { failure, afterMs } = await supervisedRejection(againstTheFakeBrowser(), async daemons => {
        const daemon = await daemons.startDaemon(LAUNCH_THAT_NEVER_RETURNS);
        pids.push(daemon.pid);
        await daemon.send(WARM_UP);
      });

      assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
      assert.equal(failure.phase, PHASES.COLD_START);
      assert.match(failure.message, /request \S+ \(evaluate\) began launching Chromium \d+ms ago/);
      assertArrivedAtItsBound(afterMs, DEADLINE_MS);
    } finally {
      killSurvivors(pids);
    }
  });

  test('a command that never settles is named in its command', { timeout: CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    try {
      const { failure, afterMs } = await supervisedRejection(againstTheFakeBrowser(), async daemons => {
        const daemon = await daemons.startDaemon();
        pids.push(daemon.pid);
        await daemon.send(WARM_UP);
        await daemon.send(EVALUATION_THAT_NEVER_SETTLES);
      });

      assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
      assert.equal(failure.phase, PHASES.COMMAND);
      assert.match(failure.message, /server-stopped\.json: none/);
      assertArrivedAtItsBound(afterMs, DEADLINE_MS);
    } finally {
      killSurvivors(pids);
    }
  });

  test('an answer that never arrives is named in its reply', { timeout: CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    try {
      await withReplyWithholdingRelay(async routeTo => {
        const { failure, afterMs } = await supervisedRejection(
          againstTheFakeBrowser({ routeTo }),
          async daemons => {
            const daemon = await daemons.startDaemon();
            pids.push(daemon.pid);
            await daemon.send(STATUS);
          }
        );

        assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
        assert.equal(failure.phase, PHASES.REPLY);
        assertArrivedAtItsBound(afterMs, DEADLINE_MS);
      });
    } finally {
      killSurvivors(pids);
    }
  });

  test("a daemon stopped while its answer is withheld shows its stop record in the reply's diagnosis", { timeout: CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    try {
      await withReplyWithholdingRelay(async routeTo => {
        const { failure } = await supervisedRejection(
          againstTheFakeBrowser({ routeTo }),
          async daemons => {
            const daemon = await daemons.startDaemon();
            pids.push(daemon.pid);
            const waiting = daemon.send(STATUS);
            await untilAnswered(daemon.stateDir, 'daemon-status');
            daemon.kill('SIGTERM');
            await waiting;
          }
        );

        assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
        assert.equal(failure.phase, PHASES.REPLY);
        assert.match(failure.message, /server-stopped\.json: \{.*"reason":"sigterm"/);
      });
    } finally {
      killSurvivors(pids);
    }
  });

  test('a daemon stopped during a launch that never returns loses the connection before the deadline', { timeout: CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    try {
      const { failure, afterMs } = await supervisedRejection(againstTheFakeBrowser(), async daemons => {
        const daemon = await daemons.startDaemon(LAUNCH_THAT_NEVER_RETURNS);
        pids.push(daemon.pid);
        const waiting = daemon.send(WARM_UP);
        await eventually(
          () => readRequestPhases(daemon.stateDir)?.browser_launch_began_at_ms,
          CONTENTION_ALLOWANCE_MS,
          'the launch did not begin'
        );
        daemon.kill('SIGTERM');
        await waiting;
      });

      assert.ok(failure instanceof DaemonConnectionLost, failure.stack);
      assert.equal(failure.phase, PHASES.COLD_START);
      assert.match(failure.message, /server-stopped\.json: \{.*"reason":"sigterm"/);
      assert.ok(afterMs < DEADLINE_MS, `the lost connection was reported after ${afterMs}ms`);
    } finally {
      killSurvivors(pids);
    }
  });

  test('a daemon that exits during start-up fails start-up at once, with its stderr', { timeout: CASE_TIMEOUT_MS }, async () => {
    const { failure, afterMs } = await supervisedRejection(
      againstTheFakeBrowser({ handOffIdentity: pipe => pipe.end('not an identity\n') }),
      daemons => daemons.startDaemon()
    );

    assert.ok(failure instanceof DaemonStartUpFailed, failure.stack);
    assert.equal(failure.phase, PHASES.START_UP);
    assert.match(failure.message, /daemon stderr:\n {2}.*identity handoff carried 1 of 4 fields/s);
    assert.ok(afterMs < DEADLINE_MS, `the failed start-up was reported after ${afterMs}ms`);
  });
});
