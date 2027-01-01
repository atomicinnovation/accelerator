import { describe, test } from 'node:test';
import assert from 'node:assert/strict';

import { PHASES } from '../request-phase-diagnosis.js';
import { ColdStartOutlastedItsBound } from '../supervised-daemon.js';
import { isAlive } from './__fixtures__/daemon-processes.js';
import { failureOfAHeldBrowser, HELD_BROWSER_CASE_TIMEOUT_MS } from './__fixtures__/held-browser.js';
import {
  CASE_TIMEOUT_MS,
  LAUNCH_THAT_NEVER_RETURNS,
  rejectionApartFromStartUp,
  START_UP_LIMIT_MS,
  superviseApartFromStartUp,
  supervisionAgainstTheFakeBrowser,
  WARM_UP,
} from './__fixtures__/supervised-daemons.js';
import { CONTENTION_ALLOWANCE_MS, eventually } from './__fixtures__/test-timing.js';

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

describe('a cold start that fails shows what its browser waits for', { concurrency: true }, () => {
  test("read once, of the browser's main process, while that still runs", { timeout: HELD_BROWSER_CASE_TIMEOUT_MS }, async () => {
    const { waits, readBrowserWait } = recordingWaits();
    const { failure, browser } = await failureOfAHeldBrowser({ readBrowserWait });

    assert.deepEqual(waits, [{ pid: browser, limitMs: 5000, alive: true }], failure.message);
    assert.match(failure.message, /^ {2}\d+ .*\nthe browser waits\nmachine uptime: \d+ s$/m);
  });

  test('or why that could not be read, with the failure it would have been without it', { timeout: HELD_BROWSER_CASE_TIMEOUT_MS }, async () => {
    const { failure } = await failureOfAHeldBrowser({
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
  test('when its case does not ask for it', { timeout: HELD_BROWSER_CASE_TIMEOUT_MS }, async () => {
    const { failure } = await failureOfAHeldBrowser({ coldStartBoundMs: 0 });

    assert.match(failure.message, /^browser processes .*:(\n {2}\d+ .*){2}\nmachine uptime: \d+ s$/m);
  });

  test('when its start succeeds', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const { waits, readBrowserWait } = recordingWaits();
    await superviseApartFromStartUp(supervisionAgainstTheFakeBrowser({ readBrowserWait }), async daemons => {
      const daemon = await daemons.startDaemon();
      await daemon.send(WARM_UP);
    });

    assert.deepEqual(waits, []);
  });

  for (const [how, processes] of [
    ['when there is no browser', () => []],
    ['when its main process has ended', daemonPid => [{ pid: 18352, ppid: daemonPid, state: 'Z', type: '-' }]],
  ]) {
    test(how, { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
      const { waits, readBrowserWait } = recordingWaits();
      const { failure } = await rejectionApartFromStartUp(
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

  test('when the test is aborted', { timeout: CASE_TIMEOUT_MS + START_UP_LIMIT_MS }, async () => {
    const { waits, readBrowserWait } = recordingWaits();
    const aborting = new AbortController();
    const { failure } = await rejectionApartFromStartUp(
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
