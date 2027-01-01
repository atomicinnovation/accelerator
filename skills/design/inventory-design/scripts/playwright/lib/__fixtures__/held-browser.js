import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';

import { readBrowserProcessesOf } from '../../browser-processes.js';
import { killSurvivors } from './daemon-processes.js';
import {
  DEADLINE_MS,
  rejectionApartFromStartUp,
  START_UP_LIMIT_MS,
  supervisionAgainstTheFakeBrowser,
  WARM_UP,
} from './supervised-daemons.js';
import { CONTENTION_ALLOWANCE_MS } from './test-timing.js';

const BOUND_MS = 12000;
export const HELD_BROWSER_CASE_TIMEOUT_MS = DEADLINE_MS + BOUND_MS + 4 * CONTENTION_ALLOWANCE_MS + START_UP_LIMIT_MS;

function readPatiently(daemonPid) {
  return readBrowserProcessesOf(daemonPid, { limitMs: CONTENTION_ALLOWANCE_MS });
}

export async function failureOfAHeldBrowser(options) {
  const dir = mkdtempSync(resolve(tmpdir(), 'supervised-daemon-wait-'));
  const log = resolve(dir, 'playwright.log');
  const pids = [];
  try {
    const { failure } = await rejectionApartFromStartUp(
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
