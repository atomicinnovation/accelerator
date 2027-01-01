import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';

import { readBrowserProcessesOf } from '../browser-processes.js';
import { readBrowserWaitOf } from '../browser-wait.js';
import { PHASES } from '../request-phase-diagnosis.js';
import { ColdStartOutlastedItsBound, superviseDaemons } from '../supervised-daemon.js';
import { isAlive, killSurvivors } from './__fixtures__/daemon-processes.js';
import {
  CASE_TIMEOUT_MS,
  DEADLINE_MS,
  LAUNCH_THAT_NEVER_RETURNS,
  supervisedRejection,
  supervisionAgainstTheFakeBrowser,
  WARM_UP,
} from './__fixtures__/supervised-daemons.js';
import { CONTENTION_ALLOWANCE_MS, eventually } from './__fixtures__/test-timing.js';

const BOUND_MS = 12000;
const COLD_START_CASE_TIMEOUT_MS = DEADLINE_MS + BOUND_MS + 4 * CONTENTION_ALLOWANCE_MS;

function readPatiently(daemonPid) {
  return readBrowserProcessesOf(daemonPid, { limitMs: CONTENTION_ALLOWANCE_MS });
}

function recordingWaits() {
  const waits = [];
  return {
    waits,
    readBrowserWait: (pid, limits) => {
      waits.push({ pid, ...limits, alive: isAlive(pid) });
      return ['the browser waits'];
    },
  };
}

async function heldBrowser(options) {
  const dir = mkdtempSync(resolve(tmpdir(), 'supervised-daemon-wait-'));
  const log = resolve(dir, 'playwright.log');
  const pids = [];
  try {
    const { failure } = await supervisedRejection(
      supervisionAgainstTheFakeBrowser({ coldStartBoundMs: BOUND_MS, readBrowserProcesses: readPatiently, ...options }),
      async daemons => {
        const daemon = await daemons.startDaemon({
          FAKE_PLAYWRIGHT_LOG: log,
          FAKE_PLAYWRIGHT_BROWSER_PROCESS: '1',
          FAKE_PLAYWRIGHT_WEDGED_CONTEXTS: '1',
        });
        pids.push(daemon.pid);
        await daemon.send(WARM_UP);
      }
    );
    const started = readFileSync(log, 'utf8');
    const browser = Number(/^browser-pid (\d+)$/m.exec(started)[1]);
    pids.push(browser, Number(/^browser-helper-pid (\d+)$/m.exec(started)[1]));
    return { failure, browser };
  } finally {
    killSurvivors(pids);
    rmSync(dir, { recursive: true, force: true });
  }
}

describe('a cold start that fails shows what its browser waits for', { concurrency: true }, () => {
  test("read once, of the browser's main process, while that still runs", { timeout: COLD_START_CASE_TIMEOUT_MS }, async () => {
    const { waits, readBrowserWait } = recordingWaits();
    const { failure, browser } = await heldBrowser({ readBrowserWait });

    assert.deepEqual(waits, [{ pid: browser, limitMs: 5000, alive: true }], failure.message);
    assert.match(failure.message, /^ {2}\d+ .*\nthe browser waits\nmachine uptime: \d+ s$/m);
  });

  test("read by this system's own means", { timeout: COLD_START_CASE_TIMEOUT_MS }, async () => {
    const { failure, browser } = await heldBrowser({
      readBrowserWait: pid => readBrowserWaitOf(pid, { limitMs: 2 * CONTENTION_ALLOWANCE_MS }),
    });

    if (process.platform === 'darwin') assert.match(failure.message, new RegExp(`^browser ${browser} sampled for 1 s`, 'm'));
    assert.match(failure.message, /^machine uptime: \d+ s$/m);
  });

  test('or why that could not be read, with the failure it would have been without it', { timeout: COLD_START_CASE_TIMEOUT_MS }, async () => {
    const { failure } = await heldBrowser({
      readBrowserWait: () => {
        throw new Error('sample is not here');
      },
    });

    assert.ok(failure instanceof ColdStartOutlastedItsBound, failure.stack);
    assert.equal(failure.phase, PHASES.COLD_START);
    assert.match(failure.message, /^ {2}\d+ .*\nbrowser wait: could not be read \(sample is not here\)\nmachine uptime: \d+ s$/m);
  });
});

describe('what a browser waits for is not read', { concurrency: true }, () => {
  test('when its start succeeds', { timeout: CASE_TIMEOUT_MS }, async () => {
    const { waits, readBrowserWait } = recordingWaits();
    await superviseDaemons(supervisionAgainstTheFakeBrowser({ readBrowserWait }), async daemons => {
      const daemon = await daemons.startDaemon();
      await daemon.send(WARM_UP);
    });

    assert.deepEqual(waits, []);
  });

  for (const [how, processes] of [
    ['when there is no browser', () => []],
    ['when its main process has ended', daemonPid => [{ pid: 18352, ppid: daemonPid, state: 'Z', type: '-' }]],
  ]) {
    test(how, { timeout: CASE_TIMEOUT_MS }, async () => {
      const { waits, readBrowserWait } = recordingWaits();
      const { failure } = await supervisedRejection(
        supervisionAgainstTheFakeBrowser({ readBrowserProcesses: processes, readBrowserWait }),
        async daemons => {
          const daemon = await daemons.startDaemon(LAUNCH_THAT_NEVER_RETURNS);
          await daemon.send(WARM_UP);
        }
      );

      assert.equal(failure.phase, PHASES.COLD_START, failure.message);
      assert.deepEqual(waits, []);
    });
  }

  test('when the test is aborted', { timeout: CASE_TIMEOUT_MS }, async () => {
    const { waits, readBrowserWait } = recordingWaits();
    const aborting = new AbortController();
    const { failure } = await supervisedRejection(
      supervisionAgainstTheFakeBrowser({
        readBrowserProcesses: daemonPid => [{ pid: daemonPid, ppid: daemonPid, state: 'S', type: '-' }],
        readBrowserWait,
        signal: aborting.signal,
      }),
      async daemons => {
        const daemon = await daemons.startDaemon(LAUNCH_THAT_NEVER_RETURNS);
        const pending = daemon.send(WARM_UP);
        await Promise.race([
          pending,
          eventually(() => daemon.stderr().includes('<launching>'), CONTENTION_ALLOWANCE_MS, 'the launch was not logged'),
        ]);
        aborting.abort();
        await pending;
      }
    );

    assert.equal(failure.phase, PHASES.COLD_START, failure.message);
    assert.deepEqual(waits, []);
  });
});
