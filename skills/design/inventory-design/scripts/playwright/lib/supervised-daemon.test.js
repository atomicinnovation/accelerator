import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, mkdtempSync, readdirSync, readFileSync, rmSync } from 'node:fs';
import { connect, createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';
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
  eventually,
  TIMER_GRANULARITY_MS,
} from './__fixtures__/test-timing.js';
import { isAlive, killSurvivors } from './__fixtures__/daemon-processes.js';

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
      await eventually(() => !pids.some(isAlive), CONTENTION_ALLOWANCE_MS, 'the unstarted daemon was still running');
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
      await eventually(() => !pids.some(isAlive), CONTENTION_ALLOWANCE_MS, 'the unstarted daemon was still running');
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

  test('a load of playwright-core that never finishes is named in cold start, loading playwright-core', { timeout: CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    try {
      const { failure, afterMs } = await supervisedRejection(againstTheFakeBrowser(), async daemons => {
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

  test('a page setup that never finishes is named in cold start, after Chromium launched', { timeout: CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    try {
      const { failure } = await supervisedRejection(againstTheFakeBrowser(), async daemons => {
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

function fakeBrowserLog() {
  const dir = mkdtempSync(resolve(tmpdir(), 'supervised-daemon-log-'));
  const path = resolve(dir, 'playwright.log');
  return {
    env: { FAKE_PLAYWRIGHT_LOG: path },
    lines: () => (existsSync(path) ? readFileSync(path, 'utf8').split('\n') : []),
    remove: () => rmSync(dir, { recursive: true, force: true }),
  };
}

describe('a supervision settles on time and leaves no daemon behind', { concurrency: true }, () => {
  test('a body that overruns with no daemon wait pending is stopped at the deadline, and can start no daemon after it', { timeout: CASE_TIMEOUT_MS }, async () => {
    const unhandled = [];
    const recordUnhandled = reason => unhandled.push(reason);
    process.on('unhandledRejection', recordUnhandled);
    let forks = 0;
    const bodyEnded = Promise.withResolvers();
    try {
      const { failure, afterMs } = await supervisedRejection(
        againstTheFakeBrowser({ handOffIdentity: () => { forks += 1; } }),
        async daemons => {
          try {
            await sleep(DEADLINE_MS + 500);
            await daemons.startDaemon();
          } finally {
            bodyEnded.resolve();
          }
        }
      );
      await bodyEnded.promise;
      await sleep(100);

      assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
      assert.equal(failure.phase, null);
      assert.match(failure.message, /no daemon wait was pending/);
      assertArrivedAtItsBound(afterMs, DEADLINE_MS);
      assert.equal(forks, 0);
      assert.deepEqual(unhandled, []);
    } finally {
      process.off('unhandledRejection', recordUnhandled);
    }
  });

  test('a daemon starts in its own state directory whatever the environment names', { timeout: CASE_TIMEOUT_MS }, async () => {
    const decoy = mkdtempSync(resolve(tmpdir(), 'supervised-daemon-decoy-'));
    const previous = process.env.ACCELERATOR_PLAYWRIGHT_STATE_DIR;
    process.env.ACCELERATOR_PLAYWRIGHT_STATE_DIR = decoy;
    try {
      await superviseDaemons(againstTheFakeBrowser(), async daemons => {
        const daemon = await daemons.startDaemon();
        await daemon.send(STATUS);

        assert.notEqual(daemon.stateDir, decoy);
        assert.ok(existsSync(resolve(daemon.stateDir, 'server-info.json')));
      });

      assert.deepEqual(readdirSync(decoy), []);
    } finally {
      if (previous === undefined) delete process.env.ACCELERATOR_PLAYWRIGHT_STATE_DIR;
      else process.env.ACCELERATOR_PLAYWRIGHT_STATE_DIR = previous;
      rmSync(decoy, { recursive: true, force: true });
    }
  });

  test("a body's own failure is the supervision's failure, and its daemon is stopped", { timeout: CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    const thrown = new assert.AssertionError({ message: 'the body disagreed' });
    try {
      const { failure } = await supervisedRejection(againstTheFakeBrowser(), async daemons => {
        const daemon = await daemons.startDaemon();
        pids.push(daemon.pid);
        await daemon.send(WARM_UP);
        throw thrown;
      });

      assert.equal(failure, thrown);
      await eventually(() => !isAlive(pids[0]), CONTENTION_ALLOWANCE_MS, 'the daemon was still running');
    } finally {
      killSurvivors(pids);
    }
  });

  test('a body that rejects with a falsy value fails the supervision with that value', { timeout: CASE_TIMEOUT_MS }, async () => {
    for (const falsy of [undefined, null, 0, '', false]) {
      const { failure } = await supervisedRejection(againstTheFakeBrowser(), async () => {
        throw falsy;
      });

      assert.equal(failure, falsy);
    }
  });

  test('a daemon started in any microtask around a failing branch is stopped or refused', { timeout: CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    const thrown = new Error('a concurrent branch failed');
    const afterHops = hops =>
      Array.from({ length: hops }).reduce(hopped => hopped.then(() => {}), Promise.resolve());
    try {
      for (let hops = 0; hops <= 6; hops += 1) {
        const { failure } = await supervisedRejection(
          againstTheFakeBrowser({ handOffIdentity: (_pipe, pid) => pids.push(pid) }),
          daemons => {
            afterHops(hops).then(() => daemons.startDaemon()).catch(() => {});
            return Promise.reject(thrown);
          }
        );

        assert.equal(failure, thrown);
      }
      await sleep(100);

      await eventually(() => !pids.some(isAlive), CONTENTION_ALLOWANCE_MS, 'a daemon forked after the supervision closed was still running');
    } finally {
      killSurvivors(pids);
    }
  });

  test("a body's result is the supervision's result, and its daemon is stopped", { timeout: CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    try {
      const result = await superviseDaemons(againstTheFakeBrowser(), async daemons => {
        const daemon = await daemons.startDaemon();
        pids.push(daemon.pid);
        return daemon.send(STATUS);
      });

      assert.equal(result.state, 'running');
      await eventually(() => !isAlive(pids[0]), CONTENTION_ALLOWANCE_MS, 'the daemon was still running');
    } finally {
      killSurvivors(pids);
    }
  });

  test("a supervision's directories are removed once it settles, whether it passes or its deadline does", { timeout: CASE_TIMEOUT_MS }, async () => {
    const passingDirs = [];
    await superviseDaemons(againstTheFakeBrowser(), async daemons => {
      const daemon = await daemons.startDaemon();
      passingDirs.push(daemon.stateDir, await daemons.tmpDir());
      await daemon.send(STATUS);
    });
    const overrunDirs = [];
    await supervisedRejection(againstTheFakeBrowser(), async daemons => {
      const daemon = await daemons.startDaemon();
      overrunDirs.push(daemon.stateDir, await daemons.tmpDir());
      await daemon.send(WARM_UP);
      await daemon.send(EVALUATION_THAT_NEVER_SETTLES);
    });

    for (const dir of [...passingDirs, ...overrunDirs]) {
      await eventually(() => !existsSync(dir), CONTENTION_ALLOWANCE_MS, `${dir} was still present`);
    }
  });

  test('a daemon that goes idle and exits on its own lets the supervision settle', { timeout: CASE_TIMEOUT_MS }, async () => {
    const result = await superviseDaemons(
      againstTheFakeBrowser({ baseEnv: () => ({ ACCELERATOR_PLAYWRIGHT_IDLE_MS: '300' }) }),
      async daemons => {
        const daemon = await daemons.startDaemon();
        await daemon.send(STATUS);
        await eventually(() => !isAlive(daemon.pid), CONTENTION_ALLOWANCE_MS, 'the daemon did not go idle');
        return 'settled';
      }
    );

    assert.equal(result, 'settled');
  });

  test('an aborted test leaves no daemon running, and its browser is closed', { timeout: CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    const log = fakeBrowserLog();
    const aborting = new AbortController();
    try {
      const { failure } = await supervisedRejection(
        againstTheFakeBrowser({ signal: aborting.signal }),
        async daemons => {
          const daemon = await daemons.startDaemon(log.env);
          pids.push(daemon.pid);
          await daemon.send(WARM_UP);
          const waiting = daemon.send(EVALUATION_THAT_NEVER_SETTLES);
          await eventually(() => log.lines().filter(line => line === 'evaluate').length >= 2, CONTENTION_ALLOWANCE_MS, 'the command did not start');
          aborting.abort();
          await waiting;
        }
      );

      assert.ok(!(failure instanceof DaemonDeadlinePassed), failure.stack);
      await eventually(() => !isAlive(pids[0]), CONTENTION_ALLOWANCE_MS, 'the daemon was still running');
      assert.ok(log.lines().includes('close'), log.lines().join('\n'));
    } finally {
      killSurvivors(pids);
      log.remove();
    }
  });

  test('a passed deadline leaves no daemon running, and its browser is closed', { timeout: CASE_TIMEOUT_MS }, async () => {
    const pids = [];
    const log = fakeBrowserLog();
    try {
      const { failure } = await supervisedRejection(againstTheFakeBrowser(), async daemons => {
        const daemon = await daemons.startDaemon(log.env);
        pids.push(daemon.pid);
        await daemon.send(WARM_UP);
        await daemon.send(EVALUATION_THAT_NEVER_SETTLES);
      });

      assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
      await eventually(() => !isAlive(pids[0]), CONTENTION_ALLOWANCE_MS, 'the daemon was still running');
      assert.ok(log.lines().includes('close'), log.lines().join('\n'));
    } finally {
      killSurvivors(pids);
      log.remove();
    }
  });

  test('a daemon wedged in its shutdown neither delays the deadline nor survives it', { timeout: DEADLINE_MS + 5000 + 2 * CONTENTION_ALLOWANCE_MS }, async () => {
    const pids = [];
    try {
      const { failure, afterMs } = await supervisedRejection(againstTheFakeBrowser(), async daemons => {
        const daemon = await daemons.startDaemon({ FAKE_PLAYWRIGHT_CLOSE_NEVER_SETTLES: '1' });
        pids.push(daemon.pid);
        await daemon.send(WARM_UP);
        await daemon.send(EVALUATION_THAT_NEVER_SETTLES);
      });

      assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
      assertArrivedAtItsBound(afterMs, DEADLINE_MS);
      await eventually(() => !isAlive(pids[0]), 5000 + CONTENTION_ALLOWANCE_MS, 'the wedged daemon was still running');
    } finally {
      killSurvivors(pids);
    }
  });

  test("a daemon wedged in its shutdown takes its browser's processes with it when it is killed", { timeout: DEADLINE_MS + 5000 + 2 * CONTENTION_ALLOWANCE_MS }, async () => {
    const pids = [];
    const log = fakeBrowserLog();
    const browserPids = () =>
      log.lines()
        .map(line => line.match(/^browser(?:-helper)?-pid (\d+)$/))
        .filter(Boolean)
        .map(([, pid]) => Number(pid));
    try {
      const { failure } = await supervisedRejection(againstTheFakeBrowser(), async daemons => {
        const daemon = await daemons.startDaemon({
          ...log.env,
          FAKE_PLAYWRIGHT_BROWSER_PROCESS: '1',
          FAKE_PLAYWRIGHT_CLOSE_NEVER_SETTLES: '1',
        });
        pids.push(daemon.pid);
        await daemon.send(WARM_UP);
        await eventually(() => browserPids().length === 2, CONTENTION_ALLOWANCE_MS, "the browser's processes did not start");
        await daemon.send(EVALUATION_THAT_NEVER_SETTLES);
      });

      assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
      await eventually(() => !isAlive(pids[0]), 5000 + CONTENTION_ALLOWANCE_MS, 'the wedged daemon was still running');
      await eventually(
        () => !browserPids().some(isAlive),
        CONTENTION_ALLOWANCE_MS,
        `the browser's processes ${browserPids().filter(isAlive).join(', ')} outlived the daemon`
      );
    } finally {
      killSurvivors([...pids, ...browserPids()]);
      log.remove();
    }
  });
});

describe('a supervised command reports the cold start it paid', { concurrency: true }, () => {
  test('a cold command reports one cold start, and a warm one none', { timeout: CASE_TIMEOUT_MS }, async () => {
    const launchMs = 300;
    const coldStarts = [];
    await superviseDaemons(
      againstTheFakeBrowser({ onColdStart: coldStart => coldStarts.push(coldStart) }),
      async daemons => {
        const daemon = await daemons.startDaemon({ FAKE_PLAYWRIGHT_LAUNCH_MS: String(launchMs) });
        await daemon.send(WARM_UP);
        await daemon.send(WARM_UP);
      }
    );

    assert.equal(coldStarts.length, 1, JSON.stringify(coldStarts));
    const [{ totalMs, loadMs, launchMs: launched, pageSetupMs }] = coldStarts;
    assert.ok(launched >= launchMs - TIMER_GRANULARITY_MS, JSON.stringify(coldStarts));
    assert.equal(totalMs, loadMs + launched + pageSetupMs);
  });

  test('a command whose browser acquisition timed out reports no cold start', { timeout: CASE_TIMEOUT_MS }, async () => {
    const coldStarts = [];
    let answer;
    await superviseDaemons(
      againstTheFakeBrowser({ onColdStart: coldStart => coldStarts.push(coldStart) }),
      async daemons => {
        const daemon = await daemons.startDaemon({
          ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS: '500',
          FAKE_PLAYWRIGHT_LAUNCH_MS: '1500',
          FAKE_PLAYWRIGHT_SLOW_LAUNCHES: '1',
        });
        answer = await daemon.send(WARM_UP);
      }
    );

    assert.equal(answer.error, 'browser-acquisition-timeout', JSON.stringify(answer));
    assert.deepEqual(coldStarts, []);
  });
});
