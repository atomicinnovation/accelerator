import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';

import { readBrowserProcessesOf } from '../browser-processes.js';
import { PHASES } from '../request-phase-diagnosis.js';
import { ColdStartOutlastedItsBound, DaemonConnectionLost, DaemonDeadlinePassed } from '../supervised-daemon.js';
import { holdTheEventLoopUntilEnded, isAlive, killSurvivors } from './__fixtures__/daemon-processes.js';
import {
  assertArrivedAtItsBound,
  CASE_TIMEOUT_MS,
  DEADLINE_MS,
  EVALUATION_THAT_NEVER_SETTLES,
  LAUNCH_THAT_NEVER_RETURNS,
  rejectionApartFromStartUp,
  START_UP_LIMIT_MS,
  superviseApartFromStartUp,
  supervisionAgainstTheFakeBrowser,
  WARM_UP,
} from './__fixtures__/supervised-daemons.js';
import { CONTENTION_ALLOWANCE_MS, eventually } from './__fixtures__/test-timing.js';

const BOUND_MS = 12000;
const COLD_START_CASE_TIMEOUT_MS = DEADLINE_MS + BOUND_MS + 2 * CONTENTION_ALLOWANCE_MS + START_UP_LIMIT_MS;

function readPatiently(daemonPid) {
  return readBrowserProcessesOf(daemonPid, { limitMs: CONTENTION_ALLOWANCE_MS });
}

function readOnceEnded(daemonPid) {
  holdTheEventLoopUntilEnded(daemonPid);
  return readPatiently(daemonPid);
}

function recordingReadings() {
  const readings = [];
  return {
    readings,
    readBrowserProcesses: (daemonPid, limits) => {
      readings.push({ daemonPid, ...limits });
      return [];
    },
  };
}

async function launchLogged(daemon) {
  await eventually(
    () => daemon.stderr().includes('<launching>'),
    CONTENTION_ALLOWANCE_MS,
    "the browser's launch was not logged"
  );
}

async function hungLaunch(options, pids = []) {
  try {
    return await rejectionApartFromStartUp(supervisionAgainstTheFakeBrowser(options), async daemons => {
      const daemon = await daemons.startDaemon(LAUNCH_THAT_NEVER_RETURNS);
      pids.push(daemon.pid);
      await daemon.send(WARM_UP);
    });
  } finally {
    killSurvivors(pids);
  }
}

describe("a cold start that fails shows its browser's processes", { concurrency: true }, () => {
  test('those of its own daemon, each with its state and CPU time', { timeout: COLD_START_CASE_TIMEOUT_MS }, async () => {
    const dir = mkdtempSync(resolve(tmpdir(), 'supervised-daemon-processes-'));
    const log = resolve(dir, 'playwright.log');
    const pids = [];
    try {
      const { failure } = await rejectionApartFromStartUp(
        supervisionAgainstTheFakeBrowser({ coldStartBoundMs: BOUND_MS, readBrowserProcesses: readPatiently }),
        async daemons => {
          const daemon = await daemons.startDaemon({
            FAKE_PLAYWRIGHT_LOG: log,
            FAKE_PLAYWRIGHT_BROWSER_PROCESS: '1',
            FAKE_PLAYWRIGHT_HELPER_CPU_MS: '1500',
            FAKE_PLAYWRIGHT_WEDGED_CONTEXTS: '1',
          });
          pids.push(daemon.pid);
          await daemon.send(WARM_UP);
        }
      );

      const started = readFileSync(log, 'utf8');
      const browser = Number(/^browser-pid (\d+)$/m.exec(started)[1]);
      const helper = Number(/^browser-helper-pid (\d+)$/m.exec(started)[1]);
      pids.push(browser, helper);
      const shown = [...failure.message.matchAll(/^ {2}(\d+) {2}\S+ \([a-z ]+\) {2}CPU ([\d:.]+) /gm)];
      const cpuSeconds = new Map(
        shown.map(([, pid, time]) => [Number(pid), time.split(':').reduce((total, part) => total * 60 + Number(part), 0)])
      );
      assert.equal(failure.phase, PHASES.COLD_START, failure.message);
      assert.deepEqual([...cpuSeconds.keys()].sort(), [browser, helper].sort(), failure.message);
      assert.ok(cpuSeconds.get(helper) >= 1, failure.message);
      assert.ok(cpuSeconds.get(browser) < 1, failure.message);
    } finally {
      killSurvivors(pids);
      rmSync(dir, { recursive: true, force: true });
    }
  });

  test('or that there are none, between the failure and the launch log', { timeout: COLD_START_CASE_TIMEOUT_MS }, async () => {
    const { failure } = await hungLaunch({ coldStartBoundMs: BOUND_MS, readBrowserProcesses: readPatiently });

    assert.match(
      failure.message,
      /^cold start outlasted .*\nrequest .*\nserver-stopped\.json: none\nbrowser processes: none\nmachine uptime: \d+ s\ndaemon stderr:\n {2}\S+ pw:browser <launching>/
    );
  });

  test('or why they could not be read, with the failure it would have been without them', { timeout: COLD_START_CASE_TIMEOUT_MS }, async () => {
    const { failure, afterMs } = await hungLaunch({
      coldStartBoundMs: BOUND_MS,
      readBrowserProcesses: () => {
        throw new Error('ps is not here');
      },
    });

    assert.ok(failure instanceof ColdStartOutlastedItsBound, failure.stack);
    assert.equal(failure.phase, PHASES.COLD_START);
    assert.match(failure.message, /^cold start outlasted its bound of 12000ms while waiting on cold-start:/);
    assert.match(failure.message, /^browser processes: could not be read \(ps is not here\)\nmachine uptime: \d+ s\ndaemon stderr:$/m);
    assertArrivedAtItsBound(afterMs, BOUND_MS);
  });

  test('or that its daemon has gone', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const { failure } = await rejectionApartFromStartUp(
      supervisionAgainstTheFakeBrowser({ readBrowserProcesses: readOnceEnded }),
      async daemons => {
        const daemon = await daemons.startDaemon(LAUNCH_THAT_NEVER_RETURNS);
        const pending = daemon.send(WARM_UP);
        await Promise.race([pending, launchLogged(daemon)]);
        daemon.kill('SIGKILL');
        await pending;
      }
    );

    assert.ok(failure instanceof DaemonConnectionLost, failure.stack);
    assert.equal(failure.phase, PHASES.COLD_START, failure.message);
    assert.match(failure.message, /^browser processes: could not be read \(the daemon has gone\)$/m);
  });

  test('or that they took too long, read by default', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const { failure } = await hungLaunch({});

    assert.match(
      failure.message,
      /^browser processes: (none|could not be read \(ps gave no answer within 500ms\))$/m
    );
  });

  test('read once, with a limit of 500 ms', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const pids = [];
    const { readings, readBrowserProcesses } = recordingReadings();
    await hungLaunch({ readBrowserProcesses }, pids);
    await eventually(() => !isAlive(pids[0]), CONTENTION_ALLOWANCE_MS, 'the daemon was still running');

    assert.deepEqual(readings, [{ daemonPid: pids[0], limitMs: 500 }]);
  });
});

describe('the processes of a browser are not read', { concurrency: true }, () => {
  test('when every command is answered', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const { readings, readBrowserProcesses } = recordingReadings();
    await superviseApartFromStartUp(supervisionAgainstTheFakeBrowser({ readBrowserProcesses }), async daemons => {
      const daemon = await daemons.startDaemon();
      await daemon.send(WARM_UP);
    });

    assert.deepEqual(readings, []);
  });

  test('when a command fails after its cold start', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const pids = [];
    const { readings, readBrowserProcesses } = recordingReadings();
    try {
      const { failure } = await rejectionApartFromStartUp(
        supervisionAgainstTheFakeBrowser({ readBrowserProcesses }),
        async daemons => {
          const daemon = await daemons.startDaemon();
          pids.push(daemon.pid);
          await daemon.send(WARM_UP);
          await daemon.send(EVALUATION_THAT_NEVER_SETTLES);
        }
      );

      assert.ok(failure instanceof DaemonDeadlinePassed, failure.stack);
      assert.equal(failure.phase, PHASES.COMMAND, failure.message);
      assert.doesNotMatch(failure.message, /browser processes|machine uptime/);
      assert.deepEqual(readings, []);
    } finally {
      killSurvivors(pids);
    }
  });

  test('when the test is aborted, because nobody sees that failure', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const { readings, readBrowserProcesses } = recordingReadings();
    const aborting = new AbortController();
    const { failure } = await rejectionApartFromStartUp(
      supervisionAgainstTheFakeBrowser({ readBrowserProcesses, signal: aborting.signal }),
      async daemons => {
        const daemon = await daemons.startDaemon(LAUNCH_THAT_NEVER_RETURNS);
        const pending = daemon.send(WARM_UP);
        await Promise.race([pending, launchLogged(daemon)]);
        aborting.abort();
        await pending;
      }
    );

    assert.equal(failure.phase, PHASES.COLD_START, failure.message);
    assert.deepEqual(readings, []);
  });

  test('when the test ends with a cold start still running', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const { readings, readBrowserProcesses } = recordingReadings();
    let abandoned;
    await superviseApartFromStartUp(supervisionAgainstTheFakeBrowser({ readBrowserProcesses }), async daemons => {
      const daemon = await daemons.startDaemon(LAUNCH_THAT_NEVER_RETURNS);
      abandoned = daemon.send(WARM_UP).then(
        () => assert.fail('the abandoned command was answered'),
        failure => failure
      );
      await launchLogged(daemon);
    });

    assert.equal((await abandoned).phase, PHASES.COLD_START);
    assert.deepEqual(readings, []);
  });
});
