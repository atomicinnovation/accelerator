import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { connect, createServer } from 'node:net';

import { DaemonConnectionLost, DaemonDeadlinePassed, DaemonStartUpFailed } from '../supervised-daemon.js';
import { PHASES } from '../request-phase-diagnosis.js';
import { readRequestPhases } from './state.js';
import {
  CONTENTION_ALLOWANCE_MS,
  DAEMON_FORCED_EXIT_MS,
  DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS,
  eventually,
} from './__fixtures__/test-timing.js';
import { holdTheEventLoopUntilEnded, isAlive, killSurvivors } from './__fixtures__/daemon-processes.js';
import {
  assertArrivedAtItsBound,
  CASE_TIMEOUT_MS,
  DEADLINE_MS,
  EVALUATION_THAT_NEVER_SETTLES,
  LAUNCH_THAT_NEVER_RETURNS,
  rejectionApartFromStartUp,
  START_UP_LIMIT_MS,
  STATUS,
  superviseApartFromStartUp,
  supervisedRejection,
  supervisionAgainstTheFakeBrowser,
  WARM_UP,
} from './__fixtures__/supervised-daemons.js';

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
        supervisionAgainstTheFakeBrowser({ handOffIdentity: (_pipe, pid) => pids.push(pid) }),
        daemons => daemons.startDaemon()
      );

      assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
      assert.equal(failure.phase, PHASES.START_UP);
      assert.match(failure.message, /waiting on start-up/);
      assertArrivedAtItsBound(afterMs, DEADLINE_MS);
      await eventually(() => !pids.some(isAlive), CONTENTION_ALLOWANCE_MS, 'the unstarted daemon was still running');
    } finally {
      killSurvivors(pids);
    }
  });

  test('a daemon that does not start within its start-up budget fails start-up at once', { timeout: CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    try {
      const { failure, afterMs } = await supervisedRejection(
        supervisionAgainstTheFakeBrowser({
          startUpMs: 1000,
          handOffIdentity: (_pipe, pid) => pids.push(pid),
        }),
        daemons => daemons.startDaemon()
      );

      assert.ok(failure instanceof DaemonStartUpFailed, failure.stack);
      assert.equal(failure.phase, PHASES.START_UP);
      assertArrivedAtItsBound(afterMs, 1000);
      await eventually(() => !pids.some(isAlive), CONTENTION_ALLOWANCE_MS, 'the unstarted daemon was still running');
    } finally {
      killSurvivors(pids);
    }
  });

  test('a launch that never returns is named in cold start, with its request and command', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const pids = [];
    try {
      const { failure, afterMs } = await rejectionApartFromStartUp(supervisionAgainstTheFakeBrowser(), async daemons => {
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

  test('a load of playwright-core that never finishes is named in cold start, loading playwright-core', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const pids = [];
    try {
      const { failure, afterMs } = await rejectionApartFromStartUp(supervisionAgainstTheFakeBrowser(), async daemons => {
        const daemon = await daemons.startDaemon({ FAKE_PLAYWRIGHT_IMPORT_MS: '600000' });
        pids.push(daemon.pid);
        await daemon.send(WARM_UP);
      });

      assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
      assert.equal(failure.phase, PHASES.COLD_START);
      assert.match(failure.message, /request \S+ \(evaluate\) began loading playwright-core \d+ms ago/);
      assertArrivedAtItsBound(afterMs, DEADLINE_MS);
    } finally {
      killSurvivors(pids);
    }
  });

  test('a page setup that never finishes is named in cold start, after Chromium launched', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const pids = [];
    try {
      const { failure } = await rejectionApartFromStartUp(supervisionAgainstTheFakeBrowser(), async daemons => {
        const daemon = await daemons.startDaemon({ FAKE_PLAYWRIGHT_WEDGED_CONTEXTS: 'all' });
        pids.push(daemon.pid);
        await daemon.send(WARM_UP);
      });

      assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
      assert.equal(failure.phase, PHASES.COLD_START);
      assert.match(failure.message, /request \S+ \(evaluate\) launched Chromium \d+ms ago and its page is not yet set up/);
    } finally {
      killSurvivors(pids);
    }
  });

  test('a command that never settles is named in its command', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const pids = [];
    try {
      const { failure, afterMs } = await rejectionApartFromStartUp(supervisionAgainstTheFakeBrowser(), async daemons => {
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

  test('an answer that never arrives is named in its reply', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    let sentAt;
    const pids = [];
    try {
      await withReplyWithholdingRelay(async routeTo => {
        const { failure, afterMs } = await rejectionApartFromStartUp(
          supervisionAgainstTheFakeBrowser({ routeTo }),
          async daemons => {
            const daemon = await daemons.startDaemon();
            pids.push(daemon.pid);
            sentAt = Date.now();
            await daemon.send(STATUS);
          }
        );
        const sinceSentMs = Date.now() - sentAt;

        assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
        assert.equal(failure.phase, PHASES.REPLY);
        const [, answeredMsAgo] = failure.message.match(/was answered (-?\d+)ms ago/);
        assert.ok(answeredMsAgo >= 0 && answeredMsAgo <= sinceSentMs, failure.message);
        assertArrivedAtItsBound(afterMs, DEADLINE_MS);
      });
    } finally {
      killSurvivors(pids);
    }
  });

  test("a daemon stopped while its answer is withheld shows its stop record in the reply's diagnosis", { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const pids = [];
    try {
      await withReplyWithholdingRelay(async routeTo => {
        const { failure } = await rejectionApartFromStartUp(
          supervisionAgainstTheFakeBrowser({ routeTo }),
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

  test('a daemon stopped during a launch that never returns loses the connection before the deadline', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const deadlineMs = DEADLINE_OUTLASTING_A_CONTENDED_START_UP_MS + DAEMON_FORCED_EXIT_MS;
    const pids = [];
    try {
      const { failure, afterMs } = await rejectionApartFromStartUp(supervisionAgainstTheFakeBrowser({ deadlineMs }), async daemons => {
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
      assert.ok(afterMs < deadlineMs, `the lost connection was reported after ${afterMs}ms`);
    } finally {
      killSurvivors(pids);
    }
  });

  test('a daemon that exits during start-up fails start-up at once, with its stderr', { timeout: CASE_TIMEOUT_MS }, async () => {
    const { failure, afterMs } = await supervisedRejection(
      supervisionAgainstTheFakeBrowser({ handOffIdentity: pipe => pipe.end('not an identity\n') }),
      daemons => daemons.startDaemon()
    );

    assert.ok(failure instanceof DaemonStartUpFailed, failure.stack);
    assert.equal(failure.phase, PHASES.START_UP);
    assert.match(failure.message, /daemon stderr:\n {2}.*identity handoff carried 1 of 4 fields/s);
    assert.ok(afterMs < DEADLINE_MS, `the failed start-up was reported after ${afterMs}ms`);
  });
});

describe('a command abandoned in its cold start is named in cold start', () => {
  test('even when its daemon has gone before its lost connection is seen', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    let pid;
    let abandoned;
    await superviseApartFromStartUp(supervisionAgainstTheFakeBrowser(), async daemons => {
      const daemon = await daemons.startDaemon(LAUNCH_THAT_NEVER_RETURNS);
      pid = daemon.pid;
      abandoned = assert.rejects(daemon.send(WARM_UP), { name: 'DaemonConnectionLost', phase: PHASES.COLD_START });
      await eventually(
        () => readRequestPhases(daemon.stateDir)?.browser_launch_began_at_ms,
        CONTENTION_ALLOWANCE_MS,
        'the launch did not begin'
      );
    }).then(() => holdTheEventLoopUntilEnded(pid));

    await abandoned;
  });
});
