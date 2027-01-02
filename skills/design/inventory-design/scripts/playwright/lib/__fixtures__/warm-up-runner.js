import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';

import { superviseDaemons } from '../../supervised-daemon.js';
import {
  BROWSER_THAT_EVALUATES_IN_NODE,
  CONTENTION_ALLOWANCE_MS,
  DAEMON_START_UP_MS,
  TIMER_GRANULARITY_MS,
} from './test-timing.js';

export const PER_PROCESS_LOAD_MS = 1000;
export const FOLLOWING_TEST_DEADLINE_MS = PER_PROCESS_LOAD_MS + DAEMON_START_UP_MS + CONTENTION_ALLOWANCE_MS;
export const SLOW_FIRST_LAUNCH_MS = FOLLOWING_TEST_DEADLINE_MS + CONTENTION_ALLOWANCE_MS;
export const WARM_UP_DEADLINE_MS =
  DAEMON_START_UP_MS + PER_PROCESS_LOAD_MS + SLOW_FIRST_LAUNCH_MS + CONTENTION_ALLOWANCE_MS;
export const CASE_TIMEOUT_MS = WARM_UP_DEADLINE_MS + FOLLOWING_TEST_DEADLINE_MS + 2 * CONTENTION_ALLOWANCE_MS;
export const SLOWER_THAN_ANY_CONTENDED_FAST_LAUNCH_MS = CONTENTION_ALLOWANCE_MS + TIMER_GRANULARITY_MS;

const TEST_TOKEN = 'warmuptestwarmuptestwarmuptest00';

export function fakeBrowserRuntime(env) {
  return () => ({ ACCELERATOR_PLAYWRIGHT_NS_ROOT: BROWSER_THAT_EVALUATES_IN_NODE, ...env });
}

export function atLeast(actualMs, expectedMs) {
  return actualMs >= expectedMs - TIMER_GRANULARITY_MS;
}

async function onARunner({ firstLaunchMs, importMs }, exercise) {
  const markerDir = mkdtempSync(resolve(tmpdir(), 'browser-warm-up-'));
  try {
    return await exercise(
      fakeBrowserRuntime({
        FAKE_PLAYWRIGHT_MARKER_DIR: markerDir,
        FAKE_PLAYWRIGHT_FIRST_LAUNCH_MS: String(firstLaunchMs),
        FAKE_PLAYWRIGHT_IMPORT_MS: String(importMs),
      })
    );
  } finally {
    rmSync(markerDir, { recursive: true, force: true });
  }
}

export function onARunnerWhoseFirstLaunchIsSlow(exercise) {
  return onARunner({ firstLaunchMs: SLOW_FIRST_LAUNCH_MS, importMs: PER_PROCESS_LOAD_MS }, exercise);
}

export function onARunnerThatPaysOnlyItsLoad(exercise) {
  return onARunner({ firstLaunchMs: 0, importMs: PER_PROCESS_LOAD_MS }, exercise);
}

export function onARunnerWhoseFirstLaunchIsSlowerThanAnyContendedFastOne(exercise) {
  return onARunner({ firstLaunchMs: SLOWER_THAN_ANY_CONTENDED_FAST_LAUNCH_MS, importMs: 0 }, exercise);
}

export async function followingTest(resolveRuntime, { supervise = superviseDaemons } = {}) {
  let coldStart = null;
  const answer = await supervise(
    {
      deadlineMs: FOLLOWING_TEST_DEADLINE_MS,
      token: TEST_TOKEN,
      tmpPrefix: 'browser-warm-up-',
      resolveNode: () => process.execPath,
      resolveRuntime,
      onColdStart: paid => {
        coldStart = paid;
      },
    },
    async daemons => {
      const daemon = await daemons.startDaemon();
      return daemon.send({ protocol: 1, command: 'evaluate', expression: '1 + 1' });
    }
  );
  return { answer, coldStart };
}
